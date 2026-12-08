"""Compile and validate timed action blueprints."""

import re

from ...domain.stats import ELEM_CHANNELS, STAGE3_ATTRS, PanelStats
from ..action_schema import ELEMENT_NAMES, CommonActions
from .inputs import require
from .source_models import HeroActionSource, KiboActionSource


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
                multiplier(skill_record(ref.skill_id), ref.display_index)
        if hit.skill_role is not None:
            require(roles is not None, f"{label}: skill_role 只能用于通用动作")
            multiplier(skill_record(roles[hit.skill_role.slot]), hit.skill_role.display_index)
    for op in (*action.buff_ops, *(op for hit in action.hits for op in hit.buff_ops)):
        if op.buff and op.buff.stage != "special":
            action_channel(context, op.buff.stat_channel)
        if ref := op.buff_value_ref:
            multiplier(skill_record(ref.skill_id), ref.display_index)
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
    localized = io.text("skill_level")
    descriptions = {r["skillId"]: localized.get(r["skillDescribeDetail"], "") for r in io.table("skill_level")
                    if r["level"] == "1" and r["skillId"] in skills}
    scale_names = {"攻击力": "atk", "防御力": "def_", "生命值上限": "max_hp", "超限强度": "mastery"}
    damage_text = r"造成[^，。{}]{0,24}\{(\d+)\}(攻击力|防御力|生命值上限|超限强度)的[^，。]{0,100}伤害"

    def action(skill_id, tag, duration):
        key = str(skill_id)
        skill = skills[key]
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

    return {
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

def actions(context, heroes, kibos):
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
    return {"common": common, "heroes": by_hero, "kibos": by_kibo,
            "kibo_fallbacks": kibo_fallbacks(context, kibo_rows, kibo_skills, by_kibo)}
