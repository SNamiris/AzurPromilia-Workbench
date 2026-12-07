"""Compile equipment and soulessence records."""

from collections import defaultdict

from .inputs import group, index, numeric, pairs, require
from .rules import compile_rule
from .skills import skill_book
from .source_models import EquipRules, Rule


def equips(context):
    io = context.inputs
    rules = EquipRules.model_validate(io.rules("equips_rules"))
    for rule in (*rules.entries.values(), *rules.sets.values()):
        context.check_attrs({term.attr_id: 0 for term in rule.static})
    defaults = defaultdict(dict)
    for r in io.table("accessory_skillentry"):
        defaults[r["groupId"]].setdefault(r["star"], {})[r["skillId"]] = int(r["skillLv"])
    entry_ids = {int(k) for group_rows in defaults.values() for r in group_rows.values() for k in r}
    require(len(entry_ids) == 23 and entry_ids == set(rules.entries), "装备词条规则须覆盖实表 23 项")
    all_entries = group(io.table("skill_entry"), "skillEntryId")
    set_rows = index(io.table("accessory_set"))
    require(set(set_rows) == {str(i) for i in rules.sets} == {str(i) for i in range(7, 17)},
            "套装规则须覆盖实表 10 套")
    attrup = index(io.table("skillsub_attrup"))
    skill_ids = {r["skillId"] for entry in entry_ids for r in all_entries[str(entry)] if r["skillId"] != "0"}
    for r in set_rows.values():
        skill_ids.update(str(i) for i in pairs(r["skill"]).values())
    skills = skill_book(context, skill_ids)
    entries = {}
    for id_ in sorted(entry_ids):
        profile = {}
        rule = rules.entries[id_]
        for r in all_entries[str(id_)]:
            level = r["skillLv"]
            loc = io.localized("skill_entry", r, "skillName", "skillCommonDesc", "skillDesc", "skillParam")
            skill = skills.get(r["skillId"], {}).get("levels", {}).get(level, {})
            program = compile_rule(context, rule, f"entry:{id_}:{level}", loc["skillName"], skill) if r["skillId"] != "0" else None
            profile[level] = {"mainAttr": context.attrs(r["mainAttr"]), "skillId": int(r["skillId"]),
                              "rule": program, **loc}
        require(set(profile) == {str(i) for i in range(1, len(profile) + 1)}, f"装备词条 {id_} 等级不连续")
        entries[str(id_)] = {"name": profile["1"]["skillName"], "kind": rule.kind, "levels": profile}
    sets = {}
    for key, r in set_rows.items():
        ids = pairs(r["skill"])
        loc = io.localized("accessory_set", r, "name")
        two, four = str(ids["2"]), str(ids["4"])
        sets[key] = {**loc, "skill_ids": ids,
                     "static": context.attrs(attrup[two]["attributeList"]),
                     "descriptions": {str(n): skills[str(s)]["levels"]["1"]["description"] for n, s in ids.items()},
                     "rule": compile_rule(context, rules.sets[int(key)], f"set:{key}", loc["name"],
                                               skills[four]["levels"]["1"])}
    main = defaultdict(dict)
    for r in io.table("accessory_main"):
        context.check_attrs({r["battleInfo"]: 0})
        main[r["groupId"]][r["level"]] = {"attr_id": int(r["battleInfo"]), "value": numeric(r["value"])}
    equips = {}
    for r in io.table("accessory"):
        numbers = ("rarity", "type", "setId", "mainAttr", "elementAttr", "subAttr")
        item = {k: int(r[k]) for k in numbers}
        require(r["setId"] == "0" or r["setId"] in sets, f"装备 {r['id']}: 套装断链")
        item["max_level"] = max(map(int, main[r["mainAttr"]]))
        item["max_star"] = max(map(int, defaults[r["subAttr"]]))
        require(r["elementAttr"] == "0" or main[r["elementAttr"]].keys() == main[r["mainAttr"]].keys(),
                f"装备 {r['id']}: 元素主属性等级断链")
        equips[r["id"]] = {**item, **io.localized("accessory", r, "name")}
    require(len(equips) == 147, "装备应有 147 件")
    quality = {r["id"]: {"value": numeric(r["value"]), **io.localized("accessory_quality", r, "name")}
               for r in io.table("accessory_quality")}
    require(set(quality) == set("12345"), "品级应为 1..5")
    return {"equips": equips, "quality": quality, "main": dict(main), "skillentry": dict(defaults),
            "entries": entries, "sets": sets}

def soulessence(context):
    io = context.inputs
    rules = {str(i): Rule.model_validate(r) for i, r in io.rules("soulessence_rules").items()}
    grade_rows = io.table("soulessence_grade")
    skills = skill_book(context, {r["skillId"] for r in grade_rows})
    entry_info = {(r["skillId"], r["skillLv"]): r for r in io.table("skill_entry") if r["skillId"] != "0"}
    values = defaultdict(dict)
    for r in io.table("soulessence_value"):
        attribute, level = divmod(int(r["id"]), 1000)
        values[str(attribute)][str(level)] = context.attrs(r["baseAttribute"])
    soulessence, ranks, grades = {}, defaultdict(dict), defaultdict(dict)
    for r in io.table("soulessence"):
        soulessence[r["id"]] = {**io.localized("soulessence", r, "name"),
                              "rarity": int(r["rarity"]), "validProfession": int(r["validProfession"]),
                              "attribute": int(r["attribute"])}
        require(len(values[r["attribute"]]) == 100, f"灵子 {r['id']}: 等级曲线不完整")
    require(len(soulessence) == 77 and sum(map(len, values.values())) == 9900, "灵子主表或等级表数量不符")
    require(set(rules) == soulessence.keys(),
            "灵子规则须覆盖全部 77 枚灵子，且引用须存在")
    for r in io.table("soulessence_rank"):
        require(r["relatedId"] in soulessence, f"灵子突破 {r['id']}: 灵子断链")
        ranks[r["relatedId"]][r["rank"]] = int(r["rankLevelLimit"])
    for r in grade_rows:
        key, grade, level = r["soulessenceId"], r["grade"], r["skillLv"]
        require(int(grade) + 1 == int(level), f"灵子 {key}: 被动阶数错位")
        skill = skills[r["skillId"]]["levels"][level]
        passive = entry_info.get((r["skillId"], level))
        desc = io.localized("skill_entry", passive, "skillDesc", "skillParam") if passive else {}
        rule = compile_rule(context, rules[key], f"soulessence:{key}:{level}", soulessence[key]["name"],
                                 skill) if key in rules else None
        grades[key][grade] = {"skill_id": int(r["skillId"]), "skill_level": int(level),
                              "sub_skill_id": int(r["subSkillId"]), **skill, **desc, "rule": rule}
    require(all(set(grades[key]) == set("01234") and set(ranks[key]) == set("1234567")
                for key in soulessence), "灵子表阶数不完整")
    return {"soulessence": soulessence, "values": dict(values), "ranks": dict(ranks), "grades": dict(grades)}
