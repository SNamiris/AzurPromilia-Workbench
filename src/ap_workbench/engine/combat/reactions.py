"""Elemental marks and overlimit reactions."""

from ...domain.combat import DamageBreakdown, DamageSpec
from ...domain.common import Element
from ...domain.effects import BuffSpec
from ...precision import f32, f32_mul
from ..stats.stage3 import eval_stage3
from .settlement import settle_damage


def _mark_effect(name, *effects):
    def buffs(stacks):
        return tuple(BuffSpec(id=f"mark:{name}:{channel}", name=name, source=f"mark:{name}",
                              target_scope="team", stat_channel=channel, stage=stage,
                              value=f32_mul(stacks, rate)) for channel, stage, rate in effects)
    return buffs


MARK_EFFECTS = {
    Element.FIRE: _mark_effect("火印记·狂热", ("atk", "stage3_pct", 0.005)),
    Element.WIND: _mark_effect("风印记·疾风", ("sp_get_up", "stage3_flat", 0.004)),
    Element.EARTH: _mark_effect("地印记·固守", ("break_eff", "stage3_flat", 0.006)),
    Element.WOOD: _mark_effect("木印记·萌芽", ("mastery_cr", "stage3_flat", 0.002)),
    Element.ICE: _mark_effect("冰印记·冰澈", ("def_pen_pct", "stage3_flat", 0.003)),
    Element.WATER: _mark_effect("水印记·泉涌", ("dmg_up", "stage3_flat", 0.004)),
    Element.THUNDER: _mark_effect("雷印记·充盈", ("cri", "stage3_flat", 0.002), ("cri_dmg", "stage3_flat", 0.004)),
    Element.LIGHT: _mark_effect("光印记·平和"),
    Element.DARK: _mark_effect("暗印记·神秘", ("all_elem_dmg_up", "stage3_flat", 0.004)),
}
OVERLIMIT_SECONDARY = {
    Element.FIRE: {"track": "overlimit", "skill_mult_per_mark": f32(0.10),
                   "ticks": 6, "tick_interval_sec": f32(1), "duration_sec": f32(6.1), "tags": ("dot", "fire")},
    Element.WIND: {"channel": "energy_restore", "stage": "special", "target": "self", "per_mark": f32(0.30)},
    Element.EARTH: {"channel": "poise_taken_mult", "stage": "stage3_flat", "target": "enemy",
                    "per_mark": f32(0.002), "duration_sec": f32(15)},
    Element.WOOD: {"channel": "mastery", "stage": "stage3_pct", "target": "team",
                   "per_mark": f32(0.006), "duration_sec": f32(15)},
    Element.ICE: {"channel": "freeze", "stage": "special", "target": "enemy", "duration_sec_per_mark": f32(0.5)},
    Element.WATER: {"channel": "def_", "stage": "stage3_pct", "target": "enemy",
                    "per_mark": f32(-0.005), "duration_sec": f32(15)},
    Element.THUNDER: {"channel": "def_pen_pct", "stage": "stage3_flat", "target": "self",
                      "per_mark": f32(0.003), "duration_sec": f32(15)},
    Element.LIGHT: {"track": "true", "skill_mult_per_mark": f32(0.30), "tags": ()},
    Element.DARK: {"channel": "all_elem_dmg_down", "stage": "stage3_flat", "target": "enemy",
                   "per_mark": f32(-0.004), "duration_sec": f32(15)},
}

def _mark_damage(attacker, defender, marks, element, track, ratio, tags, *, registry=None,
                 buffs=(), pool=None, stage2_tagged=None, **hit):
    if buffs or pool is not None or stage2_tagged:
        stats = eval_stage3(attacker.stats, pool, buffs, stage2_tagged, active_tags=tags, registry=registry)
        attacker = attacker.model_copy(update={"stats": stats})
    spec = DamageSpec(track=track, element=element, skill_mult=f32_mul(marks, ratio), tags=tags, **hit)
    return settle_damage(attacker, defender, spec, registry)


def calc_overlimit_burst(attacker, defender, marks, element: Element, **options) -> DamageBreakdown:
    return _mark_damage(attacker, defender, marks, element, "overlimit", 0.40,
                        ("overlimit", Element(element).name.lower()), **options)


def calc_fire_overlimit_burn_tick(attacker, defender, marks, **options) -> DamageBreakdown:
    fire = OVERLIMIT_SECONDARY[Element.FIRE]
    return _mark_damage(attacker, defender, marks, Element.FIRE, fire["track"],
                        fire["skill_mult_per_mark"], fire["tags"], **options)


def calc_light_mark_periodic(attacker, defender, marks, **options) -> DamageBreakdown:
    return _mark_damage(attacker, defender, marks, Element.LIGHT, "overlimit", 0.01,
                        ("normal", "light"), **options)


def calc_light_overlimit_true_followup(attacker, defender, marks, **options) -> DamageBreakdown:
    light = OVERLIMIT_SECONDARY[Element.LIGHT]
    return _mark_damage(attacker, defender, marks, Element.NONE, light["track"],
                        light["skill_mult_per_mark"], light["tags"], **options)
