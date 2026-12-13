"""Replay cast attempts and measure cyclic damage on the shared battle clock."""

from math import inf

from ...domain.rotation import LoopLegality, RotationLegality, RotationSegmentDps, SegmentDps
from .legality import LOOP_LIMIT, UNKNOWN_RESOURCE, remaining
from .timeline import _Timeline, _time


def _cast_phases(actor):
    phases = {}
    for skill, branches in actor.actions.get("branches", {}).items():
        residues = tuple(actor.cast_counts.get(int(skill), 0) % variant["every"]
                         for variant in branches.get("variants", ()) if variant.get("every"))
        if residues:
            phases[skill] = residues
    return phases


def _cycle_state(timeline):
    now = timeline.t
    queued = sorted(timeline.queue)
    cast_ids = dict.fromkeys(event.cast_id for event in queued if event.cast_id is not None)
    cast_ids = {cast: index for index, cast in enumerate(cast_ids)}
    conditions = [trigger.condition or {} for group in timeline.triggers.values() for _, trigger in group]
    conditions.extend(trigger.condition or {} for _, _, _, trigger in timeline.intervals.values())
    after_actions = {}
    dropout_windows = {}
    for condition in conditions:
        if "after_action" in condition:
            action = condition["after_action"]
            after_actions[action] = max(after_actions.get(action, 0), condition.get("within_sec", inf))
        if "min_marks" in condition and (window := condition.get("persist_below_min_sec")):
            key = timeline._mark_requirement(condition)
            dropout_windows[key] = max(dropout_windows.get(key, 0), window)
    mark_windows = [condition["within_sec"] for condition in conditions if condition.get("acquired_elements")]
    max_mark_age = max(mark_windows, default=-1)
    enemy = timeline.enemy
    break_index = min(enemy.break_count, max(enemy.dynamic_toughness_steps, default=10))
    return (
        timeline.slot, timeline.combo, timeline.previous, timeline.pursuit, timeline.first_battle_step,
        timeline.legality.signature(now, cast_ids),
        tuple((remaining(event.t, now), event.context, event.hit, event.ops, event.kind, event.detached,
               event.group, cast_ids.get(event.cast_id), event.followup, event.energy, event.application) for event in queued),
        timeline.ailments.signature(now),
        tuple((key, buff.spec, buff.targets, buff.stacks, remaining(buff.until, now), buff.owner,
               tuple(remaining(end, now) for end in buff.layer_expirations), buff.layer_values)
              for key, buff in timeline.buffs.items()),
        {(unit, key): (value, remaining(end, now)) for unit, states in timeline.states.items()
         for key, (value, end) in states.items() if end > now},
        {holder: source for holder, source in timeline.miaomiao_sources.items()
         if timeline.states[holder].get("miaomiao_combo", (0, 0))[1] > now},
        timeline.marks.copy(), timeline.last_mark, remaining(timeline.light_ready, now),
        {element: _time(now, -stamp) for element, stamp in timeline.mark_history.items()
         if _time(now, -stamp) <= max_mark_age},
        {key: None if stamp is None else min(_time(now, -stamp), dropout_windows.get(key, inf))
         for key, stamp in timeline.mark_threshold_drops.items()},
        enemy.current_poise, enemy.max_poise, enemy.is_broken, break_index if enemy.enable_dynamic_toughness else 0,
        remaining(timeline.broken_until, now) if enemy.is_broken else 0,
        remaining(_time(timeline.last_poise_hit, enemy.recovery_delay_sec), now)
        if enemy.current_poise < enemy.max_poise and not enemy.is_broken else 0,
        frozenset(timeline.spent_combos), remaining(timeline.freeze_until, now),
        tuple(_time(now, -stamp) for stamp in timeline.freeze_history if now - stamp < 20),
        {key: (remaining(end, now), buff) for key, (end, buff) in timeline.break_buffs.items() if end > now},
        {key: _time(now, -stamp) if after_actions[key[1]] < inf else True
         for key, stamp in timeline.last_cast.items()
         if key[1] in after_actions and _time(now, -stamp) <= after_actions[key[1]]},
        {key: count for key, count in timeline.trigger_counts.items() if count},
        {key: count for key, count in timeline.trigger_activations.items() if count},
        {key: remaining(end, now) for key, end in timeline.trigger_ready.items() if end > now},
        {key: frozenset(seen) for key, seen in timeline.distinct_actions.items() if seen},
        {key: remaining(due, now) for key, (due, _, _, _) in timeline.intervals.items()},
        {unit: (remaining(_time(actor.busy_until, timeline.config.ai_gap_sec), now),
                {key: remaining(end, now) for key, end in actor.cooldowns.items() if end > now},
                _cast_phases(actor)) for unit, actor in timeline.actors.items() if unit[1]},
        # Random rolls reserved for inactive passives do not prevent a deterministic cycle.
        timeline.proc_rolls,
        timeline.random.getstate() if timeline.config.crit_mode == "random" else None,
        timeline.mark_random.getstate() if timeline.used_mark_rng else None,
    )


