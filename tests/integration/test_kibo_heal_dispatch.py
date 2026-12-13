"""Trace actual healing events, including multiple events hidden by buff refresh deduplication."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.actions import _commands
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def _healer_set():
    return {"pieces": [{"equip_id": i} for i in (1465911, 1466011, 1466111, 1466411)]}


def _run(registry, pet, script, *, healer=False, stage=0):
    slot = {"hero": {"hero_id": 107002 if healer else 109002}, "kibo": {"pet_id": pet, "starsoul_stage": stage}}
    if healer:
        slot["equips"] = _healer_set()
    team = TeamBuildConfig.model_validate({"slots": [slot]})
    config = RotationConfig(script=script, kibo_auto_skill_mode="OFF")
    return simulate_rotation(team, config, registry)


@pytest.fixture
def q_heals(monkeypatch):
    events = []
    original = _Timeline._event

    def trace(self, event, ctx, **kwargs):
        if self.damage and event == "on_heal" and ctx.action == "q":
            events.append((self.t, ctx.unit, kwargs.get("target")))
        return original(self, event, ctx, **kwargs)

    monkeypatch.setattr(_Timeline, "_event", trace)
    return events


@pytest.mark.parametrize(("pet", "count"), [
    (500002, 1), (500003, 1), (500004, 5),
    (500046, 5), (500047, 5), (500048, 5), (500093, 5),
    (500357, 1), (500358, 3), (500360, 1),
    (500365, 5), (500366, 5), (500367, 5),
    (500368, 2), (500369, 7), (500370, 6), (500371, 1), (500399, 5),
    (198003, 15), (500537, 15), (500574, 1), (500575, 2), (500605, 3), (500606, 5),
])
def test_one_event_per_healing_tick_and_none_for_rejected_recast(registry, q_heals, pet, count):
    result = _run(registry, pet, "q q w(11)")
    assert [(w.original_step, w.code) for w in result.legality.warnings] == [(2, "cooldown"), (2, "energy")]
    # Fireflies also cast the independent 5101403 heal at t=0.
    extra = int(pet in {500365, 500366, 500367})
    if extra:
        assert q_heals[0][0] == 0
        assert any("kibo_skill:5101403:" in b.id for b in result.steps[0].active_hero_state.triggered_buffs)
    assert len(q_heals) == count + extra
    assert len({t for t, _, _ in q_heals}) == count + extra
    target = (1, pet in {500360, 500574, 500575})
    assert all(source == (1, True) and recipient == target for _, source, recipient in q_heals)
    if pet == 500606:
        assert [t for t, _, _ in q_heals] == pytest.approx([0.733, 1.733, 2.733, 3.733, 4.733])


def test_water_ripple_fires_at_frame_27_once_and_does_not_activate_the_hero_healer_set(registry, q_heals):
    early = _run(registry, 500002, "q w(0.439)", healer=True)
    assert not q_heals and early.steps[-1].team_marks_after["water"] == 0
    result = _run(registry, 500002, "q q w(0.99) a3 e r w(2)", healer=True)
    assert q_heals == [(0.45, (1, True), (1, False))]
    assert result.steps[2].team_marks_after["water"] == 1
    assert result.steps[2].step_settlement.step_total_dmg == 0
    buffs = [(step.action, buff) for step in result.steps for buff in step.active_hero_state.triggered_buffs]
    ripple = [b for _, b in buffs if b.id == "kibo_skill_50000202_water_suffer_heal"]
    assert len(ripple) == 1 and ripple[0].value == pytest.approx(0.04)
    # Misha's own a3 heals after the Kibo. Only the wearer can activate this set.
    activations = [(action, b) for action, b in buffs if b.id == "set_15_heal_atk" and b.op == "APPLY"]
    assert len(activations) == 1 and activations[0][0] == "a3"
    assert activations[0][1].value == pytest.approx(0.15)
    reference = _run(registry, 500002, "q w(1) a3 e r w(2)", healer=True)
    assert result.summary == reference.summary
    assert [s.step_settlement for s in result.steps[3:]] == [s.step_settlement for s in reference.steps[2:]]
    assert result.steps[-1].team_marks_after == reference.steps[-1].team_marks_after


def test_healer_set_self_heal_stays_on_telala_after_swap(registry):
    team = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 108001}, "equips": _healer_set()},
        {"hero": {"hero_id": 109002}, "kibo": {"pet_id": 500002}},
    ]})
    config = RotationConfig(script="e z 2! a1", kibo_auto_skill_mode="OFF")
    clock = _Timeline(team, config, registry, build_team(team, registry), damage=True)
    _, steps, _ = clock.run(_commands(config, 2, None))
    assert steps[1].action == "z2"
    buff, = [b for b in clock.buffs.values() if b.spec.team_unique_key == "set_15_heal_atk"]
    assert buff.targets == ((1, False),)
    assert not any(b.id == "set_15_heal_atk" for b in steps[-1].active_hero_state.carried_buffs)


def test_healer_set_group_heal_is_one_event_and_self_heal_refreshes_only_one_hero(registry, monkeypatch):
    team = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 112002}, "equips": _healer_set()},
        {"hero": {"hero_id": 108001}, "equips": _healer_set()},
        {"hero": {"hero_id": 109002}, "kibo": {"pet_id": 500002}},
    ]})
    config = RotationConfig(script="e 2! e z 3! a1", kibo_auto_skill_mode="OFF")
    clock = _Timeline(team, config, registry, build_team(team, registry), damage=True)
    heals = []
    emit = clock._event

    def trace(event, ctx, **kwargs):
        if event == "on_heal":
            heals.append((ctx.unit, kwargs["healed"]))
        return emit(event, ctx, **kwargs)

    monkeypatch.setattr(clock, "_event", trace)
    clock.run(_commands(config, 3, None))
    assert heals == [((1, False), ((1, False), (2, False), (3, False)))] + [((2, False), ((2, False),))] * 16
    active = [b for b in clock.buffs.values() if b.spec.team_unique_key == "set_15_heal_atk"]
    assert len(active) == 3 and all(b.stacks == 1 for b in active)
    expires = {b.targets: b.until for b in active}
    assert expires[((1, False),)] == expires[((3, False),)] == 30
    assert expires[((2, False),)] == pytest.approx(35.033333333)


@pytest.mark.parametrize(("pet", "stage", "energy"), [
    (500368, 0, 1.2), (500369, 0, 4.2),
    (500370, 0, 4.0), (500370, 2, 5.0), (500370, 3, 6.0), (500370, 4, 7.0), (500370, 5, 8.0),
])
def test_wind_recitals_refill_only_on_the_client_energy_ticks(registry, pet, stage, energy):
    result = _run(registry, pet, "q w(5.4) q w(20) q", stage=stage)
    readings = {w.original_step: w.energy for w in result.legality.warnings if w.code == "energy"}
    # The finale of 500370 heals at 5.6 s without the SP element used on the first five beats.
    assert readings[5] == pytest.approx(energy)
    if pet == 500370:
        assert readings[3] == pytest.approx(energy)


@pytest.mark.parametrize("pet", [500002, 500360, 500370, 500574, 500575, 500606])
def test_healing_loop_matches_manual_recast_damage_marks_and_energy(registry, pet):
    axis = "q w(1) a3 e r w(25)"
    loop = _run(registry, pet, f"[{axis}]", healer=True)
    manual = _run(registry, pet, f"{axis} q", healer=True)
    assert loop.legality.loop.status == "failed" and loop.legality.loop.rounds_checked == 2
    assert loop.summary.segment_dps.loop is None
    warning = loop.legality.warnings[0]
    assert (warning.action, warning.round, warning.original_step, warning.code) == ("q", 2, 1, "energy")
    recast, = manual.legality.warnings
    assert (recast.action, recast.original_step, recast.code) == ("q", 7, "energy")
    assert warning.energy == pytest.approx(recast.energy)
    assert loop.summary.total_damage == manual.summary.total_damage > 0
    for single, explicit in zip(loop.steps, manual.steps[:-1], strict=True):
        assert single.step_settlement == explicit.step_settlement
        assert single.team_marks_after == explicit.team_marks_after
