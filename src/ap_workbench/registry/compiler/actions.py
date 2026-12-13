"""Compile and validate timed action blueprints."""

import re
from copy import deepcopy

from ...domain.stats import ELEM_CHANNELS, STAGE3_ATTRS, PanelStats
from ..action_schema import ELEMENT_NAMES, ActionBlueprint, ActionEnergyEvent, CommonActions, HitEnergy
from .inputs import require
from .source_models import HeroActionSource, KiboActionSource, KiboBranchSource


def action_channel(context, channel):
    name, sep, key = channel.partition(":")
    if sep and name == "other":
        context.check_attrs({key: 0})
    elif sep:
        require(name in ELEM_CHANNELS and key in map(str, range(10)), f"动作元素通道无效: {channel}")
    else:
        require(name in STAGE3_ATTRS.values() or name in ELEM_CHANNELS
                or name.removeprefix("all_") in ELEM_CHANNELS or name == "poise_damage_taken",
                f"动作属性通道无效: {channel}")

def action_blueprint(context, action, label, allowed, skills, roles=None):
    def skill_record(skill_id):
        key = str(skill_id)
        require(skill_id in allowed and key in skills, f"{label}: 未知或非本单位技能 {skill_id}")
        return skills[key]

    def multiplier(skill, index):
        require(has_damage_multiplier(skill, index),
                f"{label}: {skill.get('name')} 的倍率索引 {index} 缺失或不是数值百分比")

    def validate_ref(ref):
        skill = skill_record(ref.skill_id)
        if ref.element_id is None:
            multiplier(skill, ref.display_index)
            return
        for level in skill["levels"].values():
            rows = [p for p in level.get("parameters", ()) if p["element_id"] == ref.element_id]
            require(len(rows) == 1 and rows[0]["values"].get("1", -1) >= 0,
                    f"{label}: 技能元素 {ref.element_id} 的倍率缺失或不唯一")

    if action.skill_id is not None:
        skill_record(action.skill_id)
    require(all(t <= action.full_duration for t in action.cancel_to.values()),
            f"{label}: 取消时点超出完整动作时长")
    require(all(op.at != "hit_start" for op in action.buff_ops), f"{label}: hit_start 须绑定到指定命中段")
    for hit in action.hits:
        require(hit.detached or hit.t <= action.full_duration, f"{label}: 非脱手命中超出完整动作时长")
        require(hit.launch_t is None or hit.launch_t <= action.full_duration,
                f"{label}: 脱手启动时点超出完整动作时长")
        for ref in (hit.skill_ref, *(branch.skill_ref for branch in hit.branches)):
            if ref is not None:
                validate_ref(ref)
        if hit.skill_role is not None:
            require(roles is not None, f"{label}: skill_role 只能用于通用动作")
            multiplier(skill_record(roles[hit.skill_role.slot]), hit.skill_role.display_index)
    for op in (*action.buff_ops, *(op for hit in action.hits for op in hit.buff_ops)):
        if op.buff and op.buff.stage != "special":
            action_channel(context, op.buff.stat_channel)
        if ref := op.buff_value_ref:
            validate_ref(ref)
        if op.conversion:
            action_channel(context, op.conversion.target_stat)
            require(op.conversion.source_stat in PanelStats.model_fields
                    and op.conversion.source_stat not in ("other", "elem_dmg_up", "elem_dmg_down"),
                    f"{label}: 转化来源须为数值属性")
    for grade, variant in action.grade_variants.items():
        resolved = action.model_copy(update={
            "full_duration": variant.full_duration, "cancel_to": variant.cancel_to,
            "hits": [*action.hits, *variant.extra_hits], "grade_variants": {},
        })
        action_blueprint(context, resolved, f"{label}/grade:{grade}", allowed, skills, roles)

def has_damage_multiplier(skill, index):
    rows = [row["display_multipliers"] for row in skill["levels"].values() if "display_multipliers" in row]
    return bool(rows) and all(index < len(row) and re.fullmatch(r"\d+(?:\.\d+)?%", row[index]) for row in rows)

