"""Apply compiled attributes to a panel and return their battle triggers."""

from ...domain.effects import TriggerSpec
from ...precision import bp_to_f32, f32


def apply_rule(rule, modifiers, attributes, source):
    if not rule:
        return []
    for item in rule["static"]:
        attr_id = item["attr_id"]
        row = attributes[str(attr_id)]
        raw = item["value"]
        value = bp_to_f32(raw) if row["isRatio"] else f32(raw)
        modifiers.add(attr_id, value, source, row["attrGroup"], tuple(item["tags"]))
    return [TriggerSpec.model_validate(trigger) for trigger in rule["triggers"]]
