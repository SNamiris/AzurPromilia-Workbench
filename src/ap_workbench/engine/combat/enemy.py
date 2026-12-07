"""Enemy templates, HP bars, and poise thresholds."""

from collections.abc import Sequence
from math import floor, isfinite

from ...domain.combat import EnemyBuildConfig, EnemyPoiseProfile, EnemyState, PoiseStatus
from ...domain.common import Element, Float32
from ...domain.stats import ELEM_CHANNELS, Stage3Stats
from ...precision import bp_to_f32, f32, f32_add, f32_div, f32_mul
from ...registry.loader import find_record, load_registry

_ZERO = f32(0)

def calc_dynamic_max_poise(base_max_poise, break_count: int, *,
                           enable_dynamic_toughness=False, steps=None) -> Float32:
    if not enable_dynamic_toughness or break_count <= 0:
        return f32(base_max_poise)
    if steps:
        step = max((step for step in steps if step <= break_count), default=0)
        delta = steps.get(step, _ZERO)
    else:
        delta = bp_to_f32(6000 * min(break_count, 10))
    return f32_mul(base_max_poise, f32_add(1, delta))


def classify_poise_status(current_poise, max_poise, *, is_broken=False,
                          stage1_ratio=0.70, critical_ratio=0.275) -> PoiseStatus:
    if is_broken or (max_poise > 0 and current_poise <= 0):
        return "BROKEN"
    if max_poise > 0:
        if critical_ratio > 0 and f32(current_poise) <= f32_mul(max_poise, critical_ratio):
            return "CRITICAL_EXECUTE"
        if stage1_ratio is not None and f32(current_poise) <= f32_mul(max_poise, stage1_ratio):
            return "STAGE1_COMBO"
    return "NORMAL"


def split_hp_bars(total_hp: int, weights: Sequence[int]) -> list[int]:
    if len(weights) < 2:
        return [total_hp]
    total_weight = sum(weights)
    bars = [total_hp * weight // total_weight for weight in weights[:-1]]
    return [*bars, total_hp - sum(bars)]


COOP_SCALING = {
    1: dict.fromkeys(("main", "sub1", "sub2"), (1, 1, 1)),
    2: {"main": (1.20, 2.56, 1.20), "sub1": (1.10, 2.40, 1.10), "sub2": (1, 2.24, 1)},
    3: {"main": (1.30, 3.96, 1.40), "sub1": (1.15, 3.60, 1.30), "sub2": (1, 3.24, 1.20)},
}


def _stat_floor(value):
    if not isfinite(value):
        raise ValueError("敌方倍率结算结果须为有限数")
    return floor(value)


def build_enemy(config: EnemyBuildConfig, registry=None) -> EnemyState:
    registry = registry if registry is not None else load_registry()
    records = registry["enemies"]
    enemy_id, row, species = None, None, {}
    enemy_type = config.enemy_type
    if config.enemy_id is not None:
        enemy_id, row = find_record(records["enemies"], config.enemy_id, "敌人")
        species = row["species_ratio"]
        if species is None:
            raise ValueError(f"敌人 {enemy_id} 缺少物种模板")
        enemy_type = row["enemy_type"]
    pack = records["packs"].get(str(config.pack_id)) if config.pack_id is not None else None
    if config.pack_id is not None and pack is None:
        raise ValueError(f"未找到关卡编组 {config.pack_id}")
    group = f"{config.difficulty_group}:{enemy_type}"
    curve = records["difficulty_curves"].get(group, {}).get(str(config.level))
    if curve is None:
        raise ValueError(f"敌人难度曲线 {group} 缺少 Lv {config.level}")

    atk_coop, hp_coop, poise_coop = COOP_SCALING[config.coop_players][config.coop_tier]

    def scaled(attr, stage, coop):
        base = floor(f32_mul(curve[attr], bp_to_f32(species.get(attr, 10_000))))
        return _stat_floor(f32_mul(_stat_floor(f32_mul(base, stage)), coop))

    defense_ratio = (bp_to_f32(species.get("3", 10_000))
                     if config.def_ratio_override is None else config.def_ratio_override)
    max_hp = scaled("5", config.stage_hp_mult, hp_coop)
    has_poise = row["has_poise"] if row else enemy_type != 3
    base_max_poise = scaled("201", config.stage_poise_mult, poise_coop)
    max_poise = base_max_poise if has_poise else 0
    stats = Stage3Stats(
        atk=scaled("1", config.stage_atk_mult, atk_coop), def_=_stat_floor(f32_mul(curve["3"], defense_ratio)),
        max_hp=max_hp, cri=bp_to_f32(species.get("7", 0)), cri_dmg=bp_to_f32(species.get("8", 15_000)),
        mastery=f32_mul(curve.get("229", 1), bp_to_f32(species.get("229", 0))),
        break_value=f32_mul(curve.get("230", 1), bp_to_f32(species.get("230", 0))),
        mastery_cr=bp_to_f32(species.get("231", 0)), poise_taken_mult=bp_to_f32(species.get("202", 10_000)),
        **{name: {element: bp_to_f32(species[str(start + element)])
                  for element in Element if str(start + element) in species}
           for name, start in ELEM_CHANNELS.items()},
        break_dmg_up=bp_to_f32(species.get("221", 5000)), break_direct_dmg_up=bp_to_f32(species.get("234", 0)),
    )
    combo = row["stage1_combo_point_bp"] if row else 7000 if has_poise else None
    critical = row["critical_break_point_bp"] if row else {1: 2750, 2: 2500, 3: 0}[enemy_type]
    elements = config.elements_override
    if elements is None:
        elements = row["elements"] if row else [Element.NONE]
    dynamic = config.enable_dynamic_toughness
    if dynamic is None:
        dynamic = pack["enable_dynamic_toughness"] if pack else False
    steps = {int(k): bp_to_f32(value) for k, value in pack["dynamic_toughness_steps"].items()} if pack else {}
    return EnemyState(
        enemy_id=enemy_id, name=row["name"] if row else "标准木桩", enemy_type=enemy_type,
        level=config.level, elements=elements, stats=stats, max_hp=max_hp,
        hp_bars=split_hp_bars(max_hp, row["hp_bar_weights"] if row else ()), has_poise=has_poise,
        base_max_poise=base_max_poise, max_poise=max_poise, current_poise=max_poise,
        break_duration_sec=f32_div(species.get("219", 11_000), 1000),
        recovery_delay_sec=f32_div(species.get("217", 60_000), 1000), recovery_rate=bp_to_f32(species.get("218", 1000)),
        stage1_combo_ratio=bp_to_f32(combo) if combo is not None else None, critical_break_ratio=bp_to_f32(critical),
        wdm_min=species.get("215", -1), wdm_max=species.get("216", -1),
        level_pressure_enabled=not config.cancel_level_pressure and (not pack or pack["level_pressure_type"] == 1),
        enable_dynamic_toughness=dynamic, dynamic_toughness_steps=steps,
        diminishing_returns=row["diminishing_returns"] if row else False,
    )


def poise_profile(state: EnemyState) -> EnemyPoiseProfile:
    return EnemyPoiseProfile(
        has_poise=state.has_poise, base_max_poise=state.base_max_poise,
        poise_taken_mult=state.stats.poise_taken_mult, stage1_combo_ratio=state.stage1_combo_ratio,
        critical_break_ratio=state.critical_break_ratio, break_duration_sec=state.break_duration_sec,
        enable_dynamic_toughness=state.enable_dynamic_toughness, diminishing_returns=state.diminishing_returns,
    )
