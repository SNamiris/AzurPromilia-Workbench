"""Star volleys replace the entire cast. Recharge restarts on the client's reset frame."""

from collections import Counter

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


PETS = (500117, 500118, 500753)


def party(*pets):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero}, "kibo": {"pet_id": pet}} for hero, pet in zip((109002, 101010), pets)
    ]})


def config(script, mode="timed"):
    return RotationConfig(script=script, timing_mode=mode, kibo_auto_skill_mode="OFF", crit_mode="non_crit")


def impacts(result):
    return [e for step in result.steps for e in step.parallel_events_settled if e.type == "kibo_hit"]


@pytest.mark.parametrize("pet", PETS)
@pytest.mark.parametrize(("wait", "tier"), [(19.99, 0), (20, 1), (39.99, 1), (40, 2), (85, 2)])
def test_charge_boundaries_and_single_finisher(registry, pet, wait, tier):
    result = simulate_rotation(party(pet), config(f"w({wait}) q w(5)"), registry)
    assert not result.legality.warnings
    volley = 3 if pet == 500117 else 6
    times = [(87 + i * 55) / 60 for i in range(tier + 1) for _ in range(volley)]
    final = ((142.2 if pet == 500117 else 127.2) + 55 * tier) / 60
    assert [event.t - wait for event in impacts(result)] == pytest.approx([*times, final])
    assert "星光" not in result.steps[-1].kibo_state.passive_stacks
    if pet == 500753:
        debuff, = result.steps[-1].enemy_state.active_debuffs
        assert debuff.stacks == min(len(times), 10)
        assert debuff.remaining_sec == pytest.approx(16 + times[-1] - 5.01)  # Finisher never refreshes it.


@pytest.mark.parametrize(("pet", "frames", "elements"), [
    (500117, [291, 332, 388], [500117006, 500117005]),
    (500118, [315, 370, 425], [500118002, 500118003]),
    (500753, [315, 370, 425], [500753020, 500753018]),
])
def test_star_tracks_preserve_skill_values_launch_and_poise(registry, pet, frames, elements):
    actor = registry["actions"]["kibos"][str(pet)]
    skill = str(actor["q"]["skill_id"])
    variants = actor["branches"][skill]["variants"]
    assert [v["buff_stacks"]["starlight"] for v in variants] == [1, 2]
    for tier, bp in enumerate([actor["q"], *(v["action"] for v in variants)]):
        assert bp["full_duration"] == pytest.approx(frames[tier] / 60)
        count = 3 if pet == 500117 else 6
        for i, h in enumerate(bp["hits"]):
            last = i == len(bp["hits"]) - 1
            assert h["detached"] and h["launch_t"] == pytest.approx((42 + 55 * min(i // count, tier)) / 60)
            poise = {500117: (0.081, 0.485), 500118: (0.04, 0.485), 500753: (0.057, 0.182)}
            assert h["poise_mult"] == pytest.approx(poise[pet][last])
            ref = h["skill_ref"]
            for lv, data in registry["kibos"]["skills"][skill]["levels"].items():
                params = {p["element_id"]: p["values"]["1"] for p in data["parameters"]}
                if "element_id" in ref:
                    assert ref["element_id"] == elements[last]
                else:
                    shown = float(data["display_multipliers"][ref["display_index"]][:-1])
                    assert shown * 100 * ref["level_shares"].get(lv, ref["share"]) == pytest.approx(params[elements[last]])


@pytest.mark.parametrize("pet", PETS)
@pytest.mark.parametrize("tier", [0, 1, 2])
def test_controller_reset_rearms_own_timer_and_spends_light_mark_once(registry, pet, tier):
    team = party(pet)
    clock = _Timeline(team, config(""), registry, build_team(team, registry), damage=True)
    start = 20 * tier
    clock._advance(start, include_boundary=True)
    clock.marks[Element.LIGHT] = 2
    clock._kibo_skill(clock.kibo)
    reset = ([153, 194, 250] if pet == 500117 else [139, 194, 249])[tier]
    at = round(start + reset / 60, 9)
    clock._advance(at - 0.001)
    assert sum(b.stacks for _, b in clock._named_buffs("starlight", clock.kibo)) == tier
    clock._advance(at, include_boundary=True)
    assert not clock._named_buffs("starlight", clock.kibo)
    clock._advance(at + 20 - 0.001)
    assert not clock._named_buffs("starlight", clock.kibo)
    clock._advance(round(at + 20, 9), include_boundary=True)
    assert sum(b.stacks for _, b in clock._named_buffs("starlight", clock.kibo)) == 1
    assert clock.marks[Element.LIGHT] == (2 if pet == 500753 else 1)
    assert clock.log.count("light超限") == (0 if pet == 500753 else 1)


def test_star_tracks_are_per_owner_and_failed_q_cannot_consume_them(registry):
    result = simulate_rotation(party(500117, 500117), config("w(20) q 2! w(20) q 1! w(5) q w(6)"), registry)
    assert Counter(e.slot for e in impacts(result)) == {1: 7, 2: 10}
    warning, = result.legality.warnings
    assert (warning.original_step, warning.code) == (8, "energy")
    assert result.steps[-1].kibo_state.passive_stacks["星光"] == 1


def test_star_uses_chosen_cast_track_when_charge_arrives_during_flight(registry, monkeypatch):
    monkeypatch.setitem(registry["kibos"]["skills"]["50011701"], "sp_cost", 0)
    # The tick at 20s must neither change the in-flight shot nor leak into the recast at 40s.
    result = simulate_rotation(party(500117), config("w(19.99) q w(20) q w(6)"), registry)
    assert not result.legality.warnings and len(impacts(result)) == 4 + 4
    recharged = simulate_rotation(party(500117), config("w(19.99) q w(23) q w(6)"), registry)
    assert not recharged.legality.warnings and len(impacts(recharged)) == 4 + 7


@pytest.mark.parametrize("pet", PETS)
def test_star_loop_replays_timed_charges_without_advancing_step_clock(registry, pet):
    team, axis = party(pet), "[w(20) q w(6)]"
    timed = simulate_rotation(team, config(axis), registry)
    step = simulate_rotation(team, config(axis, "step"), registry)
    assert timed.legality == step.legality == preprocess_rotation(team, config(axis), registry).legality
    assert timed.legality.loop.status == "failed"
    warning, = timed.legality.warnings
    assert (warning.round, warning.original_step, warning.code) == (2, 2, "energy")
    assert len(impacts(timed)) == (7 if pet == 500117 else 13)
    assert len(impacts(step)) == (4 if pet == 500117 else 7)
    assert timed.summary.segment_dps.single_loop.damage == timed.summary.total_damage
