"""Regression checks for Jisebeilu's client-derived rotation rules."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.team import build_team


def _party(grade=0, ultimate_level=11):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 112001, "grade": grade, "skill_levels": {11200101: 11, 11200113: ultimate_level}},
         "kibo": {"pet_id": 500364}},
        {"hero": {"hero_id": 109002}},
    ]})


def _run(registry, script, grade=0):
    config = RotationConfig(script=script, crit_mode="non_crit", kibo_auto_skill_mode="OFF")
    return simulate_rotation(_party(grade), config, registry)


@pytest.mark.parametrize(("grade", "action", "duration", "rates"), [
    (0, "z2", 136 / 60, [0.6, 0.6, 1.5, 0.6, 0.6]),
    (1, "z3", 167 / 60, [0.2] * 9 + [0.8, 1.6, 0.8, 0.8]),
])
def test_e_derives_the_correct_full_charge(registry, grade, action, duration, rates):
    result = _run(registry, "e z", grade)
    starlink, heavy = result.steps
    assert starlink.time_range[1] == pytest.approx(67 / 60)
    assert heavy.action == action
    assert heavy.time_range[1] - heavy.time_range[0] == pytest.approx(duration)
    damage = [hit for hit in heavy.step_settlement.breakdown if hit.track == "normal" and "z" in hit.tags]
    attack = float(heavy.active_hero_state.stage3_live.atk)
    assert [float(hit.base_damage) / attack for hit in damage] == pytest.approx(rates)


def test_ultimate_has_two_independent_mark_packets(registry):
    unmarked, = _run(registry, "r").steps
    marked = _run(registry, "e r").steps[-1]
    rates = [2.0, 2.0, 2.0, 4.9, 4.9, 1.8, 1.8, 1.8]
    for step in (unmarked, marked):
        damage = [hit for hit in step.step_settlement.breakdown if hit.track == "normal" and "r" in hit.tags]
        attack = float(step.active_hero_state.stage3_live.atk)
        assert [float(hit.base_damage) / attack for hit in damage] == pytest.approx(rates)
    assert unmarked.enemy_state.pursuit_stacks == 0
    assert marked.enemy_state.pursuit_stacks == 2
    assert marked.step_settlement.poise_damage > unmarked.step_settlement.poise_damage


def test_grade_two_e_and_heavy_trigger_once_and_respect_the_drag_marker(registry):
    def stacks(result):
        return [[effect.stacks for effect in step.active_hero_state.triggered_buffs if effect.id == "jisebeilu-c2-thunder"]
                for step in result.steps]

    result = _run(registry, "e z w(3) z2", grade=2)
    assert stacks(result) == [[1], [2], [], [3]]
    first, second, *_ = result.steps[0].step_settlement.breakdown
    assert second.elem_mult - first.elem_mult == pytest.approx(0.09, abs=1e-6)
    assert stacks(_run(registry, "z2 z2 w(3) z2", grade=2)) == [[1], [], [], [2]]


@pytest.mark.parametrize(("delay", "eligible"), [(11.99, True), (12.01, False)])
def test_eviction_requires_a_break_inside_the_one_shot_window(registry, delay, eligible):
    party = _party(ultimate_level=12)
    config = RotationConfig(script="", kibo_auto_skill_mode="OFF")
    timeline = _Timeline(party, config, registry, build_team(party, registry), damage=False)
    caster, ally, kibo = (1, False), (2, False), (1, True)
    first_hit = registry["actions"]["heroes"]["112001"]["actions"]["r"]["hits"][0]
    timeline._advance(first_hit["t"])
    timeline._action_ops(first_hit["buff_ops"], "hit_last", _Context(caster, "r"))
    assert not timeline.buffs
    timeline._advance(first_hit["t"] + delay)
    timeline._break(_Context(ally, "e"))
    buffs = [buff for buff in timeline.buffs.values() if buff.spec.id == "jisebeilu-eviction"]
    if not eligible:
        assert not buffs
        return
    eviction, = buffs
    assert set(eviction.targets) == {caster, ally}
    assert kibo not in eviction.targets
    assert eviction.spec.value == pytest.approx(0.315)
    assert eviction.until == pytest.approx(timeline.t + 15)
    timeline._advance(eviction.until + 1)
    timeline._break(_Context(ally, "e"))
    assert all(buff.spec.id != "jisebeilu-eviction" for buff in timeline.buffs.values())
