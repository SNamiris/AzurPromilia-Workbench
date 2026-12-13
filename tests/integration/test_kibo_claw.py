"""5101204 rolls once per own direct hit. Its neutral follow-up must not roll again."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.team import build_team


def party(*pets):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero}, "kibo": {"pet_id": pet}}
        for hero, pet in zip((109002, 101010), pets)
    ]})


@pytest.mark.parametrize("pet", [500354, 500355, 500490, 500599, 500600, 500601])
def test_claw_same_time_hits_roll_independently_and_cannot_recurse(registry, pet):
    team = party(pet)
    cfg = RotationConfig(script="", kibo_auto_skill_mode="OFF")
    clock = _Timeline(team, cfg, registry, build_team(team, registry), damage=True)
    # Two primary crit/chance pairs straddling 20%, then only one follow-up crit roll.
    rolls = iter([5000, 1999, 5000, 2000, 5000])
    clock.random.randrange = lambda n: next(rolls)
    source = _Context((1, True), "qs1", Element.DARK)
    for _ in range(2):
        clock._hit({"mult": 1}, source)
    clock._advance(0, include_boundary=True)
    assert not list(rolls) and not clock.queue
    first, second, claw = clock.settlement.breakdown
    assert first.base_damage == second.base_damage
    assert claw.base_damage == pytest.approx(first.base_damage * 0.46)
    assert claw.track == "normal" and claw.tags == ("撕裂之爪", "none", "kibo_followup")
    event, = clock.parallel
    assert (event.slot, event.action, event.t, event.dmg) == (1, "撕裂之爪", 0, claw.damage)
    assert clock.settlement.poise_damage > 0


def test_claw_skips_hero_healing_dot_and_non_damage_events_and_is_scoped_to_owner(registry):
    team = party(500599, 500601)
    cfg = RotationConfig(script="", kibo_auto_skill_mode="OFF")
    clock = _Timeline(team, cfg, registry, build_team(team, registry), damage=True)
    # Every eligible roll succeeds, including those that would result from an accidental second owner.
    rolls = iter([0] * 6)
    clock.random.randrange = lambda n: next(rolls)
    kibo = _Context((1, True), "q")
    clock._hit({"mult": 1}, _Context((1, False), "a1"))
    clock._hit({"mult": 0, "heal": True}, kibo)
    clock._hit({"mult": 0, "mark_add": {"3": 1}}, kibo)
    clock._hit({"mult": 0, "poise_mult": 0.1}, kibo)
    clock._hit({"mult": 0.02, "tags": ["dot"]}, kibo)
    assert not clock.queue
    clock._hit({"mult": 1}, _Context((2, True), "f"))
    clock._advance(0, include_boundary=True)
    event, = clock.parallel
    assert (event.slot, event.source, event.action) == (2, "羊面悍狼", "撕裂之爪")
    assert not list(rolls)


@pytest.mark.parametrize(("mode", "times", "total"), [
    ("timed", [2.133333333, 2.383333333], 7315),
    ("step", [None], 7314),
])
def test_claw_fixed_seed_rotation_preserves_marks_and_resources(registry, mode, times, total):
    # Random(0). Step mode groups all impacts at t=0, timed mode interleaves later bleed ticks.
    team = party(500599)
    config = RotationConfig(script="[q w(8)]", timing_mode=mode, kibo_auto_skill_mode="OFF")
    kibos = registry["kibos"]
    no_claw = kibos["intrinsic_skills"].copy()
    del no_claw["5101204"]
    baseline = simulate_rotation(team, config, registry | {"kibos": kibos | {"intrinsic_skills": no_claw}})
    preview = preprocess_rotation(team, config, registry)
    result = simulate_rotation(team, config, registry)
    hidden = simulate_rotation(team, config.model_copy(update={"include_kibo_damage": False}), registry)
    assert preview.legality == result.legality == baseline.legality == hidden.legality
    assert result.legality.loop.status == "failed"
    assert [(w.round, w.original_step, w.code, w.energy) for w in result.legality.warnings] == [
        (2, 1, "cooldown", None), (2, 1, "energy", 0),
    ]
    assert result.summary.total_damage == result.summary.kibo_dmg == total
    assert hidden.summary.total_damage == 0
    for planned, step, old, masked in zip(preview.annotated_steps, result.steps, baseline.steps, hidden.steps):
        assert planned.enemy_poise_after == step.enemy_state.poise == masked.enemy_state.poise
        assert step.team_marks_after == old.team_marks_after == masked.team_marks_after
        assert [h for h in step.step_settlement.breakdown if "kibo_followup" not in h.tags] == old.step_settlement.breakdown
    events = [e for s in result.steps for e in s.parallel_events_settled if e.type == "kibo_followup"]
    assert [e.t for e in events] == times
    assert [e.dmg for e in events] == [254] * len(times)
    assert result.summary.total_damage - baseline.summary.total_damage == sum(e.dmg for e in events)
    assert baseline.steps[-1].enemy_state.poise.current - result.steps[-1].enemy_state.poise.current == 32 * len(times)
