"""Check conditional Kibo tracks and the dragon's landing, breath and ember windows."""

from collections import Counter

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def party(pet, stage=0):
    return TeamBuildConfig.model_validate({
        "slots": [{"hero": {"hero_id": 101010}, "kibo": {"pet_id": pet, "starsoul_stage": stage}}],
    })


def config(script):
    return RotationConfig(script=script, kibo_auto_skill_mode="OFF", crit_mode="non_crit")


@pytest.mark.parametrize("pet,skill,period,base,frames", [
    *((p, 507082, 6, 8, [10] + [16] * 3 + [17.8] * 3 + [19.6] * 3 + [21.4] * 3)
      for p in (500175, 500249, 500819)),
    *((p, 508029, 7, 4, [157, 157, 181, 181, 205, 217, 229, 235, 253, 253])
      for p in (500313, 500366, 500755)),
    (500320, 509021, 4, 3, [36, 69, 69, 69, 69, 69]),
])
def test_repeated_kibo_actions_only_emit_the_selected_branches(registry, pet, skill, period, base, frames):
    team = party(pet)
    clock = _Timeline(team, config("w(1)"), registry, build_team(team, registry), damage=True)
    actor = clock.actors[clock.kibo]
    slot, action = next((i, bp) for i, bp in enumerate(clock._small(actor), 1) if bp["skill_id"] == skill)
    for attempt in range(1, 2 * period + 2):
        start = clock.t
        before = len(clock.parallel)
        clock._cast_kibo(clock.kibo, action, f"qs{slot}", "kibo_auto_hit")
        clock._advance(start + 5, include_boundary=True)
        contacts = [event for event in clock.parallel[before:] if event.dmg]
        if attempt % period:
            assert len(contacts) == base
        else:
            assert [(event.t - start) * 60 for event in contacts] == pytest.approx(frames)
        assert not clock.queue


@pytest.mark.parametrize("stage,level", [(0, 1), (1, 2), (3, 3), (4, 4), (5, 5)])
def test_candied_haws_uses_pet_ultra_replacement_and_per_level_parameters(registry, stage, level):
    skills = registry["kibos"]["skills"]
    panel = skills["50074801"]["levels"][str(level)]["display_multipliers"]
    params = skills["50074811"]["levels"][str(level)]["parameters"]
    attack = next(row["values"]["1"] for row in params if row["element_id"] == 500748022)
    assert attack == pytest.approx(float(panel[2][:-1]) * 100)
    team = party(500748, stage)
    branch, = registry["actions"]["kibos"]["500748"]["branches"]["50074801"]["variants"]
    assert branch["action"]["full_duration"] == 330 / 60
    axis = config("q w(3.99) q w(5.5)")
    result = simulate_rotation(team, axis, registry)
    hits = [event for step in result.steps for event in step.parallel_events_settled if event.dmg and event.t >= 4]
    assert [event.t for event in hits] == pytest.approx([4 + f / 60 for f in (1, 90, 180, 270)])
    assert len({event.dmg for event in hits}) == 1
    assert not result.legality.warnings
    assert result.legality == preprocess_rotation(team, axis, registry).legality


DRAGON_FRAMES = [86, 86, 92, 112, 112, 112, 130, 130, 186, 186, 186, 204, 204, 222, 288, 288, 294, 300, 300]
DRAGON_POISE = {32: 1210, 40: 610, 14: 1210, 23: 300, 42: 240, 21: 610, 24: 610, 41: 810}


@pytest.mark.parametrize("stage,level,totals", [
    (0, 1, [27150, 51550, 40730]), (1, 2, [32570, 61890, 48860]),
    (3, 3, [40720, 77360, 61070]), (4, 4, [48870, 92870, 73310]), (5, 5, [54290, 103170, 81440]),
])
def test_dragon_uses_client_elements_without_repeating_overlapping_sweeps(registry, stage, level, totals):
    bp = registry["actions"]["kibos"]["500766"]["q"]
    data = registry["kibos"]["skills"]["50076601"]["levels"][str(level)]
    values = {row["element_id"]: row["values"]["1"] for row in data["parameters"]}
    elements = [hit["skill_ref"]["element_id"] for hit in bp["hits"]]
    assert Counter(e % 1000 for e in elements) == {32: 1, 40: 2, 14: 1, 23: 4, 42: 4, 21: 2, 24: 2, 41: 3}
    assert [hit["poise_mult"] for hit in bp["hits"]] == pytest.approx(
        [DRAGON_POISE[e % 1000] / 10000 for e in elements])
    assert [sum(values[e] for e in part) for part in (elements[:3], elements[3:14], elements[14:])] == totals
    caps = [round(float(v[:-1]) * 100) for v in data["display_multipliers"][2:5]]
    assert totals[0] < caps[0] and totals[1] < caps[1] and totals[2] == caps[2]
    assert totals[1] + values[500766023] > caps[1]
    assert (totals[1] + values[500766042] > caps[1]) == (level in (1, 3))
    team = party(500766, stage)
    cfg = config("[q w(8)]")
    result = simulate_rotation(team, cfg, registry)
    assert result.legality == preprocess_rotation(team, cfg, registry).legality
    assert [(w.round, w.original_step, w.code) for w in result.legality.warnings] == [
        (2, 1, "cooldown"), (2, 1, "energy"),
    ]
    events = [event for step in result.steps for event in step.parallel_events_settled if event.dmg]
    assert [event.t * 60 for event in events] == pytest.approx(DRAGON_FRAMES)
    assert sum(event.dmg for event in events) == result.summary.total_damage > 0
    assert not any(result.steps[-1].team_marks_after.values())


def test_dragon_has_no_breath_damage_before_landing_or_when_recast_fails(registry):
    team = party(500766)
    early = simulate_rotation(team, config("q w(1.4)"), registry)
    assert early.summary.total_damage == 0
    partial = simulate_rotation(team, config("q w(1.8)"), registry)
    assert len(partial.steps[-1].step_settlement.breakdown) == 3
    blocked = simulate_rotation(team, config("q q w(5.99)"), registry)
    assert [warning.code for warning in blocked.legality.warnings] == ["cooldown", "energy"]
    successful = simulate_rotation(team, config("q w(6)"), registry)
    assert blocked.summary == successful.summary
    assert blocked.steps[-1].step_settlement == successful.steps[-1].step_settlement
