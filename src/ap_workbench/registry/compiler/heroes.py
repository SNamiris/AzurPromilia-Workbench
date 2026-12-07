"""Compile character, progression, and skill records."""

import re
from collections import Counter, defaultdict

from .inputs import group, index, pairs, require, vector
from .rules import compile_rule
from .skills import skill_book, skill_logic
from .source_models import HeroRules


def heroes(context):
    io = context.inputs
    cfg = HeroRules.model_validate(io.rules("heroes_meta"))
    meta = index([r.model_dump(mode="json") for r in cfg.heroes], "hero_id")
    grades = group(io.table("hero_grade"), "heroId")
    ranks = group(io.table("talent_rank"), "heroId")
    favor = group(io.table("hero_favorability_info"), "heroId")
    runes = index(io.table("talent_rune"))
    battle = group([{**r, "hero_id": r["id"][:-2]} for r in io.table("hero_battle_info")], "hero_id")
    templates = context.templates()
    name_text = io.text("hero")
    profiles = index(io.table("char_data"))
    profession_ed = defaultdict(set)
    for r in io.table("soulessence"):
        if int(r["validProfession"]):
            for owner in re.findall(r"soulessences_(\d{6})_", r["icon"]):
                profession_ed[owner].add(int(r["validProfession"]))
    rarities = defaultdict(set)
    for pool in io.table("gacha_pool"):
        for column in ("hero_SR", "UP_hero_SR", "hero_SSR", "UP_hero_SSR"):
            for row in filter(None, pool[column].split("|")):
                rarities[row.split("#")[1]].add(5 if column.endswith("SSR") else 4)
    for row in io.table("hero_test"):
        if row["propertyId"] == "199001":
            rarities["199001"].add(int(row["rarity"]) + 1)
    rarities["199002"] = rarities["199001"].copy()
    profession_ed["199002"] = profession_ed["199001"].copy()
    require(len(meta) == 23 and {str(i) for i in meta} == set(grades), "角色 YAML 须与 hero_grade 的 23 名角色一致")
    expected_gifts = cfg.star_gift_templates
    require(set(expected_gifts) == {"A1", "A2", "A3", "A4", "B1", "B2", "B3"}, "星赐须覆盖七类模板")
    require((cfg.skill_rules.keys() | cfg.grade_rules.keys()) <= meta.keys(), "角色规则引用未知角色")
    skill_ids = set()
    records = {}
    for hero_id, m in sorted(meta.items()):
        key = str(hero_id)
        raw_name = "星临者" if hero_id in (199001, 199002) else m["name"]
        require(name_text[str((hero_id << 32) + 256)] == raw_name, f"{key}: hero.csv 名称不符")
        if key in profiles:
            require(io.text("char_data")[profiles[key]["characterName"]] == raw_name, f"{key}: 档案名称不符")
        require(rarities[key] == {m["rarity"]}, f"{key}: 角色稀有度不符")
        require(profession_ed[key] == {m["profession_id"]}, f"{key}: 专属灵子职业不符")
        require((m["parry_ratio"] == 0.10) == (hero_id in (111001, 112001, 199003)),
                f"{key}: 反制档不符")
        species = pairs(templates[key])
        require(species["230"] == m["break_base"] * 100, f"{key}: 破韧物种系数不符")
        require((m["profession_id"] == 2) == (m["break_base"] == 770), f"{key}: 破坏职业不符")
        rank_rows = sorted(ranks[key], key=lambda r: int(r["rank"]))
        require([int(r["rank"]) for r in rank_rows] == list(range(1, 13)), f"{key}: 临阶不完整")
        gifts = []
        gift_totals, rank_totals, gift_skill = Counter(), Counter(), Counter()
        rank_records = {}
        for r in rank_rows:
            attrs = context.attrs(r["attribute"])
            rank_totals.update(attrs)
            rank_records[r["rank"]] = {"attribute": attrs, "level_limit": int(r["rankLevelLimit"])}
            for rune_id in vector(r["rankBreakthroughItem"]):
                rune = runes[str(rune_id)]
                attrs, bonuses = context.attrs(rune["runeAttribute"]), pairs(rune["runeSkill"])
                gift_totals.update(attrs)
                gift_skill.update(bonuses)
                gifts.append({"rank": int(r["rank"]), "rune_id": rune_id, "attrs": attrs,
                              "skills": bonuses})
        require(rank_totals == {"1": 120, "3": 30, "5": 600}, f"{key}: 临阶总和不符")
        require(len(gifts) == 60 and gift_skill == dict.fromkeys("0123", 10), f"{key}: 星赐槽或技能等级不符")
        require(tuple(gift_totals[k] for k in ("1", "3", "5", "229")) ==
                expected_gifts[m["star_gift_template"]], f"{key}: 星赐与 PDF 模板不符")
        fav_records = {}
        for r in favor.get(key, []):
            require(io.text("hero_favorability_info")[r["name"]] == raw_name, f"{key}: 好感名称不符")
            fav_records[r["favorabilityLevel"]] = context.attrs(r["levelUpAttribute"])
        require(set(fav_records) == ({str(i) for i in range(1, 11)} if m["has_favorability"] else set()),
                f"{key}: 好感等级不符")
        grade_records = {}
        for r in grades[key]:
            grade_records[r["grade"]] = {"mainAttr": context.attrs(r["mainAttr"]),
                "mainSkill": int(r["mainSkill"]),
                **io.localized("hero_grade", r, "title", "text", "picText1", "picText2", "picText3", "picText4")}
        require(set(grade_records) == {str(i) for i in range(7)}, f"{key}: 定弦阶数不完整")
        forms = []
        for r in battle[key]:
            form = {"id": int(r["id"]), "attackSkill": int(r["attackSkill"]),
                    "skillList": pairs(r["skillList"]), "skillSystem": vector(r["skillSystem"]),
                    "passiveSkillList": vector(r["passiveSkillList"]),
                    "backupSkillList": vector(r["backupSkillList"]), "weaponType": int(r["weaponType"])}
            form["skill_ids"] = sorted({form["attackSkill"], *form["skillList"].values(),
                                        *form["skillSystem"], *form["passiveSkillList"],
                                        *form["backupSkillList"]} - {0})
            skill_ids.update(str(i) for i in form["skill_ids"])
            forms.append(form)
        records[key] = {"name": m["name"], "meta": m, "species_ratio": species, "ranks": rank_records,
                        "star_gifts": gifts, "grades": grade_records, "favorability": fav_records,
                        "forms": forms}
    skills = skill_book(context, skill_ids)
    skill_logic(context, skills)
    for key, hero in records.items():
        for form in hero["forms"]:
            require(all(str(i) in skills for i in form["skillSystem"]),
                    f"{hero['name']}: 系统技能主表断链")
        hero["skill_rules"] = {}
        known = {i for form in hero["forms"] for i in form["skill_ids"]}
        for skill_id, rule in cfg.skill_rules.get(int(key), {}).items():
            require(skill_id in known and str(skill_id) in skills, f"{key}: 技能规则引用未知技能 {skill_id}")
            skill = skills[str(skill_id)]
            hero["skill_rules"][str(skill_id)] = {
                level: compile_rule(context, rule, f"hero:{key}:skill:{skill_id}:{level}", skill["name"], data)
                for level, data in skill["levels"].items() if "description" in data
            }
        for grade, rule in cfg.grade_rules.get(int(key), {}).items():
            item = hero["grades"].get(str(grade))
            require(grade != 0 and item and item["mainSkill"], f"{key}: 定弦规则引用未知阶数 {grade}")
            item["rule"] = compile_rule(context, rule, f"hero:{key}:grade:{grade}", item["title"], {})
        require(all(item.get("rule") is not None for grade, item in hero["grades"].items()
                    if grade not in ("0", "3", "5") and item["mainSkill"]),
                f"{key}: 角色定弦规则覆盖不完整")
        descriptions = " ".join(
            skills[str(s)]["levels"].get("1", {}).get("description", "")
            for s in hero["forms"][0]["skillSystem"][:4]
        )
        for element in hero["meta"]["elements"]:
            require("无火风地木冰水雷光暗"[element] + "属性伤害" in descriptions,
                    f"{hero['name']}: 元素未在核心技能中文伤害说明中出现")
    levels = {
        r["level"]: {"template_id": int(r["baseAttribute"]), "attrs": pairs(templates[r["baseAttribute"]])}
        for r in io.table("template_hero")
    }
    require(set(levels) == {str(i) for i in range(1, 101)}, "角色等级曲线不完整")
    return {"heroes": records, "level_templates": levels, "skills": skills,
            "star_gift_templates": expected_gifts}
