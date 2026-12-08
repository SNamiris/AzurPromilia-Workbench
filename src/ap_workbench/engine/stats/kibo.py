"""Kibo growth, star-soul paths, and factor slots."""

from bisect import bisect_right

from ...domain.stats import BASE_ATTRS, RATIO_ATTRS, Stage1Bucket, Stage2Modifiers, add_table_attrs
from ...domain.team import KiboBuildConfig, KiboStaticResult
from ...precision import bp_to_f32, f32_add, f32_div, f32_mul, f32_sub
from ...registry.loader import find_record, load_registry
from .compiled_rules import apply_rule

POTENTIAL_GRADES = ("F", "E", "D", "C", "B", "A", "S", "SS", "SSS")
POTENTIAL_FIELDS = BASE_ATTRS | {7: "cri"}
POTENTIAL_NAMES = {name: key for key, name in POTENTIAL_FIELDS.items()}
SHINY_FACTOR_RARITY = 6


def _potential_levels(values):
    result = {key: (1 if key == 7 else 3) for key in POTENTIAL_FIELDS}
    selected = set()
    for key, value in values.items():
        if str(key).isdigit():
            key = int(key)
        else:
            key = POTENTIAL_NAMES.get(key)
        if key not in result:
            raise ValueError(f"未知奇波潜能维度，允许 {', '.join(POTENTIAL_NAMES)}")
        if key in selected:
            raise ValueError(f"潜能维度 {POTENTIAL_FIELDS[key]} 重复")
        selected.add(key)
        level = POTENTIAL_GRADES.index(value) + 1 if isinstance(value, str) and value in POTENTIAL_GRADES else int(value)
        if not 1 <= level <= 9:
            raise ValueError("奇波潜能等级须为 1..9")
        result[key] = level
    return result


def calc_crown_aptitude(pet_id, potentials, registry=None) -> tuple[int, str]:
    registry = registry if registry is not None else load_registry()
    _, row = find_record(registry["kibos"]["kibos"], pet_id, "奇波")
    recommended = set(row["attrRecommend"])
    score = 0
    for attr, level in _potential_levels(potentials).items():
        if attr not in recommended:
            score += max(level - 5, -3)
        else:
            index = bisect_right((1, 3, 7), level - 1)
            weights = (5, 4, 3, 4) if len(recommended) == 2 else (5, 4, 5, 5)
            score += (level - 5) * weights[index]
    labels = {20: "天赋平平", 21: "略有才能", 22: "充满潜力", 23: "天资出众", 24: "天赋异禀"}
    for bracket in registry["kibos"]["aptitude"]:
        minimum, maximum = bracket["grade"]
        if minimum <= score <= maximum:
            return score, labels[bracket["filterContentId"]]
    raise ValueError(f"皇冠资质分 {score} 未被实表区间覆盖")


