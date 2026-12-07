"""Enemy and combatant state, damage, healing, shielding, and poise."""

from typing import Annotated, Literal

from pydantic import Field

from .common import Element, Float32, IdOrName, Model
from .stats import Stage3Stats

Camp = Literal["player", "enemy"]
DamageTrack = Literal["normal", "overlimit", "true"]
CritMode = Literal["expected", "crit", "non_crit", "random"]
PoiseStatus = Literal["NORMAL", "STAGE1_COMBO", "CRITICAL_EXECUTE", "BROKEN"]
RngRoll = Annotated[int, Field(ge=0, lt=10_000)]

class EnemyBuildConfig(Model):
    enemy_id: IdOrName | None = None
    level: int = Field(default=100, ge=1, le=110)
    difficulty_group: int = 1001
    enemy_type: Literal[1, 2, 3] = 1
    pack_id: int | None = None
    stage_atk_mult: Float32 = 1
    stage_hp_mult: Float32 = 1
    stage_poise_mult: Float32 = 1
    coop_players: Literal[1, 2, 3] = 1
    coop_tier: Literal["main", "sub1", "sub2"] = "main"
    def_ratio_override: Float32 | None = None
    elements_override: list[Element] | None = None
    cancel_level_pressure: bool = False
    enable_dynamic_toughness: bool | None = None


class EnemyPoiseProfile(Model):
    has_poise: bool
    base_max_poise: Float32
    poise_taken_mult: Float32
    stage1_combo_ratio: Float32 | None
    critical_break_ratio: Float32
    break_duration_sec: Float32
    enable_dynamic_toughness: bool
    diminishing_returns: bool


class EnemyState(Model):
    enemy_id: int | None
    name: str
    enemy_type: Literal[1, 2, 3]
    level: int
    elements: list[Element]
    stats: Stage3Stats
    max_hp: int
    hp_bars: list[int]
    has_poise: bool
    base_max_poise: Float32
    max_poise: Float32
    current_poise: Float32
    break_count: int = 0
    is_broken: bool = False
    break_duration_sec: Float32
    recovery_delay_sec: Float32
    recovery_rate: Float32
    stage1_combo_ratio: Float32 | None
    critical_break_ratio: Float32
    wdm_min: Float32 = -1
    wdm_max: Float32 = -1
    level_pressure_enabled: bool = True
    enable_dynamic_toughness: bool = False
    dynamic_toughness_steps: dict[int, Float32] = Field(default_factory=dict)
    diminishing_returns: bool = False
    positive_restraint_override: Float32 | None = None

    def as_combatant(self) -> "CombatantState":
        return CombatantState(
            level=self.level, camp="enemy", elements=self.elements, stats=self.stats,
            is_broken=self.is_broken, level_pressure_enabled=self.level_pressure_enabled,
            wdm_min=self.wdm_min, wdm_max=self.wdm_max, positive_restraint_override=self.positive_restraint_override,
        )


class CombatantState(Model):
    level: int
    camp: Camp
    elements: list[Element]
    stats: Stage3Stats
    is_broken: bool = False
    level_pressure_enabled: bool = True
    wdm_min: Float32 = -1
    wdm_max: Float32 = -1
    positive_restraint_override: Float32 | None = None


class DamageSpec(Model):
    track: DamageTrack = "normal"
    element: Element = Element.NONE
    scaling_stat: Literal["atk", "def_", "max_hp", "mastery"] = "atk"
    skill_mult: Float32 = 1
    base_mult_scale: Float32 = 1
    base_override: Float32 | None = None
    elem_weight: Float32 = 1
    part_mult: Float32 = 1
    conflict_mult: Float32 = 1
    special_mult: Float32 = 1
    skip_special_mult: bool = False
    crit_mode: CritMode = "expected"
    rng_int: RngRoll | None = None
    cancel_level_pressure: bool = False
    tags: tuple[str, ...] = ()


class DamageBreakdown(Model):
    track: DamageTrack
    tags: tuple[str, ...] = ()
    base_damage: Float32
    conflict_mult: Float32
    k_lv: Float32 = 0
    effective_def: Float32 = 0
    def_mult: Float32 = 1
    elem_mult: Float32 = 1
    general_mult: Float32 = 1
    mastery_mult: Float32
    part_mult: Float32 = 1
    eff_crit_rate: Float32 = 0
    eff_crit_dmg: Float32 = 1
    crit_mult: Float32 = 1
    is_crit: bool | None = None
    level_pressure: Float32 = 1
    restraint_raw: Float32 = 0
    restraint_mult: Float32 = 1
    mid_floored: Float32
    special_mult: Float32
    break_base_mult: Float32
    break_direct_mult: Float32 = 1
    raw_float: Float32
    damage: int


class ShieldHpResult(Model):
    incoming_damage: int
    shield_absorbed: int
    hp_loss: int
    shield_after: int
    hp_after: int
    output_damage: int
    non_lethal_triggered: bool


class HealResult(Model):
    base_heal: Float32
    heal_mult: Float32
    raw_float: Float32
    heal_amount: int
    effective_heal: int | None = None
    overflow_heal: int | None = None


class PoiseResult(Model):
    track: Literal["skill", "counter"]
    skipped: bool = False
    skip_reason: str | None = None
    raw_float: Float32 = 0
    poise_damage: int = 0
    level_pressure: Float32 = 1


class CoopLinkStrikeResult(Model):
    mode: Literal["2p", "3p"]
    light_hit_damage: int
    light_hit_count: int
    finisher_damage: int
    total_damage: int
    hero_energy_gain: Float32
    kibo_energy_gain: Float32
    hits: list[DamageBreakdown]
