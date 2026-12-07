"""Settle damage, healing, shields, and poise at single precision."""

from math import ceil
from typing import Literal

from ...domain.combat import (
    CombatantState,
    CoopLinkStrikeResult,
    CritMode,
    DamageBreakdown,
    DamageSpec,
    DamageTrack,
    EnemyState,
    HealResult,
    PoiseResult,
    ShieldHpResult,
)
from ...domain.common import Element, Float32
from ...precision import bankers_round, bp_to_f32, f32, f32_add, f32_clamp, f32_div, f32_mul, f32_sub, trunc_zero
from ...registry.loader import load_registry

_ONE, _ZERO = f32(1), f32(0)

def _product(base, *multipliers):
    for multiplier in multipliers:
        base = f32_mul(base, multiplier)
    return base


def calc_effective_def(defender_def, def_pen_flat=0, def_pen_pct=0) -> Float32:
    return max(_ZERO, f32_mul(f32_sub(defender_def, def_pen_flat), f32_sub(1, def_pen_pct)))


def _defense(attacker_lv, defender_def, def_pen_flat, def_pen_pct):
    k_lv = f32_add(500, f32_mul(5, attacker_lv))
    effective = calc_effective_def(defender_def, def_pen_flat, def_pen_pct)
    return k_lv, effective, f32_div(k_lv, f32_add(k_lv, effective))


def calc_defense_mult(attacker_lv, defender_def, def_pen_flat=0, def_pen_pct=0) -> Float32:
    return _defense(attacker_lv, defender_def, def_pen_flat, def_pen_pct)[2]


def calc_elem_mult(elem_up, elem_down, weight=1) -> Float32:
    return max(_ZERO, f32_sub(f32_add(1, f32_mul(weight, elem_up)), f32_mul(weight, elem_down)))


def calc_general_mult(dmg_up, dmg_down) -> Float32:
    return max(_ZERO, f32_sub(f32_add(1, dmg_up), dmg_down))


def calc_normal_mastery_mult(mastery) -> Float32:
    return f32_add(1, f32_div(mastery, 4000))


def calc_overlimit_mastery_mult(mastery) -> Float32:
    return max(_ONE, f32_add(1, f32_div(mastery, 100)))


def _crit(chance, crit_dmg, mode, rng_int):
    rate = f32_clamp(chance, 0, 1)
    if mode == "expected":
        return rate, crit_dmg, f32_add(1, f32_mul(rate, f32_sub(crit_dmg, 1))), None
    if mode == "random":
        if rng_int is None or not 0 <= rng_int < 10_000:
            raise ValueError("随机暴击需要 0..9999 的整数掷骰")
        is_crit = bankers_round(f32_mul(chance, 10_000)) > rng_int
    else:
        is_crit = mode == "crit"
    return rate, crit_dmg, crit_dmg if is_crit else _ONE, is_crit


def calc_crit_mult(cri, cri_dmg, cri_def, cri_dmg_down, mode: CritMode, rng_int=None):
    return _crit(f32_sub(cri, cri_def), max(_ONE, f32_sub(cri_dmg, cri_dmg_down)), mode, rng_int)


def calc_overlimit_crit_mult(mastery_cr, mode: CritMode, rng_int=None):
    return _crit(mastery_cr, f32(2), mode, rng_int)


def calc_level_pressure(attacker: CombatantState, defender: CombatantState, *,
                        cancel_level_pressure=False, registry=None) -> Float32:
    delta = defender.level - attacker.level
    if (cancel_level_pressure or attacker.camp != "player" or defender.camp != "enemy"
            or not defender.level_pressure_enabled or not 1 <= delta <= 110):
        return _ONE
    registry = registry if registry is not None else load_registry()
    return f32(registry["core_dict"]["level_pressure"][str(delta)])


def calc_restraint_mult(attacker: CombatantState, defender: CombatantState, atk_elem: Element, registry=None):
    if atk_elem == Element.NONE or (attacker.camp == "enemy" and defender.camp == "player"):
        return _ZERO, _ONE
    registry = registry if registry is not None else load_registry()
    matrix = registry["core_dict"]["elements"][str(int(atk_elem))]["restraint"]
    raw = _ZERO
    for element in defender.elements:
        raw = f32_add(raw, bp_to_f32(matrix[str(int(element))]))
    if raw > 0 and defender.positive_restraint_override is not None:
        raw = defender.positive_restraint_override
    mult = f32_add(1, raw)
    if raw > 0:
        mult = f32_add(f32_add(mult, attacker.stats.restraint_bonus), defender.stats.be_restraint_bonus)
    return raw, mult