def kibo_fallbacks(context, pets, skills, modeled):
    io = context.inputs
    tracks = (io.rules("kibo_fallback_actions")
              if (io.dirs["yaml"] / "kibo_fallback_actions.yaml").is_file() else {})
    used = set()
    localized = io.text("skill_level")
    descriptions = {r["skillId"]: localized.get(r["skillDescribeDetail"], "") for r in io.table("skill_level")
                    if r["level"] == "1" and r["skillId"] in skills}
    scale_names = {"攻击力": "atk", "防御力": "def_", "生命值上限": "max_hp", "超限强度": "mastery"}
    damage_text = r"造成[^，。{}]{0,24}\{(\d+)\}(攻击力|防御力|生命值上限|超限强度)的[^，。]{0,100}伤害"

    def action(skill_id, tag, duration):
        key = str(skill_id)
        skill = skills[key]
        if skill_id in tracks:
            used.add(skill_id)
            source = tracks[skill_id]
            if "from_pet" in source:
                require(len(source) == 1, f"{key}: 引用同技能蓝图时不能附加覆盖")
                peer = modeled.get(str(source["from_pet"]))
                require(peer is not None and key not in peer.get("branches", {}), f"{key}: 须引用无派生的同技能")
                candidates = (peer["q"],) if tag == "q" else (peer["break_skill"],) if tag == "f" else peer["small_skills"]
                matches = [item for item in candidates if item["skill_id"] == skill_id]
                require(len(matches) == 1, f"{key}: 同类动作须有唯一的同技能来源")
                result = deepcopy(matches[0])
                for hit in result["hits"]:
                    hit["tags"] = [tag if name.startswith("qs") else name for name in hit["tags"]]
                return result
            bp = ActionBlueprint.model_validate(source)
            require(bp.skill_id == skill_id and not bp.startup_sec, f"{key}: 兜底技能 ID 或起手时长错误")
            action_blueprint(context, bp, f"奇波兜底/{key}", (skill_id,), skills)
            return bp.model_dump(mode="json")
        description = descriptions.get(key, "")
        refs = dict.fromkeys((int(index), scale_names[scale])
                             for index, scale in re.findall(damage_text, description))
        hits = []
        if tag == "q":
            marks = {element: int(count) for count, element in re.findall(
                r"获得([1-5])枚<img name=\"tex_icon_skilldesc_([a-z]+)\"", description,
            ) if element in ELEMENT_NAMES and element != "none"}
            heal = "恢复友方全体" in description
            if marks or heal:
                hits.append({"t": 0, "mult": 0, "mark_add": marks, "heal": heal, "tags": [tag]})
        elif not refs:
            refs = {(0, "atk"): None}
        for index, stat in refs:
            if has_damage_multiplier(skill, index):
                element = skill["element_code"]
                hits.append({
                    "t": duration * 0.65, "detached": tag == "q", "tags": [tag], "scaling_stat": stat,
                    "element": element if isinstance(element, int) else None,
                    "skill_ref": {"skill_id": skill_id, "display_index": index},
                })
        return {"skill_id": skill_id, "full_duration": duration, "hits": hits}

    result = {
        key: {
            "q": action(row["signature_skills"][0], "q", 0.85) if row["signature_skills"] else None,
            "small_skills": [
                action(skill["skill_id"], f"qs{i}", 0.70)
                for i, skill in enumerate(
                    sorted((s for s in row["small_skills"] if s["level"]), key=lambda s: s["slot"]), start=1,
                )
            ],
            "break_skill": action(row["break_skills"][0]["skill_id"], "f", 0.95) if row["break_skills"] else None,
        }
        for key, row in pets.items() if key not in modeled and row["isBattle"] and row["species_ratio"] is not None
    }
    require(used == tracks.keys(), f"兜底时序未绑定到可用技能: {tracks.keys() - used}")
    return result


