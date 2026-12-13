"""Apply conditional effects and conversions to live panels."""

from collections import defaultdict
from collections.abc import Collection, Sequence

from ...domain.common import Element, Float32
from ...domain.effects import BuffSpec, ConversionSpec, Stage3ModifierPool
from ...domain.stats import (
    ELEM_CHANNELS,
    ELEM_TAG_MAP,
    STAGE2_TAG_GROUPS,
    STAGE3_ATTRS,
    PanelStats,
    Stage1Bucket,
    Stage2Modifiers,
    Stage3Stats,
)
from ...precision import bp_to_f32, f32, f32_add, f32_mul, trunc_zero
from ...registry.loader import load_registry

_ONE, _ZERO = f32(1), f32(0)


def tags_match(buff_tags: Collection[str], active_tags: Collection[str]) -> bool:
    elements = ELEM_TAG_MAP.keys() & buff_tags
    actions = set(buff_tags) - elements
    return (not elements or not elements.isdisjoint(active_tags)) and (
        not actions or not actions.isdisjoint(active_tags)
    )


def _attr_channel(attr):
    for channel, start in ELEM_CHANNELS.items():
        if start <= attr < start + 10:
            return f"{channel}:{attr - start}"
    return STAGE3_ATTRS.get(attr, f"other:{attr}")


def _channels(channel, tags=()):
    if channel == "poise_damage_taken":
        yield "poise_taken_mult"
    elif channel.startswith("all_elem_") or channel in ELEM_CHANNELS:
        elements = () if channel.startswith("all_") else (ELEM_TAG_MAP[t] for t in tags if t in ELEM_TAG_MAP)
        for element in sorted(set(elements)) or Element:
            yield f"{channel.removeprefix('all_')}:{int(element)}"
    else:
        yield channel


def _tagged_values(stage2_tagged, active_tags):
    if isinstance(stage2_tagged, Stage2Modifiers):
        # The contribution log retains both tag axes and each effect's identity.
        for item in stage2_tagged.contributions:
            if item.bucket == "tagged" and tags_match(item.tags, active_tags):
                yield item.attr_id, item.value
    elif stage2_tagged:
        # Phase 1 projects each shared equipment entry into both action buckets.
        seen = set()
        for tag, values in stage2_tagged.items():
            if tag in active_tags:
                for attr, value in values.items():
                    key = (STAGE2_TAG_GROUPS.get(tag, tag), attr, value)
                    if key not in seen:
                        seen.add(key)
                        yield attr, value


def eval_conversion(
    spec: ConversionSpec, source_stage2_live: PanelStats, *, source_stage1: Stage1Bucket | None = None,
) -> BuffSpec:
    if isinstance(source_stage2_live, Stage3Stats):
        raise ValueError("属性转化须读取二阶实时面板")
    source = source_stage2_live
    if spec.source_stage == "stage1_base":
        if source_stage1 is None:
            raise ValueError("基础属性转化须提供一阶面板")
        source = source_stage1
    value = f32_add(spec.base_offset, f32_mul(getattr(source, spec.source_stat), spec.slope))
    if spec.cap is not None:
        # A negative cap limits the magnitude of a reduction (e.g. elemental vulnerability).
        value = max(value, spec.cap) if spec.cap < 0 else min(value, spec.cap)
    target = {"kibo": "partner", "target_ally": "self"}.get(spec.target_owner, spec.target_owner)
    return BuffSpec(id=spec.id, name=spec.name, source=spec.source, target_scope=target,
                    stat_channel=spec.target_stat, stage=spec.target_stage, value=value,
                    duration_sec=spec.duration_sec, notes=spec.notes, team_unique_key=spec.team_unique_key,
                    max_stacks=spec.max_stacks,
                    stack_rule="unique_team_source" if spec.team_unique_key else "stack" if spec.max_stacks > 1 else "refresh")


def eval_stage3(
    stage2_live: PanelStats, pool: Stage3ModifierPool | None = None, buffs: Sequence[BuffSpec] = (),
    stage2_tagged: dict[str, dict[int, Float32]] | Stage2Modifiers | None = None,
    active_tags: Collection[str] = (), is_snapshot: bool = False, registry=None,
) -> Stage3Stats:
    registry = registry if registry is not None else load_registry()
    attrs = registry["core_dict"]["battle_info"]
    pool = pool if pool is not None else Stage3ModifierPool()
    buckets = {stage: defaultdict(lambda: _ZERO) for stage in ("stage3_base", "stage3_pct", "stage3_flat")}
    for stage, values in zip(buckets, (pool.battle_base_delta, pool.battle_pct, pool.battle_flat)):
        for channel, value in values.items():
            for key in _channels(channel):
                buckets[stage][key] = f32_add(buckets[stage][key], value)

    flat = buckets["stage3_flat"]
    for attr, value in _tagged_values(stage2_tagged, active_tags):
        key = _attr_channel(attr)
        flat[key] = f32_add(flat[key], value)
    for buff in (*pool.tagged_modifiers, *buffs):
        if buff.stage in buckets and tags_match(buff.tags, active_tags):
            bucket = buckets[buff.stage]
            for key in _channels(buff.stat_channel, buff.tags):
                bucket[key] = f32_add(bucket[key], buff.value)

    overrides = {key: value for channel, value in pool.overrides.items() for key in _channels(channel)}
    base, pct, flat = buckets.values()
    changed = base.keys() | pct.keys() | flat.keys() | overrides.keys()

    def evaluate(key, attr, initial):
        if key in overrides:
            return overrides[key]
        value = f32_add(f32_mul(f32_add(initial, base[key]), f32_add(1, pct[key])), flat[key])
        row = attrs[str(attr)]
        scale = bp_to_f32 if row["isRatio"] else f32
        if row["useMinimumValue"]:
            value = max(value, scale(row["minimumValue"]))
        if row["useMaximumValue"]:
            value = min(value, scale(row["maximumValue"]))
        return value

    result = {}
    for attr, name in STAGE3_ATTRS.items():
        default = stage2_live.other.get(attr, Stage3Stats.model_fields[name].default)
        result[name] = evaluate(name, attr, getattr(stage2_live, name, default))
    if not is_snapshot:
        result["max_hp"] = f32(trunc_zero(result["max_hp"]))

    for name, start in ELEM_CHANNELS.items():
        neutral = _ONE if name == "elem_poise_taken_mult" else _ZERO
        initial = getattr(stage2_live, name, {})
        result[name] = {}
        for element in Element:
            key, attr = f"{name}:{int(element)}", start + int(element)
            if element in initial or attr in stage2_live.other or key in changed:
                result[name][element] = evaluate(
                    key, attr, initial.get(element, stage2_live.other.get(attr, neutral)),
                )
    consumed = STAGE3_ATTRS.keys() | {start + element for start in ELEM_CHANNELS.values() for element in Element}
    other = stage2_live.other.keys() - consumed
    other.update(int(key.removeprefix("other:")) for key in changed if key.startswith("other:"))
    result["other"] = {attr: evaluate(f"other:{attr}", attr, stage2_live.other.get(attr, _ZERO))
                       for attr in sorted(other)}
    return Stage3Stats(**result)