def _damage_terms(attacker, defender, spec, registry):
    atk, target = attacker.stats, defender.stats
    k_lv, effective_def, def_mult = _defense(attacker.level, target.def_, atk.def_pen_flat, atk.def_pen_pct)
    restraint_raw, restraint_mult = calc_restraint_mult(attacker, defender, spec.element, registry)
    return dict(
        k_lv=k_lv, effective_def=effective_def, def_mult=def_mult, restraint_raw=restraint_raw,
        restraint_mult=restraint_mult,
        elem_mult=calc_elem_mult(atk.elem_dmg_up.get(spec.element, 0),
                                 target.elem_dmg_down.get(spec.element, 0), spec.elem_weight),
        general_mult=calc_general_mult(atk.dmg_up, target.dmg_down),
        level_pressure=calc_level_pressure(attacker, defender, cancel_level_pressure=spec.cancel_level_pressure,
                                           registry=registry),
    )


def _base_damage(attacker, spec):
    if spec.base_override is not None:
        return spec.base_override
    return f32_mul(getattr(attacker.stats, spec.scaling_stat), f32_mul(spec.skill_mult, spec.base_mult_scale))


def _damage_result(track, defender, spec, base, mastery, part, middle, **terms):
    special = _ONE if spec.skip_special_mult else spec.special_mult
    break_base = f32_add(1, defender.stats.break_dmg_up) if defender.is_broken else _ONE
    break_direct = (f32_add(1, defender.stats.break_direct_dmg_up)
                    if defender.is_broken and track != "overlimit" else _ONE)
    raw = _product(middle, special, break_base, break_direct)
    return DamageBreakdown(
        track=track, tags=spec.tags, base_damage=base, conflict_mult=spec.conflict_mult,
        mastery_mult=mastery, part_mult=part, mid_floored=middle, special_mult=special,
        break_base_mult=break_base, break_direct_mult=break_direct, raw_float=raw,
        damage=bankers_round(raw), **terms,
    )


def calc_normal_damage(attacker: CombatantState, defender: CombatantState, spec: DamageSpec,
                       registry=None) -> DamageBreakdown:
    terms = _damage_terms(attacker, defender, spec, registry)
    atk, target = attacker.stats, defender.stats
    rate, cd, crit, is_crit = calc_crit_mult(atk.cri, atk.cri_dmg, target.cri_def, target.cri_dmg_down,
                                          spec.crit_mode, spec.rng_int)
    base, mastery = _base_damage(attacker, spec), calc_normal_mastery_mult(atk.mastery)
    acc = _product(max(_ONE, base), spec.conflict_mult, terms["def_mult"], terms["elem_mult"], terms["general_mult"],
                   mastery, spec.part_mult, crit, terms["level_pressure"], terms["restraint_mult"])
    return _damage_result("normal", defender, spec, base, mastery, spec.part_mult, max(_ONE, acc),
                          eff_crit_rate=rate, eff_crit_dmg=cd, crit_mult=crit, is_crit=is_crit, **terms)


def calc_overlimit_damage(attacker: CombatantState, defender: CombatantState, spec: DamageSpec,
                          registry=None) -> DamageBreakdown:
    terms = _damage_terms(attacker, defender, spec, registry)
    atk = attacker.stats
    rate, cd, crit, is_crit = calc_overlimit_crit_mult(atk.mastery_cr, spec.crit_mode, spec.rng_int)
    base, mastery = _base_damage(attacker, spec), calc_overlimit_mastery_mult(atk.mastery)
    acc = _product(max(_ONE, base), spec.conflict_mult, terms["def_mult"], crit, terms["elem_mult"], terms["general_mult"],
                   mastery, terms["level_pressure"], terms["restraint_mult"])
    return _damage_result("overlimit", defender, spec, base, mastery, _ONE, max(_ONE, acc),
                          eff_crit_rate=rate, eff_crit_dmg=cd, crit_mult=crit, is_crit=is_crit, **terms)


def calc_true_damage(attacker: CombatantState, defender: CombatantState, spec: DamageSpec,
                     registry=None) -> DamageBreakdown:
    base, mastery = _base_damage(attacker, spec), calc_normal_mastery_mult(attacker.stats.mastery)
    acc = _product(max(_ONE, base), spec.conflict_mult, spec.part_mult, mastery)
    return _damage_result("true", defender, spec, base, mastery, spec.part_mult, acc, is_crit=False)


def settle_damage(attacker: CombatantState, defender: CombatantState, spec: DamageSpec,
                  registry=None) -> DamageBreakdown:
    calculate = {"normal": calc_normal_damage, "overlimit": calc_overlimit_damage, "true": calc_true_damage}
    return calculate[spec.track](attacker, defender, spec, registry)

def apply_shield_and_hp(damage, current_hp: int, current_shield: int, *,
                        non_lethal=False, pure_shield_break=False) -> ShieldHpResult:
    incoming = max(0, trunc_zero(damage) if pure_shield_break else damage)
    absorbed = min(incoming, current_shield)
    output = 0 if pure_shield_break else incoming - absorbed
    protected = non_lethal and current_hp > 0 and output >= current_hp
    hp_loss = current_hp - 1 if protected else min(current_hp, output)
    return ShieldHpResult(incoming_damage=incoming, shield_absorbed=absorbed, hp_loss=hp_loss,
                          shield_after=current_shield - absorbed, hp_after=current_hp - hp_loss,
                          output_damage=output, non_lethal_triggered=protected)