def compile_kibo_branches(context, by_kibo, skills):
    io = context.inputs
    if not (io.dirs["yaml"] / "kibo_action_branches.yaml").is_file():
        return
    for skill_id, raw in io.rules("kibo_action_branches").items():
        source = KiboBranchSource.model_validate(raw)
        phases = [variant.action for variant in source.variants]
        if source.on_hit:
            require(source.base is not None and source.on_hit.hit_index < len(source.base.hits) and not source.variants,
                    f"{skill_id}: 命中派生须对应基础动作中的命中段，且不可与施放派生并用")
            require(source.base.hits == sorted(source.base.hits, key=lambda hit: hit.t),
                    f"{skill_id}: 命中派生的基础动作须按时序排列")
            phases.append(source.on_hit.action)
        require(phases, f"{skill_id}: 派生规则没有分支")
        if source.base is not None:
            phases.append(source.base)
        for phase in phases:
            require(phase.skill_id in (None, skill_id) and not phase.startup_sec,
                    f"{skill_id}: 奇波派生动作须沿用主技能，且不能配置角色蓄力前摇")
            action_blueprint(context, phase, f"奇波派生/{skill_id}", (skill_id,), skills)
        branches = source.model_dump(mode="json", exclude={"pet_ids", "base"})
        base = source.base.model_dump(mode="json") if source.base is not None else None
        for pet_id in source.pet_ids:
            pet_key = str(pet_id)
            require(pet_key in by_kibo, f"{skill_id}: 未知奇波 {pet_id}")
            unit = by_kibo[pet_key]
            entries = (unit["q"], *unit["small_skills"], unit["break_skill"])
            original = next((action for action in entries if action["skill_id"] == skill_id), None)
            require(original is not None and str(skill_id) not in unit.get("branches", {}),
                    f"{pet_id}: 未知或重复派生技能 {skill_id}")
            require(source.variant_cooldown_sec is None or original is unit["q"],
                    f"{pet_id}/{skill_id}: 派生冷却仅用于特技")
            if base is not None:
                original.clear()
                original.update({**base, "skill_id": skill_id})
            unit.setdefault("branches", {})[str(skill_id)] = branches


def energy_action_entries(heroes, kibos, fallbacks):
    for unit_id, unit in heroes.items():
        for action, blueprint in unit["actions"].items():
            yield f"hero/{unit_id}/{action}", blueprint
        for state, actions in unit["state_actions"].items():
            for action, blueprint in actions.items():
                yield f"hero/{unit_id}/{state}/{action}", blueprint
    for kind, units in (("kibo", kibos), ("fallback", fallbacks)):
        for unit_id, unit in units.items():
            if unit["q"] is not None:
                yield f"{kind}/{unit_id}/q", unit["q"]
            if unit["break_skill"] is not None:
                yield f"{kind}/{unit_id}/f", unit["break_skill"]
            for index, blueprint in enumerate(unit["small_skills"], start=1):
                yield f"{kind}/{unit_id}/qs{index}", blueprint
            for skill_id, branches in unit.get("branches", {}).items():
                for index, variant in enumerate(branches.get("variants", ())):
                    yield f"{kind}/{unit_id}/{skill_id}/variant/{index}", variant["action"]
                if followup := branches.get("on_hit"):
                    yield f"{kind}/{unit_id}/{skill_id}/on_hit", followup["action"]


def apply_action_energy(context, heroes, kibos, fallbacks):
    io = context.inputs
    if not (io.dirs["yaml"] / "action_energy.yaml").is_file():
        return
    sources = io.rules("action_energy")
    actions = dict(energy_action_entries(heroes, kibos, fallbacks))
    for label, source in sources.items():
        require(label in actions, f"{label}: 回能记录找不到动作")
        action = actions[label]
        for index, time, hero_bp, kibo_bp, interval_ms, origin, projectile in source.get("hits", ()):
            require(0 <= index < len(action["hits"]), f"{label}: 回能记录命中索引超界")
            hit = action["hits"][index]
            require(abs(hit["t"] - time) <= 1e-6, f"{label}: 回能记录与命中时点不一致")
            require("energy" not in hit, f"{label}: 回能重复定义")
            hit["energy"] = HitEnergy(hero_bp=hero_bp, kibo_bp=kibo_bp, interval_ms=interval_ms,
                                      source=origin, projectile=projectile).model_dump(mode="json")
        if events := source.get("events"):
            require(not action.get("energy_events"), f"{label}: 固定回能重复定义")
            action["energy_events"] = [ActionEnergyEvent.model_validate(event).model_dump(mode="json")
                                       for event in events]
        if "energy_incomplete" in source:
            require(source["energy_incomplete"] is True, f"{label}: 回能缺项标记必须为 true")
            action["energy_incomplete"] = True


