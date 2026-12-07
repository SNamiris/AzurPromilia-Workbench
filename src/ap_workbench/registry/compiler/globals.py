"""Compile totem, iconography, and Abyss bonuses."""

from ...domain.team import ABYSS_BUFF_IDS, TOTEM_IDS
from .inputs import group, index, require, vector
from .rules import compile_rule
from .source_models import GlobalRules


def global_totems(context):
    io = context.inputs
    buildings = index(io.table("home_building"))
    totems = {}
    for key, rows in group(io.table("home_totem"), "build_id").items():
        bid = int(key)
        element = (bid - 140000) % 10
        attr = 51 + element if element else 5
        by_level = index(rows, "lv")
        require(set(by_level) == {str(i) for i in range(1, 16)}, f"图腾 {bid} 等级不完整")
        levels = {}
        for level, row in by_level.items():
            values = context.attrs(row["battle_info"])
            require(set(values) == {str(attr)}, f"图腾 {bid} 属性不符")
            value = values[str(attr)]
            require(value == (20 if element else 30) * int(level) + (0 if element else 50),
                    f"图腾 {bid} Lv {level} 数值不符")
            levels[level] = {"attr_id": attr, "value": value}
        totems[key] = {
            "build_id": bid, **io.localized("home_building", buildings[key], "name", "desc"),
            "element_id": element, "color": by_level["1"]["decorate_color"],
            "max_level": len(levels), "levels": levels,
        }
    require(set(map(int, totems)) == TOTEM_IDS, "图腾 ID 不完整")
    return totems

def global_iconography(context):
    io = context.inputs
    pets = index(io.table("pet"))
    rewards = index(io.table("iconography_type"))
    first_rows = {}
    for row in sorted(io.table("iconography_level"), key=lambda row: int(row["id"])):
        if row["petid"] in pets:
            first_rows.setdefault((row["petid"], row["iconographyLevel"]), row)

    species = {}
    elements = {str(i): {"element_id": i, "pet_ids": [], "pet_count": 0,
                         "max_element_attrs": dict.fromkeys(("2001", "2003", "2005"), 0)}
                for i in range(1, 10)}
    expected_single = {"2": {"2001": 16}, "6": {"2003": 4},
                       "8": {"2003": 4}, "10": {"2005": 80}}
    element_values = ({"2001": 24}, {"2003": 6}, {"2005": 120})
    level_labels = None
    for key, rows in group(first_rows.values(), "petid").items():
        pet = pets[key]
        element, *_ = vector(pet["element"])
        single, shared, labels = {}, {}, {}
        for row in rows:
            labels[int(row["iconographyLevel"])] = io.localized("iconography_level", row, "text")["text"]
            if not row["attrReward"]:
                continue
            reward = rewards[row["attrReward"]]
            kind = reward["rewardtype"]
            require(kind in ("5009", "5010") and reward["rewardpet"].endswith(f"#{key}"),
                    f"图鉴 {key} 奖励类型或对象错误")
            (single if kind == "5009" else shared)[row["iconographyLevel"]] = context.attrs(reward["abilities"])
        require(set(r["iconographyLevel"] for r in rows) == {str(i) for i in range(1, 11)}
                and single == expected_single and set(shared) == {"4"} and shared["4"] in element_values,
                f"图鉴 {key} 调查等级或奖励不符")
        pet_labels = ["未解锁", *(labels[i] for i in range(1, 11))]
        if level_labels is None:
            level_labels = pet_labels
        else:
            require(pet_labels == level_labels, f"图鉴 {key} 调查段位文案不一致")
        species[key] = {"pet_id": int(key), **io.localized("pet", pet, "name"), "first_element": element,
                        "max_level": len(rows), "single_by_level": single, "element_by_level": shared}
        entry = elements[str(element)]
        entry["pet_ids"].append(int(key))
        entry["pet_count"] += 1
        for attr, value in shared["4"].items():
            entry["max_element_attrs"][attr] += value
    require(len(species) == 215, "有效图鉴物种应有 215 只")
    for key, count, values in (("1", 37, (144, 144, 840)), ("2", 31, (168, 108, 720))):
        require(elements[key]["pet_count"] == count
                and tuple(elements[key]["max_element_attrs"].values()) == values, f"图鉴元素 {key} 汇总错误")
    return {"level_labels": level_labels, "species": species, "elements": elements}

def global_bonus_records(context):
    io = context.inputs
    rules = GlobalRules.model_validate(io.rules("global_rules")).abyss_buffs
    rows = index(io.table("abbys_buff"))
    require(set(rules) == ABYSS_BUFF_IDS == set(map(int, rows)), "深渊词条与规则未一一对应")
    abyss = {}
    for key, row in rows.items():
        entry_id = int(key)
        rule = rules[entry_id]
        require(not rule.static and rule.triggers, f"深渊 {key} 只能登记战斗触发器")
        labels = io.localized("abbys_buff", row, "name", "simpleDesc1")
        monster = int(row["monsterbuffid"])
        permanent = any(t.event == "always_in_combat" and not t.condition for t in rule.triggers)
        abyss[key] = {
            "id": entry_id, "name": labels["name"], "description": labels["simpleDesc1"],
            "buff_id": int(row["buffid"]), "monster_buff_id": monster,
            "group": "map" if key.startswith("1") else "optional",
            "kind": "enemy" if monster else "permanent" if permanent else "triggered",
            "rule": compile_rule(context, rule, f"global:abyss:{key}", labels["name"], {}),
        }
    return {"totems": global_totems(context, ), "iconography": global_iconography(context, ), "abyss_buffs": abyss}
