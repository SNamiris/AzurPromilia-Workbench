"""Check single-target kibo hit schedules independently of replacement triggers."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation


def events(registry, pet, wait):
    team = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002}, "kibo": {"pet_id": pet}}]})
    config = RotationConfig(script=f"q w({wait})", kibo_auto_skill_mode="OFF", crit_mode="non_crit")
    result = simulate_rotation(team, config, registry)
    assert result.legality.warnings == []
    return [e for step in result.steps for e in step.parallel_events_settled if e.type.startswith("kibo_")]


@pytest.mark.parametrize("pet,launch,direct_count", [(500599, 17, 10), (500600, 23, 12), (500601, 28, 13)])
def test_claw_extra_strikes_only_on_direct_hits(registry, monkeypatch, pet, launch, direct_count):
    # Force the proc to make any accidental extra roll on a bleed tick observable.
    proc, = registry["kibos"]["intrinsic_skills"]["5101204"]["1"]["triggers"]
    monkeypatch.setitem(proc["condition"], "chance", 1.0)
    q = registry["actions"]["kibos"][str(pet)]["q"]
    direct = [h for h in q["hits"] if h["skill_ref"] and "dot" not in h["tags"]]
    ticks = [h for h in q["hits"] if "dot" in h["tags"]]
    assert len(direct) == direct_count
    assert all(h["element"] == Element.EARTH and h["poise_mult"] > 0 for h in direct)
    if pet != 500599:
        strike, = [h for h in direct if h["skill_ref"].get("element_id") == pet * 1000 + 1]
        assert strike["t"] == pytest.approx((71 if pet == 500600 else 93) / 60)
    assert [h["t"] for h in ticks] == pytest.approx([launch / 60 + i for i in range(1, 31)])
    assert all(h["launch_t"] == pytest.approx(launch / 60) and h["detached"] and h["element"] == 0
               and h["poise_mult"] == 0 for h in ticks)
    for level in registry["kibos"]["skills"][str(q["skill_id"])]["levels"].values():
        assert all(level["display_multipliers"][h["skill_ref"]["display_index"]] == "2%" and
                   h["skill_ref"]["share"] == 1 and not h["skill_ref"]["level_shares"] for h in ticks)
    impacts = events(registry, pet, 32)
    assert [e.t for e in impacts if e.type == "kibo_followup"] == pytest.approx([h["t"] for h in direct])
    assert [e.t for e in impacts if e.type == "kibo_hit" and e.dmg] == pytest.approx(
        sorted(h["t"] for h in direct + ticks))


def test_fog_burst_is_once_after_three_seconds_of_exposure(registry):
    q = registry["actions"]["kibos"]["500602"]["q"]
    mist = [h for h in q["hits"] if h["skill_ref"]["display_index"] == 0]
    burst, = [h for h in q["hits"] if h["skill_ref"]["display_index"] == 4]
    assert [h["t"] for h in mist] == pytest.approx([40 / 60 + 0.5 * i for i in range(11)])
    assert burst["t"] == pytest.approx(mist[0]["t"] + 3.01)
    # The burst has a 10 ms delay. The mist and poison ticks only occur on whole frames.
    def bursts(wait):
        return [e.t for e in events(registry, 500602, wait) if abs(e.t * 60 - round(e.t * 60)) > 0.01]

    assert bursts(3.66) == []
    assert bursts(3.67) == pytest.approx([burst["t"]])
    assert bursts(6) == pytest.approx([burst["t"]])


def test_fog_poison_settles_one_hit_per_second_using_current_element_layers(registry):
    bp = registry["actions"]["kibos"]["500602"]["q"]
    assert bp["periodic_damage"]["effect"] == "fog_poison"
    ticks = [h for h in bp["hits"] if "dot" in h["tags"]]
    assert [h["t"] for h in ticks] == pytest.approx([40 / 60 + i for i in range(1, 36)])
    assert [h["skill_ref"]["share"] for h in ticks] == [2, 4, 6, 8] + [9] * 31
    assert all(h["poise_mult"] == 0.2 for h in ticks)
    result = events(registry, 500602, 36)
    assert [e.t for e in result if e.type == "kibo_hit"] == pytest.approx([h["t"] for h in bp["hits"]])