def calc_heal(base_heal, heal_up=0, suffer_heal_up=0, *, force_system_heal=False, special_mult=1,
              skip_special_mult=False, current_hp=None, max_hp=None, hp_lock_ratio=1) -> HealResult:
    base = max(_ONE, f32(base_heal))
    mult = _ONE if force_system_heal else f32_add(f32_add(1, heal_up), suffer_heal_up)
    raw = _product(base, mult, _ONE if skip_special_mult else special_mult)
    amount = bankers_round(raw)
    effective = overflow = None
    if current_hp is not None and max_hp is not None:
        hp_cap = ceil(f32_mul(max_hp, hp_lock_ratio))
        effective = min(amount, max(0, hp_cap - current_hp))
        overflow = amount - effective
    return HealResult(base_heal=base, heal_mult=mult, raw_float=raw, heal_amount=amount,
                      effective_heal=effective, overflow_heal=overflow)


def calc_lifesteal(output_damage, lifesteal_rate) -> int:
    return trunc_zero(max(_ONE, f32_mul(lifesteal_rate, output_damage)))


def calc_reflect(output_damage, reflect_rate, attacker_dmg_down) -> int:
    raw = _product(f32_sub(1, attacker_dmg_down), 0.002, reflect_rate, output_damage)
    return trunc_zero(max(_ONE, raw))


def calc_coop_link_strike(accumulated_damage, mode: Literal["2p", "3p"], attacker: CombatantState,
                          defender: CombatantState, *, crit_mode: CritMode = "crit", rng_int=None,
                          cancel_level_pressure=True, registry=None) -> CoopLinkStrikeResult:
    count, a, b = {"2p": (9, 0.25, 0.1111), "3p": (8, 0.3333, 0.125)}[mode]
    base = f32_mul(accumulated_damage, a)
    hits = [calc_normal_damage(attacker, defender, DamageSpec(
        element=Element.FIRE, base_override=f32_mul(base, ratio), crit_mode=crit_mode, rng_int=rng_int,
        cancel_level_pressure=cancel_level_pressure, tags=("normal", "fire"),
    ), registry) for ratio in [b] * count + [1]]
    return CoopLinkStrikeResult(
        mode=mode, light_hit_damage=hits[0].damage, light_hit_count=count, finisher_damage=hits[-1].damage,
        total_damage=sum(hit.damage for hit in hits),
        hero_energy_gain=f32_mul(len(hits), 0.5799), kibo_energy_gain=f32_mul(len(hits), 2.2799), hits=hits,
    )


def _poise_result(track, raw, defender, pressure=_ONE):
    bounded = max(raw, defender.wdm_min) if defender.wdm_min > 0 else raw
    if defender.wdm_max > 0:
        bounded = min(bounded, defender.wdm_max)
    return PoiseResult(track=track, raw_float=raw, poise_damage=bankers_round(bounded), level_pressure=pressure)


def calc_skill_poise_damage(attacker: CombatantState, defender: CombatantState | EnemyState, skill_poise_mult,
                            *, element: Element = Element.NONE, skill_break_eff=0, conflict_mult=1,
                            damage_track: DamageTrack = "normal", cancel_level_pressure=False,
                            registry=None) -> PoiseResult:
    """Settle a hit given its additive skill efficiency, above the neutral 1×."""
    for skip, reason in (
        (defender.is_broken, "broken"), (conflict_mult < 1, "conflict"), (damage_track == "true", "true_damage"),
    ):
        if skip:
            return PoiseResult(track="skill", skipped=True, skip_reason=reason)
    if isinstance(defender, EnemyState):
        if not defender.has_poise:
            return PoiseResult(track="skill", skipped=True, skip_reason="no_poise")
        defender = defender.as_combatant()
    pressure = calc_level_pressure(attacker, defender, cancel_level_pressure=cancel_level_pressure, registry=registry)
    raw = _product(f32_mul(skill_poise_mult, attacker.stats.break_value), f32_add(1, skill_break_eff),
                   defender.stats.poise_taken_mult, defender.stats.elem_poise_taken_mult.get(element, _ONE), pressure)
    return _poise_result("skill", raw, defender, pressure)


def calc_counter_poise_damage(defender: EnemyState, parry_ratio, counter_mult=1, *,
                              conflict_mult=1) -> PoiseResult:
    for skip, reason in ((defender.is_broken, "broken"), (conflict_mult < 1, "conflict"),
                         (not defender.has_poise, "no_poise")):
        if skip:
            return PoiseResult(track="counter", skipped=True, skip_reason=reason)
    base = max(_ONE, f32_mul(defender.max_poise, parry_ratio))
    raw = _product(f32(counter_mult), base, defender.stats.poise_taken_mult,
                   defender.stats.elem_poise_taken_mult.get(Element.NONE, _ONE))
    return _poise_result("counter", raw, defender)
