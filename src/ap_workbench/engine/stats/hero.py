"""Hero growth, resonance grades, and localized skill lookups."""

import re
from collections import Counter

from ...domain.common import Element
from ...domain.effects import TriggerSpec
from ...domain.stats import BASE_ATTRS, RATIO_ATTRS, Stage1Bucket, Stage2Modifiers, add_table_attrs
from ...domain.team import HeroBuildConfig, HeroStaticResult
from ...precision import bankers_round, bp_to_f32, f32, f32_div, f32_mul, trunc_zero
from ...registry.loader import find_record, load_registry
from .compiled_rules import apply_rule


def list_heroes(registry=None):
    registry = registry if registry is not None else load_registry()
    return [dict(row["meta"]) for row in registry["heroes"]["heroes"].values()]


def _hero(registry, hero_id):
    if isinstance(hero_id, str):
        hero_id = hero_id.replace("(女)", "（女）").replace("(男)", "（男）")
    return find_record(registry["heroes"]["heroes"], hero_id, "角色")


def get_skill_info(hero_id, skill_id: int, level: int, registry=None):
    if not 1 <= level <= 12:
        raise ValueError("技能等级须为 1..12")
    registry = registry if registry is not None else load_registry()
    _, row = _hero(registry, hero_id)
    if not any(skill_id in form["skill_ids"] for form in row["forms"]):
        raise ValueError(f"{row['name']}没有技能 {skill_id}")
    skill = registry["heroes"]["skills"].get(str(skill_id), {})
    data = skill.get("levels", {}).get(str(level))
    if data is None:
        raise ValueError(f"技能 {skill_id} 没有 Lv {level} 的实表数据")
    hits = Counter(re.findall(r"([无火风地木冰水雷光暗])属性伤害", data.get("description", "")))
    elements = [Element("无火风地木冰水雷光暗".index(e)) for e, _ in hits.most_common()]
    return {
        **data, "skill_id": skill_id, "level": level, "name": skill.get("name") or data.get("name", ""),
        "element": elements[0] if elements else Element(row["meta"]["elements"][0]),
        "damage_elements": elements,
        "element_code": skill.get("element_code"),
    }


def build_hero(config: HeroBuildConfig, registry=None) -> HeroStaticResult:
    registry = registry if registry is not None else load_registry()
    attributes = registry["core_dict"]["battle_info"]
    hero_id, row = _hero(registry, config.hero_id)
    meta = row["meta"]
    species = row["species_ratio"]
    template = registry["heroes"]["level_templates"][str(config.level)]["attrs"]
    stage1 = Stage1Bucket()
    mods = Stage2Modifiers()
    for attr_id in BASE_ATTRS:
        key = str(attr_id)
        # Multiply the integer basis-point coefficient before division. This
        # keeps exact integers such as 3600 * 10500 / 10000 on the HP boundary.
        value = f32_div(f32_mul(template[key], species[key]), 10000)
        stage1.add_attr(attr_id, trunc_zero(value) if attr_id == 5 else bankers_round(value))
    for attr_id in (*RATIO_ATTRS, *range(51, 71)):
        if species.get(str(attr_id)):
            stage1.add_attr(attr_id, bp_to_f32(species[str(attr_id)]))

    # Rank rows record the gain on advancing out of the row's rank.
    for rank in range(1, config.rank):
        for attr, value in row["ranks"][str(rank)]["attribute"].items():
            stage1.add_attr(int(attr), f32(value))

    bonuses = Counter()
    previous = (config.rank - 1) * 5
    active_slots = [*range(1, previous + 1), *(previous + pos for pos in config.rank_star_gifts)]
    for slot in active_slots:
        gift = row["star_gifts"][slot - 1]
        for attr, value in gift["attrs"].items():
            stage1.add_attr(int(attr), f32(value))
        bonuses.update({int(slot_id): level for slot_id, level in gift["skills"].items()})

    warnings, grades, triggers = [], [], []
    for grade in range(1, config.grade + 1):
        item = row["grades"][str(grade)]
        grades.append({"grade": grade, "active": True, **item})
        stage2_attrs = {}
        for raw_id, value in item["mainAttr"].items():
            attr_id = int(raw_id)
            if attr_id in (1, 3, 5, 229):
                stage1.add_display_green(attr_id, f32(value), f"hero:{hero_id}:grade:{grade}")
            else:
                stage2_attrs[raw_id] = value
        add_table_attrs(mods, stage2_attrs, f"hero:{hero_id}:grade:{grade}", attributes)
        if item.get("rule"):
            triggers.extend(apply_rule(item["rule"], mods, attributes, f"hero:{hero_id}:grade:{grade}"))
        elif item["mainSkill"] and item["text"] and grade not in (3, 5):
            triggers.append(TriggerSpec(
                id=f"hero:{hero_id}:grade:{grade}", name=item["title"], source=f"hero:{hero_id}",
                event="always_in_combat", condition={"grade_id": grade, "main_skill": item["mainSkill"]},
                active=False, notes=item["text"],
            ))
    if not meta["has_favorability"] and config.favorability:
        warnings.append(f"{row['name']}的好感度按 Lv 0 处理")
    for level in range(1, config.favorability + 1) if meta["has_favorability"] else ():
        add_table_attrs(mods, row["favorability"][str(level)], f"hero:{hero_id}:favorability:{level}", attributes)

    # Rune indices: attack, E, starlink, R. skillSystem lists R before starlink.
    a, e, r, starlink = row["forms"][0]["skillSystem"][:4]
    core = (a, e, starlink, r)
    skills = {skill_id: 1 + bonuses[i] for i, skill_id in enumerate(core)}
    for skill_id, level in config.skill_levels.items():
        get_skill_info(hero_id, skill_id, level, registry)
        skills[skill_id] = level
    for skill_id, levels in row["skill_rules"].items():
        level = skills[int(skill_id)]
        triggers.extend(apply_rule(levels[str(level)], mods, attributes, f"hero:{hero_id}:skill:{skill_id}:{level}"))
    return HeroStaticResult(
        hero_id=hero_id, name=row["name"], profession_id=meta["profession_id"], elements=meta["elements"],
        stage1=stage1, out_modifiers=mods, skill_bonuses={skill_id: bonuses[i] for i, skill_id in enumerate(core)},
        skill_levels=skills, grades=grades, triggers=triggers, warnings=warnings,
    )
