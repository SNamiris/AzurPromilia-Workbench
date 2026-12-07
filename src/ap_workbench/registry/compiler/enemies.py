"""Compile enemy species, difficulty, and encounter records."""

from collections import Counter, defaultdict

from .inputs import index, pairs, require, vector


def enemies(context):
    io = context.inputs
    templates = context.templates()
    properties = {r["id"]: r["baseAttributeId"] for r in io.table("unit_property")}
    names = io.text("enemy")
    enemies = {}
    for key, row in index(io.table("enemy")).items():
        property_id = row["propertyId"]
        # 400063 has a direct template and no unit_property row.
        template_id = properties.get(property_id, property_id)
        ratio = context.attrs(templates[template_id]) if template_id in templates else None
        enemies[key] = {
            "id": int(key), "name": names[row["name"]], "enemy_type": int(row["enemyType"]),
            "elements": vector(row["element"]), "hp_bar_type": int(row["hpBarType"]),
            "hp_bar_weights": vector(row["hpIndex"]), "has_poise": row["hpBarWeakness"] == "1",
            "critical_break_point_bp": int(row["breakPoint"] or 0),
            "stage1_combo_point_bp": int(row["kinsAtkPoint"]) if row["kinsAtkPoint"] else None,
            "stage1_stagger_ms": int(row["kinsHitTime"] or 0),
            "diminishing_returns": bool(int(row["diminishingReturns"])),
            "property_id": int(property_id), "species_template_id": int(template_id) if ratio is not None else None,
            "species_ratio": ratio,
        }
    require(Counter(r["enemy_type"] for r in enemies.values()) == {1: 79, 2: 94, 3: 217},
            "敌人分类数量不符")
    require({key for key, r in enemies.items() if r["species_ratio"] is None}
            == {"320001", "320002", "320003"}, "敌人物种模板断链")

    curves = defaultdict(dict)
    for row in io.table("template_difficulty"):
        key = f"{row['difficulty']}:{row['type']}"
        values = context.attrs(templates[row["baseAttribute"]])
        require(row["level"] not in curves[key], f"敌人难度 {key} Lv {row['level']} 重复")
        curves[key][row["level"]] = {attr: value for attr, value in values.items()
                                     if attr in ("1", "3", "4", "5", "201", "221", "224") or value not in (0, 1)}
    levels = {str(level) for level in range(1, 111)}
    require(set(curves["1001:1"]) == levels | {"999"} and
            set(curves["1001:2"]) == set(curves["1001:3"]) == levels, "标准敌人难度曲线不完整")
    for key, level, attrs in (
        ("1001:1", "85", {"201": 17214}), ("1001:1", "100", {"201": 20000, "3": 1000}),
        ("1001:2", "100", {"201": 14000}), ("1001:3", "20", {"1": 189, "5": 1056}),
    ):
        require(all(curves[key][level][attr] == value for attr, value in attrs.items()),
                f"敌人难度 {key} Lv {level} 与基准不符")
    packs = {
        key: {"id": int(key), "enemy_id": int(r["enemyId"]), "template_id": int(r["templateID"]),
              "level_pressure_type": int(r["levelpressureType"]),
              "enable_dynamic_toughness": bool(int(r["EnableDynamicToughness"])),
              "dynamic_toughness_steps": pairs(r["Nmax"]), "fix_property_skills": vector(r["fixPropertySkillList"])}
        for key, r in index(io.table("enemy_pack")).items()
    }
    property_skills = {
        key: {"id": int(key), "name": r["propertySkillName"], "description": r["propertySkillDescribe"],
              "element_id": int(r["elementId"])}
        for key, r in index(io.table("enemy_propertyskill")).items()
    }
    require(len(packs) == 1271 and len(property_skills) == 62 and sum(map(len, curves.values())) == 350,
            "敌人包、词缀或难度记录数量不符")
    return {"enemies": enemies, "difficulty_curves": dict(curves),
            "packs": packs, "property_skills": property_skills}
