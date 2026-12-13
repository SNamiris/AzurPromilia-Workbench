"""Rotation regression tests for the candy bird's replacement signature skill."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def _run(registry, script, *, with_second_kibo=False):
    slots = [{"hero": {"hero_id": 109002}, "kibo": {"pet_id": 500748}}]
    if with_second_kibo:
        slots.append({"hero": {"hero_id": 112001}, "kibo": {"pet_id": 500045}})
    team = TeamBuildConfig.model_validate({"slots": slots})
    config = RotationConfig(script=script, kibo_auto_skill_mode="OFF", crit_mode="non_crit")
    return simulate_rotation(team, config, registry)


def _hits(result, slot=1):
    return [event for step in result.steps for event in step.parallel_events_settled
            if event.type == "kibo_hit" and event.slot == slot and event.dmg > 0]


def test_candied_haws_begin_after_the_timed_trigger(registry):
    team = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002}, "kibo": {"pet_id": 500748}}]})
    config = RotationConfig(script="w(0)", kibo_auto_skill_mode="OFF")
    timeline = _Timeline(team, config, registry, build_team(team, registry), damage=True)
    unit = (1, True)
    state = "kibo_50074801_candied_haws"
    timeline._kibo_skill(unit)
    timeline._advance(238 / 60, include_boundary=True)
    assert not timeline._state(unit, state)
    timeline._advance(3.996666667, include_boundary=True)
    assert timeline._state(unit, state) == 4


def test_signature_replacement_consumes_one_volley_and_rejects_extra_casts(registry):
    result = _run(registry, "q w(3.99) q q w(.98) q w(.99) q w(.99) q q w(.98) q w(1.4)")
    base = [frame / 60 for frame in (15, 18, 60, 65, 68)]
    assert [event.t for event in _hits(result)] == pytest.approx([*base, 4 + 1 / 60, 5.5, 7, 8.5])
    warnings = result.legality.warnings
    cooldowns = [warning for warning in warnings if warning.code == "cooldown"]
    assert [warning.original_step for warning in cooldowns] == [4, 6, 8, 10, 11, 13]
    assert [warning.remaining_cd_sec for warning in cooldowns] == pytest.approx([19.99, 19, 18, 17, 16.99, 16])
    assert [warning.original_step for warning in warnings if warning.code == "energy"] == [4, 6, 8, 10, 11, 13]


def test_other_kibo_does_not_consume_the_holders_replacement(registry):
    result = _run(registry, "q w(3.99) 2! q w(1.5) 1! q w(.5)", with_second_kibo=True)
    assert len(_hits(result, slot=2)) == 1
    assert len(_hits(result)) == 6
    assert _hits(result)[-1].t == pytest.approx(6.01 + 1 / 60)


def test_replacement_projectile_does_not_refresh_fire_vulnerability(registry):
    result = _run(registry, "q w(14.99) q w(2.2)")
    buff_id = "kibo_skill_50074801_elem_dmg_down_1"
    assert any(buff.id == buff_id for buff in result.steps[1].enemy_state.active_debuffs)
    assert all(buff.id != buff_id for buff in result.steps[-1].enemy_state.active_debuffs)
    assert [e.t for e in _hits(result) if e.t >= 15] == pytest.approx([15 + 1 / 60, 16.5])
