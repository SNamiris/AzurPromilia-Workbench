"""Run rotation previews, settlement, and factor comparisons."""

from ...domain.rotation import (
    ComboInsertPreview,
    ComboWindow,
    PreprocessReport,
    RotationConfig,
    RotationFactorComparison,
    RotationResult,
)
from ...domain.team import TeamBuildConfig
from ...registry.loader import load_registry
from ..stats.team import build_team
from .actions import ValidatorHook, _commands, _expanded, _insert
from .dsl import validate_rotation_config
from .replay import replay_legality
from .timeline import _Timeline


def _combo_windows(commands, rows, eligible, timeline, replay):
    used_cycles = set(timeline.executed_combos.values())
    windows = []
    for kind, expected_status in (("STAGE1_70PCT", "STAGE1_COMBO"), ("CRITICAL_EXECUTE", "CRITICAL_EXECUTE")):
        group = None
        for index, (command, row, spent) in enumerate(zip(commands, rows, eligible)):
            pos = row.enemy_poise_after
            cycle = pos.break_count
            if pos.status != expected_status or kind in spent or (cycle, kind) in used_cycles:
                group = None
                continue
            if (not command.last_part or command.name == "f"
                    or index + 1 < len(commands) and commands[index + 1].name == "f"):
                continue
            if group is None or group[0] != cycle:
                group = cycle, kind, []
                windows.append(group)
            group[2].append((index, command))
    result = []
    window_id = 0
    for _, kind, candidates in sorted(windows, key=lambda item: item[2][0][0]):
        previews = []
        for index, command in candidates:
            alternative = _insert(commands, {command.token.step})
            other, alt_rows = replay(alternative)
            executed = other.executed_combos.get(index + 2)
            if executed is None or executed[1] != kind:
                continue
            after = alt_rows[index + 1]
            triggers_break = after.enemy_poise_after.break_count > alt_rows[index].enemy_poise_after.break_count
            break_window = other.break_windows[after.enemy_poise_after.break_count - 1] if triggers_break and timeline.timed else None
            removed = []
            for old, new in zip(rows[index + 1:], alt_rows[index + 2:]):
                carried = {buff.id for buff in new.carried_buffs}
                for buff in old.carried_buffs:
                    if buff.id not in carried:
                        removed.append(f"遗留 Buff【{buff.name}】在原第 {old.step} 步失效")
            previews.append(ComboInsertPreview(after_step=command.token.step, triggers_break=triggers_break,
                                               break_window=break_window, broken_buffs_warning=list(dict.fromkeys(removed))))
        if previews:
            window_id += 1
            result.append(ComboWindow(window_id=window_id, kind=kind,
                                      valid_insert_after_steps=[preview.after_step for preview in previews],
                                      combo_duration_sec=timeline.common["combo_duration"], insert_previews=previews))
    return result


def preprocess_rotation(team: TeamBuildConfig, config: RotationConfig, registry=None,
                        *, validator: ValidatorHook | None = None) -> PreprocessReport:
    registry = registry if registry is not None else load_registry()
    commands = _commands(config, len(team.slots), validator)
    loop = validate_rotation_config(config, len(team.slots))["loop"]
    static = build_team(team, registry)
    check_legality = config.timing_mode == "timed"
    timeline = _Timeline(team, config, registry, static, damage=False, check_legality=check_legality)
    rows, _, eligible = timeline.run(commands)

    def replay(alternative):
        rerun = _Timeline(team, config, registry, static, damage=False, check_legality=check_legality)
        annotated, _, _ = rerun.run(alternative)
        return rerun, annotated

    legality, _ = replay_legality(team, config, registry, static, commands, loop,
                                 one_shot_warnings=timeline.legality.warnings if check_legality else None)
    return PreprocessReport(expanded_script=_expanded(commands, config.initial_slot, loop=loop), annotated_steps=rows,
                            combo_windows=_combo_windows(commands, rows, eligible, timeline, replay),
                            warnings=static.warnings, legality=legality)


def simulate_rotation(team: TeamBuildConfig, config: RotationConfig, registry=None,
                      *, validator: ValidatorHook | None = None) -> RotationResult:
    registry = registry if registry is not None else load_registry()
    commands = _commands(config, len(team.slots), validator)
    loop = validate_rotation_config(config, len(team.slots))["loop"]
    static = build_team(team, registry)
    check_legality = config.timing_mode == "timed"
    timeline = _Timeline(team, config, registry, static, damage=True, check_legality=check_legality)
    _, snapshots, _ = timeline.run(commands)
    legality, segments = replay_legality(team, config, registry, static, commands, loop, metrics=loop is not None,
                                        one_shot_warnings=timeline.legality.warnings if check_legality else None)
    summary = timeline.summary(snapshots)
    summary.segment_dps = segments
    return RotationResult(expanded_script=_expanded(commands, config.initial_slot, loop=loop), steps=snapshots,
                          summary=summary, warnings=static.warnings, legality=legality)


def compare_rotation_factors(team: TeamBuildConfig, config: RotationConfig, registry=None) -> RotationFactorComparison:
    registry = registry if registry is not None else load_registry()
    enabled, disabled = (simulate_rotation(team.model_copy(update={"enable_factors": value}), config, registry)
                         for value in (True, False))
    on, off = enabled.summary, disabled.summary
    return RotationFactorComparison(enabled=enabled, disabled=disabled,
                                    total_damage_delta=on.total_damage - off.total_damage,
                                    dps_delta=on.dps - off.dps if on.dps is not None and off.dps is not None else None)
