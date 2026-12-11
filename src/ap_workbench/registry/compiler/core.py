"""Compile core attributes, elements, and professions first."""

from ...precision import f32, to_i32
from .inputs import Inputs, numeric, pairs, require, vector


class CompilationContext:
    def __init__(self, inputs: Inputs):
        self.inputs = inputs
        self.attributes = {}

    def attrs(self, raw):
        return self.check_attrs(pairs(raw))

    def check_attrs(self, values):
        for attr_id in values:
            require(str(attr_id) in self.attributes, f"未知 battle_info attr_id={attr_id}")
        return values

    def templates(self):
        return {row["id"]: row["baseAttribute"] for row in self.inputs.table("template_value")}


def core_dict(context):
    io = context.inputs
    context.attributes = {
        r["attrVal"]: {
            "attrID": r["attrID"], **io.localized("battle_info", r, "name"),
            "attrGroup": vector(r["attrGroup"]), "isRatio": int(r["isRatio"]),
            "isCalRatio": int(r["isCalRatio"]), "default": numeric(r["attrDefault"]),
            "minimumValue": to_i32(int(r["minimumValue"])),
            "maximumValue": to_i32(int(r["maximumValue"])),
            "useMinimumValue": bool(int(r["useMininumValue"])),
            "useMaximumValue": bool(int(r["useMaximumValue"])),
        }
        for r in io.table("battle_info")
    }
    elements = {
        r["id"]: {
            **io.localized("element_type", r, "name", "abbrName"),
            "restraint": pairs(r["restraint"]), "kiboRestraint": pairs(r["kiboRestraint"]),
        }
        for r in io.table("element_type")
    }
    professions = {
        r["id"]: io.localized("profession", r, "name", "desc") for r in io.table("profession")
    }
    require(len(context.attributes) == 202, "battle_info 应有 202 项")
    require(set(elements) == {str(i) for i in range(10)}, "元素应为 0..9")
    require(all(set(e["restraint"]) == set(elements) == set(e["kiboRestraint"])
                for e in elements.values()), "元素克制矩阵不完整")
    require(set(professions) == {str(i) for i in range(1, 6)}, "职业应为 1..5")
    # Both client template_levelpressure columns match this curve through delta 109.
    level_pressure = {str(i): float(f32(0.96**i)) for i in range(1, 110)}
    level_pressure["110"] = 0.01121590007096529  # Client row 1110.
    return {"battle_info": context.attributes, "elements": elements, "professions": professions,
            "level_pressure": level_pressure}
