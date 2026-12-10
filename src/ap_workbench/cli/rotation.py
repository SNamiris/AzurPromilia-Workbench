"""Compute and display rotation reports."""

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.engine.rotation.service import compare_rotation_factors, preprocess_rotation, simulate_rotation


def _rotation_time(seconds):
    return f"{seconds:.2f}s" if seconds is not None else "—"


def _print_legality(legality, *, include_first_round=True):
    if legality is None:
        return
    for warning in legality.warnings:
        if include_first_round or warning.round not in (None, 1):
            _print_legality_warning(warning)
    if loop := legality.loop:
        if loop.status == "closed":
            first = loop.period_start_round
            last = first + loop.period_rounds - 1
            print(f"循环可持续 · 已检查 {loop.rounds_checked}/5 轮 · 稳态第 {first}–{last} 轮")
        elif loop.status == "failed":
            print(f"循环不可行 · 已检查 {loop.rounds_checked}/5 轮")
        else:
            print(f"已检查 {loop.rounds_checked}/5 轮 · 长期未判定")


def _print_legality_warning(warning):
    round_label = f"第 {warning.round} 轮 · " if warning.round is not None else ""
    print(f"      告警 · {round_label}原第 {warning.original_step} 步 · "
          f"{warning.actor} {warning.action} · {warning.message}")


def _print_segment_dps(summary, legality):
    if not (segments := summary.segment_dps):
        return
    loop_label = "循环段 DPS" if legality.loop.status != "undetermined" else "循环段观察 DPS"
    for name, segment in (("一次性段 DPS", segments.opening), (loop_label, segments.loop),
                          ("一次性段 + 一次循环段 DPS", segments.single_loop)):
        value = f"{segment.dps:,.2f}（{segment.damage:,} / {segment.duration_sec:.3f}s）" if (
            segment is not None and segment.dps is not None) else "—"
        print(f"{name}  {value}")


def _print_preprocess(report):
    rows_by_step, rows_by_action, step_warnings = {}, {}, {}
    for step in report.annotated_steps:
        rows_by_step.setdefault(step.original_step, step.step)
        rows_by_action.setdefault((step.original_step, step.action), step.step)
    for warning in report.legality.warnings if report.legality else ():
        if warning.round in (None, 1):
            row = rows_by_action.get((warning.original_step, warning.action), rows_by_step.get(warning.original_step))
            step_warnings.setdefault(row, []).append(warning)
    print("步位  原始  时间窗              前台 / 动作  剩余架势")
    for step in report.annotated_steps:
        times = "–".join(_rotation_time(t) for t in step.time_range) if step.time_range else "—"
        poise = step.enemy_poise_after
        print(f"{step.step:>4}  {step.original_step:>4}  {times:<19} {step.actor} / {step.action}  "
              f"{poise.current:g}/{poise.max:g} ({poise.pct:.1f}%)")
        if step.carried_buffs:
            print("      遗留", "、".join(buff.name for buff in step.carried_buffs))
        if step.triggered_buffs:
            print("      触发", "、".join(buff.name for buff in step.triggered_buffs))
        for warning in step_warnings.get(step.step, ()):
            _print_legality_warning(warning)
    for window in report.combo_windows:
        label = "濒危斩杀" if window.kind == "CRITICAL_EXECUTE" else "一阶段"
        print(f"\n合击窗 {window.window_id}　{label}　耗时 {_rotation_time(window.combo_duration_sec)}")
        for preview in window.insert_previews:
            details = ""
            if preview.break_window:
                details = " 破韧 " + "–".join(_rotation_time(t) for t in preview.break_window)
            print(f"  原始第 {preview.after_step} 步后插入{details}")
            for warning in preview.broken_buffs_warning:
                print(f"    {warning}")
    for warning in step_warnings.get(None, ()):
        _print_legality_warning(warning)
    _print_legality(report.legality, include_first_round=False)


def _print_rotation_summary(enabled, disabled=None):
    def rows(summary):
        breaks = summary.break_summary
        return (
            f"{summary.normal_dmg:,}", f"{summary.overlimit_dmg:,}", f"{summary.true_dmg:,}", f"{summary.kibo_dmg:,}",
            f"{summary.total_damage:,}", _rotation_time(summary.duration_sec),
            f"{summary.dps:,.2f}" if summary.dps is not None else "—", str(breaks.break_count),
            _rotation_time(breaks.first_break_sec), f"{breaks.break_damage:,}", f"{breaks.break_damage_ratio:.2%}",
        )

    labels = ("常规伤害", "超限伤害", "真实伤害", "奇波伤害", "总伤害", "耗时", "DPS", "破韧次数", "首次破韧",
              "破韧窗内伤害", "破韧窗内占比")
    columns = (rows(enabled),)
    if disabled is not None:
        columns += (rows(disabled),)
        print(f"{'结算项':　<8} {'启用因子':>10} {'停用因子':>10}")
    for label, values in zip(labels, zip(*columns)):
        heading = f"{label:<16}" if label.isascii() else f"{label:　<8}"
        print(heading + "".join(f" {value:>14}" for value in values))


def run_rotation(args, team, registry):
    config = RotationConfig(script=args.script, initial_slot=args.initial_slot,
                            timing_mode=args.timing, kibo_auto_skill_mode=args.auto_skills,
                            combo_insertions=args.insert_f, include_kibo_damage=not args.no_kibo_dmg)
    if args.pass1_only:
        result = preprocess_rotation(team, config, registry)
    elif args.compare_factors:
        result = compare_rotation_factors(team, config, registry)
    else:
        result = simulate_rotation(team, config, registry)

    if args.format == "json":
        print(result.model_dump_json(indent=2))
    elif args.pass1_only:
        _print_preprocess(result)
    elif args.compare_factors:
        _print_rotation_summary(result.enabled.summary, result.disabled.summary)
        for label, item in (("启用因子", result.enabled), ("停用因子", result.disabled)):
            if item.legality and (item.legality.warnings or item.legality.loop):
                print(label)
                _print_legality(item.legality)
                _print_segment_dps(item.summary, item.legality)
        print(f"总伤害差 {result.total_damage_delta:+,}")
        if result.dps_delta is not None:
            print(f"DPS 差 {result.dps_delta:+,.2f}")
    else:
        print("步位  槽位  动作              步伤害")
        for step in result.steps:
            print(f"{step.step_index:>4}  {step.active_slot:>4}  {step.action:<10} {step.step_settlement.step_total_dmg:>12,}")
        print()
        _print_rotation_summary(result.summary)
        _print_legality(result.legality)
        _print_segment_dps(result.summary, result.legality)