def actions(context, heroes, kibos, *, include_energy=True):
    io = context.inputs
    common = CommonActions.model_validate(io.rules("common_actions"))
    require(set(common.actions) == {
        "a1", "a2", "a3", "a4", "z", "z2", "a*", "z*", "e", "r", "intro", "outro", "f",
    }, "通用动作不完整")
    hero_rows, hero_skills = heroes["heroes"], heroes["skills"]
    kibo_rows, kibo_skills = kibos["kibos"], kibos["skills"]
    for hero_id, row in hero_rows.items():
        form = row["forms"][0]
        for name, action in common.actions.items():
            action_blueprint(context, action, f"{hero_id}/common/{name}", form["skill_ids"], hero_skills, form["skillSystem"])

    by_hero = {}
    by_kibo = {}
    for path in sorted((io.dirs["yaml"] / "heroes_actions").glob("*.yaml")):
        source = HeroActionSource.model_validate(io.rules(f"heroes_actions/{path.stem}"))
        first, *others = source.hero_ids
        require(not others or (first, *others) == (199001, 199002), "仅男女星临者共用动作蓝图")
        require(source.hero_overrides.keys() <= set(others), f"{path.name}: 覆盖项须对应共用蓝图的角色")
        for hero_id in source.hero_ids:
            key = str(hero_id)
            require(key in hero_rows and key not in by_hero, f"{path.name}: 未知或重复角色 {key}")
            effective = source
            if hero_id != first:
                # The shared source uses the female IDs; the male form owns a parallel skill book.
                shared = source.model_dump(mode="json")
                shared["hero_ids"] = [hero_id]
                for action in (*shared["actions"].values(),
                               *(action for group in shared["state_actions"].values() for action in group.values())):
                    if action["skill_id"] is not None:
                        action["skill_id"] += 100
                    hits = [*action["hits"], *(hit for variant in action.get("grade_variants", {}).values()
                                               for hit in variant["extra_hits"])]
                    for op in (*action["buff_ops"], *(op for hit in hits for op in hit["buff_ops"])):
                        if ref := op.get("buff_value_ref"):
                            ref["skill_id"] += 100
                    for hit in hits:
                        for part in (hit, *hit["branches"]):
                            if part["skill_ref"] is not None:
                                part["skill_ref"]["skill_id"] += 100
                shared["actions"].update(shared["hero_overrides"].get(str(hero_id), {}))
                effective = HeroActionSource.model_validate(shared)
            available = set(common.actions) | effective.actions.keys()
            for transition in effective.transitions:
                require(transition.override_action is None or transition.override_action in available,
                        f"{path.name}: 派生动作 {transition.override_action} 未定义")
            owned = {i for form in hero_rows[key]["forms"] for i in form["skill_ids"]}
            for name, action in effective.actions.items():
                action_blueprint(context, action, f"{hero_id}/{name}", owned, hero_skills)
            for state, group in effective.state_actions.items():
                require(group.keys() <= available, f"{path.name}: 状态覆盖动作未定义")
                for name, action in group.items():
                    action_blueprint(context, action, f"{hero_id}/{state}/{name}", owned, hero_skills)
            by_hero[key] = effective.model_dump(mode="json", exclude={"hero_ids", "hero_overrides"})
    require(set(by_hero) == hero_rows.keys(), "全部 23 名角色须配置动作蓝图")

    for path in sorted((io.dirs["yaml"] / "kibos_actions").glob("*.yaml")):
        source = KiboActionSource.model_validate(io.rules(f"kibos_actions/{path.stem}"))
        require(not source.branches, f"{path.name}: 奇波派生规则须与其他动作蓝图区分来源")
        key = str(source.pet_id)
        require(key in kibo_rows and key not in by_kibo, f"{path.name}: 未知或重复奇波 {key}")
        row = kibo_rows[key]
        small = sorted(row["small_skills"], key=lambda skill: skill["slot"])
        breaks = [skill["skill_id"] for skill in row["break_skills"]]
        require(source.q.skill_id in row["signature_skills"] and source.break_skill.skill_id in breaks
                and [skill.skill_id for skill in source.small_skills] == [skill["skill_id"] for skill in small],
                f"{path.name}: 蓝图须与实表 signatureSkillList、skillList、breakSkillList 一致")
        for action in (source.q, *source.small_skills, source.break_skill):
            require(not action.startup_sec, f"{path.name}: 奇波动作不能配置角色蓄力前摇")
            action_blueprint(context, action, f"{key}/{action.skill_id}", (action.skill_id,), kibo_skills)
        by_kibo[key] = source.model_dump(mode="json", exclude={"pet_id"})
    compile_kibo_branches(context, by_kibo, kibo_skills)
    fallbacks = kibo_fallbacks(context, kibo_rows, kibo_skills, by_kibo)
    if include_energy:
        apply_action_energy(context, by_hero, by_kibo, fallbacks)
    return {"common": common, "heroes": by_hero, "kibos": by_kibo, "kibo_fallbacks": fallbacks}
