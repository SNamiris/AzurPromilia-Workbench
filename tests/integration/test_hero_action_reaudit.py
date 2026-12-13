"""Regression for frame, element and energy checks from the second action review."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def party(hero, grade=0):
    return TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": hero, "grade": grade}}]})


def config(script):
    return RotationConfig(script=script, kibo_auto_skill_mode="OFF")


def clock(registry, hero):
    team = party(hero)
    return _Timeline(team, config(""), registry, build_team(team, registry), damage=True, check_legality=True)


@pytest.mark.parametrize(("hero", "eid"), [(199001, 199001075), (199002, 199002006)])
def test_traveler_thrust_uses_element_for_all_levels_including_half_percent_values(registry, hero, eid):
    battle = clock(registry, hero)
    hits = battle.actors[1, False].actions["actions"]["z2"]["hits"]
    assert [i for i, h in enumerate(hits) if "resonance_recovery" in h["tags"]] == [*range(8), 9]
    thrust = hits[8]
    assert thrust["t"] == 69/60 and thrust["skill_ref"]["element_id"] == eid
    assert (thrust["energy"]["hero_bp"], thrust["energy"]["kibo_bp"]) == (7300, 28599)
    for level in range(1, 13):
        battle.actors[1, False].skills[hero * 100 + 1] = level
        assert battle._skill_mult((1, False), thrust["skill_ref"]) == pytest.approx((1500+150*(level-1))/10000)


@pytest.mark.parametrize("hero", [199001, 199002])
@pytest.mark.parametrize("action", ["z2", "e"])
def test_traveler_first_grade_restores_nine_points_not_ten(registry, hero, action):
    cfg = config(f"r {action} w(2) r")

    def energy(grade):
        team = party(hero, grade)
        result = simulate_rotation(team, cfg, registry)
        assert result.legality == preprocess_rotation(team, cfg, registry).legality
        warning, = result.legality.warnings
        assert (warning.code, warning.action, warning.original_step) == ("energy", "r", 4)
        return warning.energy

    assert energy(1) - energy(0) == pytest.approx(9, abs=2e-5)


def test_misha_seed_cannot_heal_before_spawn_and_first_pickup_check(registry):
    battle = clock(registry, 107002)
    bp = battle.actors[1, False].actions["actions"]["a3"]
    heal, = [h for h in bp["hits"] if h["heal"]]
    assert (heal["launch_t"], heal["t"]) == pytest.approx((40/60, 46/60))
    assert heal["heal_target"] == "team_heroes"
    assert [h["t"] for h in bp["hits"] if h.get("energy")] == pytest.approx([i/60 for i in range(40, 101, 6)])
    battle._cast("a3", (1, False), bp, bp["full_duration"])
    battle._advance(45/60, include_boundary=True)
    assert len(battle.settlement.breakdown) == 1
    assert not battle._named_buffs("misha-seed-wind", battle.hero)
    battle._advance(0.767, include_boundary=True)
    (_, effect), = battle._named_buffs("misha-seed-wind", battle.hero)
    assert effect.stacks == 1
    battle._advance(1.8, include_boundary=True)
    assert len(battle.settlement.breakdown) == 11


def test_misha_cast_heals_do_not_count_as_collecting_scattered_seeds(registry):
    battle = clock(registry, 107002)
    bp = battle.actors[1, False].actions["actions"]["r"]
    assert [hit["t"] for hit in bp["hits"] if hit["heal"]] == pytest.approx(
        [frame / 60 for frame in (42, 54, 66, 80, 92)])
    battle._cast("r", battle.hero, bp, bp["full_duration"])
    battle._advance(4, include_boundary=True)
    assert not battle._named_buffs("misha-seed-wind", battle.hero)
    assert not battle._named_buffs("misha-seed-wood", battle.hero)


def test_field_refresh_is_independent_of_damage_and_persists_for_previous_recipient(registry):
    team = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": i}} for i in (199008, 101010)]})
    battle = _Timeline(team, config(""), registry, build_team(team, registry), damage=True)
    bp = battle.actors[battle.hero].actions["actions"]["r"]
    battle._cast("r", battle.hero, bp, bp["full_duration"])

    def targets_at(t):
        battle._advance(t, include_boundary=True)
        return {v.spec.slot_index: v.until for v in battle.buffs.values()
                if v.spec.id == "fengtang-field-mastery" and battle._alive(v.until)}

    assert targets_at(0.29) == {}
    assert targets_at(0.30) == {1: 10.3}
    assert targets_at(1.05) == {1: 10.8}
    battle.slot = 2
    assert targets_at(1.29) == {1: 10.8}
    assert targets_at(1.30) == {1: 10.8, 2: 11.3}
    assert targets_at(10.4) == {1: 10.8, 2: 19.8}
    assert targets_at(10.81) == {2: 19.8}
    assert targets_at(19.81) == {}
    assert sum(hit.track == "normal" and "r" in hit.tags for hit in battle.settlement.breakdown) == 17


def test_lili_parry_contact_is_not_an_extra_ordinary_hit(registry):
    empty = simulate_rotation(party(102001), config("a*"), registry).steps[0].step_settlement
    assert empty.poise_damage == empty.step_total_dmg == 0
    ready = simulate_rotation(party(102001), config("e a*"), registry).steps[-1].step_settlement
    assert len(ready.breakdown) == 5
    hits = registry["actions"]["heroes"]["102001"]["actions"]["a*"]["hits"]
    assert [h["t"] for h in hits] == pytest.approx([f/60 for f in (32, 51, 55, 59, 63)])
    assert all(h["poise_mult"] == pytest.approx(0.0716) for h in hits)


@pytest.mark.parametrize(("action", "frames"), [
    ("z3", [26, 37, 48, 59, 69, 80, 91, 102, 112, 123, 128, 142, 155, 168, 182, 195, 207, 209, 211, 213]),
    ("z_fast", [26, 40, 53, 66, 80, 93, 105, 107, 109, 111]),
])
def test_abi_continuous_charge_uses_per_target_clock_and_each_contact_restores_energy(registry, action, frames):
    battle = clock(registry, 107003)
    bp = battle.actors[1, False].actions["actions"][action]
    expected = [frame/60 for frame in frames]
    first = 10 if action == "z3" else 0
    assert [h["t"] for h in bp["hits"]] == pytest.approx(expected)
    assert all(h["energy"]["hero_bp"] == 4300 and h["energy"]["kibo_bp"] == 16599 for h in bp["hits"])
    battle.actors[1, False].skills[10700301] = 1
    assert [battle._skill_mult((1, False), h["skill_ref"]) for h in bp["hits"]] == pytest.approx(
        [0.12] * first + [0.30] * 6 + [0.80] * 4)
    battle.legality.energy[1, False] = 0
    battle._cast(action, (1, False), bp, bp["full_duration"])
    battle._advance(4, include_boundary=True)
    assert len(battle.settlement.breakdown) == len(expected)
    assert battle.legality.energy[1, False] == pytest.approx(40*0.0417 + len(expected)*0.43, abs=2e-5)
