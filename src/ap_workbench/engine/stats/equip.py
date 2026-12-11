"""Equipment slot validation, quality scaling, and merged entry levels."""

from collections import Counter

from ...domain.stats import CD_SKILL, Stage2Modifiers, add_table_attrs
from ...domain.team import EquipLoadoutConfig, EquipStaticResult
from ...precision import bp_to_f32, f32_add, f32_mul, trunc_zero
from ...registry.loader import find_record, load_registry
from .compiled_rules import apply_rule


def build_equip(config: EquipLoadoutConfig, registry=None) -> EquipStaticResult:
    registry = registry if registry is not None else load_registry()
    data = registry["equips"]
    attrs = registry["core_dict"]["battle_info"]
    mods = Stage2Modifiers()
    set_counts, entry_totals = Counter(), Counter()
    seen_slots = set()
    pieces, warnings, triggers = [], [], []
    entries, sets = {}, {}
    for piece in config.pieces:
        equip_id, item = find_record(data["equips"], piece.equip_id, "装备")
        slot = item["type"]
        if piece.slot is not None and piece.slot != slot:
            raise ValueError(f"{item['name']} 的实际部位为 {slot}，与指定部位 {piece.slot} 不符")
        if slot in seen_slots:
            raise ValueError(f"装备部位 {slot} 重复")
        seen_slots.add(slot)
        if piece.level > item["max_level"] or piece.star > item["max_star"]:
            raise ValueError(f"{item['name']} 上限为 Lv {item['max_level']} / {item['max_star']}★")

        quality = f32_add(1, bp_to_f32(data["quality"][str(piece.quality)]["value"]))
        scaled = {}
        for group_id in (item["mainAttr"], item["elementAttr"]):
            if group_id:
                row = data["main"][str(group_id)][str(piece.level)]
                attr_id = row["attr_id"]
                value = trunc_zero(f32_mul(row["value"], quality))
                scaled[attr_id] = scaled.get(attr_id, 0) + value
                # Equipment lists a positive reduction, while CD_SKILL adjusts the duration.
                adjustment = -value if attr_id == CD_SKILL else value
                add_table_attrs(mods, {attr_id: adjustment}, f"equip:{equip_id}:group:{group_id}", attrs)

        if piece.skill_entries is None:
            defaults = data["skillentry"][str(item["subAttr"])]
            levels = {}
            for star in range(piece.star + 1):
                levels.update({int(k): v for k, v in defaults.get(str(star), {}).items()})
        else:
            levels = piece.skill_entries
        entry_totals.update(levels)
        if slot != 1 and item["setId"]:
            set_counts[item["setId"]] += 1
        pieces.append({"equip_id": equip_id, "name": item["name"], "slot": slot,
                       "level": piece.level, "star": piece.star, "quality": piece.quality,
                       "main_attrs": scaled, "skill_entries": levels, "set_id": item["setId"]})

    for entry, requested in sorted(entry_totals.items()):
        row = data["entries"].get(str(entry))
        if row is None:
            raise ValueError(f"未知装备技能词条 {entry}")
        level = min(requested, len(row["levels"]))
        if level != requested:
            warnings.append(f"{row['name']} Lv {requested} 超过上限，按 Lv {level} 计算")
        effect = row["levels"][str(level)]
        source = f"entry:{entry}:{level}"
        add_table_attrs(mods, effect["mainAttr"], source, attrs)
        triggers.extend(apply_rule(effect["rule"], mods, attrs, source))
        entries[entry] = {"name": row["name"], "level": level, "requested_level": requested,
                          "description": effect["skillDesc"], "attributes": effect["mainAttr"]}

    for set_id, count in sorted(set_counts.items()):
        row = data["sets"][str(set_id)]
        sets[set_id] = {"name": row["name"], "count": count, "two_piece": count >= 2, "four_piece": count >= 4}
        if count >= 2:
            add_table_attrs(mods, row["static"], f"set:{set_id}:2pc", attrs)
        if count >= 4:
            triggers.extend(apply_rule(row["rule"], mods, attrs, f"set:{set_id}:4pc"))
    return EquipStaticResult(pieces=pieces, entries=entries, sets=sets, out_modifiers=mods,
                             triggers=triggers, warnings=warnings)