def _point(timeline):
    return timeline.t, timeline.total


def _dps(before, after):
    duration = _time(after[0], -before[0])
    damage = after[1] - before[1]
    return SegmentDps(damage=damage, duration_sec=duration, dps=damage / duration if duration > 0 else None)


def _parts(commands, loop):
    start, end = loop["start_step"], loop["end_step"]
    return (
        [cmd for cmd in commands if cmd.token.step < start],
        [cmd for cmd in commands if start <= cmd.token.step <= end],
        [cmd for cmd in commands if cmd.token.step > end],
    )


def _single_loop_metrics(new_timeline, prefix, repeat):
    timeline = new_timeline(damage=True)
    first_step = repeat[0].token.step
    opening_size = len(prefix) + sum(cmd.token.step == first_step and not cmd.inserted for cmd in repeat)
    commands = prefix + repeat * 2
    timeline.run(commands, before_step=lambda index, _: index <= opening_size, collect=False)
    # Drain the closing frame, including due periodic damage and same-frame follow-ups.
    timeline._advance(timeline.t, include_boundary=True, tail_only=True)
    opening = _dps((0, 0), _point(timeline))

    timeline = new_timeline(damage=True)
    timeline.run(prefix + repeat, collect=False, stop_new_casts=True)
    timeline.finish_damage()
    single = _dps((0, 0), (timeline.last_damage_time or 0, timeline.total))
    return opening, single


def replay_legality(team, config, registry, static, commands, loop, *, metrics=False, one_shot_warnings=None):
    timed = config if config.timing_mode == "timed" else config.model_copy(update={"timing_mode": "timed"})

    def new_timeline(*, damage):
        return _Timeline(team, timed, registry, static, damage=damage, check_legality=True)

    def single_pass_warnings():
        if one_shot_warnings is not None:
            return one_shot_warnings
        one_shot = new_timeline(damage=False)
        one_shot.run(commands, collect=False)
        return one_shot.legality.warnings

    if loop is None:
        return RotationLegality(warnings=single_pass_warnings()), None

    timeline = new_timeline(damage=True)
    check = timeline.legality
    prefix, repeat, suffix = _parts(commands, loop)
    boundaries = []
    result = LoopLegality(status="undetermined", rounds_checked=0)

    def before_step(index, _):
        offset = index - len(prefix) - 1
        if offset < 0:
            return True
        completed, position = divmod(offset, len(repeat))
        check.round = completed + 1
        if position:
            return True
        result.rounds_checked = completed
        if completed and check.warnings:
            first_warning = check.warnings[0]
            if first_warning.code not in UNKNOWN_RESOURCE:
                result.status = "failed"
                return False
            if any(warning.code != "incomplete_energy_data" for warning in check.warnings):
                return False
        state = _cycle_state(timeline)
        if completed and timeline.t == boundaries[-1][0][0]:
            result.status = "failed"
            check.round = completed
            check.command = repeat[0]
            check.warn("loop_duration", timeline.hero, repeat[0].name, "循环段必须推进战斗时间")
            return False
        for period_start, (_, entry) in enumerate(boundaries):
            if not check.warnings and state == entry:
                result.status = "closed"
                result.period_start_round = period_start + 1
                result.period_rounds = completed - period_start
                break
        boundaries.append((_point(timeline), state))
        return result.status != "closed" and completed < LOOP_LIMIT

    # One extra copy provides lookahead across the last tested boundary.
    timeline.run(prefix + repeat * (LOOP_LIMIT + 1), before_step=before_step, collect=False)
    if suffix:
        check.warnings.extend(warning for warning in single_pass_warnings()
                              if warning.original_step > loop["end_step"])
    report = RotationLegality(warnings=check.warnings, loop=result)
    if not metrics:
        return report, None

    opening, single = _single_loop_metrics(new_timeline, prefix, repeat)
    cycle = None
    if result.status == "closed":
        cycle = _dps(boundaries[result.period_start_round - 1][0], boundaries[-1][0])
    elif result.rounds_checked == LOOP_LIMIT and len(boundaries) == LOOP_LIMIT + 1:
        cycle = _dps(boundaries[1][0], boundaries[-1][0])
    return report, RotationSegmentDps(opening=opening, loop=cycle, single_loop=single)
