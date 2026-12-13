"""Resolve YAML rules into numeric attributes and battle effects."""

from ...domain.effects import BuffSpec, ConversionSpec, TriggerSpec
from ...precision import bp_to_f32, f32_div
from .inputs import require
from .source_models import DisplayPercent, ValueRef


def read_value(ref, parameters, *, ratio):
    if not isinstance(ref, ValueRef):
        return ref
    values = {
        r["values"][str(ref.key)] for r in parameters
        if (r["element_id"] == ref.element_id or r["element_id"] % 1000 == ref.element_suffix)
        and str(ref.key) in r["values"]
    }
    require(len(values) == 1, f"技能参数 {ref} 缺失或不唯一")
    value, = values
    return bp_to_f32(value) if ratio and ref.unit == "bp" else value

def compile_rule(context, rule, source, name, level_data):
    params = level_data.get("parameters", [])
    static = []
    triggers = []
    for term in rule.static:
        context.check_attrs({term.attr_id: 0})
        static.append({"attr_id": term.attr_id, "tags": term.tags,
                       "value": read_value(term.value, params, ratio=False)})
    for i, term in enumerate(rule.triggers, start=1):
        trigger_id = f"{source}:{i}"
        effects = []
        for j, effect in enumerate(term.effects, start=1):
            if isinstance(effect.value, DisplayPercent):
                index = effect.value.display_percent_index
                values = level_data.get("display_multipliers", [])
                require(index < len(values) and values[index].endswith("%"), f"{source} 缺少展示百分比 {index}")
                value = f32_div(float(values[index][:-1]), -100 if effect.value.negate else 100)
            else:
                value = read_value(effect.value, params, ratio=True)
            effects.append(BuffSpec(
                id=f"{trigger_id}:{j}", name=name, source=source,
                target_scope=effect.target, stat_channel=effect.channel, stage=effect.stage,
                value=value, tags=effect.tags,
                duration_sec=effect.duration, max_stacks=effect.stacks,
                stack_rule="unique_team_source" if effect.unique else
                ("stack" if effect.stacks > 1 else "refresh"),
                independent_duration=effect.independent_duration,
                team_unique_key=effect.unique, notes=effect.notes,
            ))
        for j, conversion in enumerate(term.conversions, start=len(effects) + 1):
            resolved = dict(conversion)
            for field in ("slope", "base_offset", "cap"):
                if isinstance(resolved.get(field), dict):
                    ref = ValueRef.model_validate(resolved[field])
                    raw = read_value(ref, params, ratio=False)
                    if ref.unit == "bp_per_bp":
                        resolved[field] = f32_div(bp_to_f32(raw), 10_000)
                    else:
                        resolved[field] = bp_to_f32(raw) if ref.unit == "bp" else raw
            effects.append(ConversionSpec(id=f"{trigger_id}:{j}", name=name, source=source, **resolved))
        triggers.append(TriggerSpec(
            id=trigger_id, name=name, source=source, event=term.event,
            condition=term.condition, effects=effects, active=term.active, notes=term.notes,
        ).model_dump(mode="json"))
    return {"kind": rule.kind, "static": static, "triggers": triggers}