def build_kibo(config: KiboBuildConfig, registry=None) -> KiboStaticResult:
    registry = registry if registry is not None else load_registry()
    data = registry["kibos"]
    attributes = registry["core_dict"]["battle_info"]
    pet_id, row = find_record(data["kibos"], config.pet_id, "奇波")
    if config.in_party and not row["isBattle"]:
        raise ValueError(f"{row['name']}无伴战标记")
    if row["species_ratio"] is None:
        raise ValueError(f"{row['name']}缺少可核对的伴战物种模板")
    species = row["species_ratio"]
    level = data["battle_templates"][str(config.level)]
    potential_levels = _potential_levels(config.potentials)
    potentials = {attr: data["potentials"][str(attr)][str(lv)]["InterA"]
                  for attr, lv in potential_levels.items()}
    nodes = data["starsoul"].get(str(row["starsoulId"]), [])
    if config.starsoul_stage and not nodes:
        raise ValueError(f"{row['name']}没有源脉成长表")
    chosen = [node for node in nodes if node["group"] <= config.starsoul_stage]
    selected = chosen[-1] if chosen else {"attrs": {}, "skill": 0}
    growth = selected["attrs"]
    starsoul_source = f"kibo:{pet_id}:starsoul:{config.starsoul_stage}"
    stage1 = Stage1Bucket()
    mods = Stage2Modifiers()
    triggers, warnings, active_factors = [], [], {}
    for attr in BASE_ATTRS:
        key = str(attr)
        base = f32_mul(level[key], bp_to_f32(species.get(key, 0)))
        potential = f32_div(potentials[attr], 100)
        scaled = f32_mul(base, potential)
        starsoul = growth.get(key, 0) if attr in (229, 230) else 0
        if starsoul:
            if config.in_party:
                # Server in-party multiplies (base + starsoul) * potential for 229/230,
                # while client UI white reads localAttrDict.baseValue (base * potential).
                total = f32_mul(f32_add(base, starsoul), potential)
                stage1.add_attr(attr, total)
                stage1.record_display_green(attr, f32_sub(total, scaled), starsoul_source)
            else:
                stage1.add_attr(attr, scaled)
                add_table_attrs(mods, {2229 if attr == 229 else 230: starsoul}, starsoul_source, attributes)
        else:
            stage1.add_attr(attr, scaled)
    stage1.cri = bp_to_f32(species.get("7", 0) + potentials[7])
    stage1.cri_dmg = bp_to_f32(species.get("8", 0))
    stage1.mastery_cr = bp_to_f32(species.get("231", 0))
    for attr in (*RATIO_ATTRS, *range(51, 71)):
        if attr not in (7, 8, 231) and species.get(str(attr)):
            stage1.add_attr(attr, bp_to_f32(species[str(attr)]))
    # PetStarSoulAttrProvider routes 2001/2003/2005/7/231 via AddExtra (Stage 2 green),
    # never entering Stage 1 white or scaling with Kibo percent factors (1001/1003/1005).
    extra_starsoul = {raw_id: value for raw_id, value in growth.items() if raw_id not in ("229", "230")}
    if extra_starsoul:
        add_table_attrs(mods, extra_starsoul, starsoul_source, attributes)

    skill_bonus = selected["skill"]
    # The table leaves the node's own skill increment separate from its cumulative value.
    if chosen:
        skill_bonus = max(skill_bonus, sum(node["skill_increment"] for node in chosen))
    for skill_id in row["signature_skills"] + row["property_skills"]:
        programs = data["intrinsic_skills"].get(str(skill_id))
        if programs:
            skill_level = min(1 + skill_bonus, max(map(int, programs))) if skill_id in row["signature_skills"] else 1
            triggers.extend(apply_rule(programs[str(skill_level)], mods, attributes, f"kibo_skill:{skill_id}"))

    equipped_ids = set()
    shiny_slot = None
    for slot, pick in sorted(config.factors.items()):
        dna_id, factor = find_record(data["factors"], pick, "因子")
        expected = 1 if slot == 1 else 2
        if factor["talentDnaType"] != expected:
            raise ValueError(f"{slot} 号槽因子类型错误，{factor['name']} 不能装入该槽")
        if dna_id in equipped_ids:
            raise ValueError(f"重复装配相同因子 {factor['name']}")
        equipped_ids.add(dna_id)
        if factor["rarity"] == SHINY_FACTOR_RARITY:
            if shiny_slot is not None:
                raise ValueError(f"{row['name']}最多只能装配一个闪光因子（{shiny_slot}、{slot} 号槽）")
            shiny_slot = slot
        if config.enable_factors:
            source = f"dna:{dna_id}"
            add_table_attrs(mods, factor["static"], source, attributes)
            triggers.extend(apply_rule(factor["rule"], mods, attributes, source))
            active_factors[slot] = {"dna_id": dna_id, "name": factor["name"], "family_root_id": factor["family_root_id"],
                                    "classification": factor["classification"],
                                    "description": factor["description"]}
            if factor["classification"] == "descriptive":
                warnings.append(f"{factor['name']}保留了实表说明与参数，当前缺少结构化规则")
    bond = data["favorability"][str(config.favorability)]
    return KiboStaticResult(
        pet_id=pet_id, name=row["name"], stage1=stage1, in_party=config.in_party, favorability=config.favorability,
        active_skill_bonus=skill_bonus, factors=active_factors, out_modifiers=mods, triggers=triggers,
        warnings=warnings, inheritance_ratio=bp_to_f32(bond["rate"]),
        hero_bonus=bond["hero_attrs"],
    )
