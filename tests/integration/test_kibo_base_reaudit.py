"""Check the client track, per-level element and single-target limits of the re-audited base actions."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def team(pet):
    return TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002}, "kibo": {"pet_id": pet}}]})


def auto_hits(registry, pet, slot, end=8):
    result = simulate_rotation(team(pet), RotationConfig(script=f"w({end})", crit_mode="non_crit"), registry)
    assert not result.legality.warnings
    return [e for e in result.steps[0].parallel_events_settled if e.action == f"qs{slot}" and e.type == "kibo_auto_hit"]


@pytest.mark.parametrize(("pet", "level", "first_contact"), [(500574, 2, 3.25), (500815, 1, 3.816666667)])
def test_shadow_slash_uses_actual_skill_level_and_45f_window(registry, pet, level, first_contact):
    build = team(pet)
    clock = _Timeline(build, RotationConfig(script=""), registry, build_team(build, registry), damage=True)
    actor = clock.actors[clock.kibo]
    action = actor.actions["small_skills"][1]
    hit, = action["hits"]
    assert action["skill_id"] == 509003 and actor.skills[509003] == level
    assert action["full_duration"] == pytest.approx(70 / 60)
    assert hit["t"] == 45 / 60 and hit["poise_mult"] == 0.052
    assert hit["element"] == Element.DARK and not hit["detached"]
    assert hit["mult"] is None and hit["skill_ref"]["element_id"] == 50701355
    assert clock._skill_mult(clock.kibo, hit["skill_ref"]) == pytest.approx(0.472 if level == 2 else 0.393)
    # Lv3's displayed multiplier was exported as a date. The skill-scoped element is intact.
    for i, ratio in enumerate((0.393, 0.472, 0.59, 0.708, 0.787), 1):
        actor.skills[509003] = i
        assert clock._skill_mult(clock.kibo, hit["skill_ref"]) == pytest.approx(ratio)
    assert not auto_hits(registry, pet, 2, first_contact - 0.001)
    assert [e.t for e in auto_hits(registry, pet, 2)] == pytest.approx([first_contact, first_contact + 3])


@pytest.mark.parametrize(("pet", "slot", "skill", "count"), [
    (500022, 2, 503093, 8), (500118, 1, 508053, 18), (500367, 2, 508053, 18),
])
def test_single_target_rain_never_exceeds_panel_cap(registry, pet, slot, skill, count):
    build = team(pet)
    clock = _Timeline(build, RotationConfig(script=""), registry, build_team(build, registry), damage=True)
    actor = clock.actors[clock.kibo]
    action = actor.actions["small_skills"][slot - 1]
    assert action["skill_id"] == skill and len(action["hits"]) == count
    assert len(auto_hits(registry, pet, slot)) == count
    assert all(hit["detached"] for hit in action["hits"])
    if skill == 503093:
        assert [h["skill_ref"]["element_id"] for h in action["hits"]] == [50309301, 50309302] * 4
        frames = [59 + 6 * i + offset for i in range(4) for offset in (0, 1.92)]
    else:
        frames = [103 + 15 * i for i, n in enumerate((3, 2, 3, 2, 3, 2, 2, 1)) for _ in range(n)]
    assert [h["t"] * 60 for h in action["hits"]] == pytest.approx(frames)
    for level, row in registry["kibos"]["skills"][str(skill)]["levels"].items():
        actor.skills[skill] = int(level)
        actual = sum(clock._skill_mult(clock.kibo, h["skill_ref"]) for h in action["hits"])
        assert actual == pytest.approx(float(row["display_multipliers"][0][:-1]) / 100)


@pytest.mark.parametrize("pet", [500713, 500714, 500715])
def test_three_floating_spikes_use_only_ring_launcher(registry, pet):
    times = [e.t for e in auto_hits(registry, pet, 1)]
    assert times == pytest.approx([0.5 + 64 / 60] * 3)


def test_unbound_wood_templates_are_not_extra_damage_or_instant_healing(registry):
    assert [e.t for e in auto_hits(registry, 500259, 1)] == pytest.approx([0.5 + 55 / 60])
    action = registry["actions"]["kibos"]["500035"]["break_skill"]
    hit, = action["hits"]
    assert hit["t"] == 39 / 60 and hit["poise_mult"] == 0.1
    assert hit["skill_ref"]["skill_id"] == 50003501
    result = simulate_rotation(team(500035), RotationConfig(script="q w(12)", kibo_auto_skill_mode="OFF"), registry)
    assert not result.legality.warnings and result.summary.total_damage == 0
    assert not any(step.parallel_events_settled for step in result.steps)
