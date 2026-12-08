"""Client-backed regression checks for Xiaer's charged attacks."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation


def run_xiaer(registry, script, grade=0):
    team = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002, "grade": grade}}]})
    config = RotationConfig(script=script, crit_mode="non_crit", kibo_auto_skill_mode="OFF")
    return simulate_rotation(team, config, registry)


@pytest.mark.parametrize(("script", "action"), [
    ("z", "z"),
    ("e w(.1) z", "z2"),
    ("a6 w(.3) z", "z2"),
    ("r w(0) z", "z2"),
    ("e w(4.8) z", "z2"),
    ("e w(4.82) z", "z"),
    ("e w(4.82) z2", "z2"),
])
def test_auto_javelin_reads_bravery_at_charge_frame_89(registry, script, action):
    throw = run_xiaer(registry, script).steps[-1]
    assert throw.action == action
    heavy_hits = [hit for hit in throw.step_settlement.breakdown if hit.track == "normal" and "z" in hit.tags]
    assert len(heavy_hits) == (11 if action == "z2" else 6)


def test_auto_javelin_can_cancel_into_a5(registry):
    assert [step.action for step in run_xiaer(registry, "e w(.1) z a").steps][-2:] == ["z2", "a5"]


@pytest.mark.parametrize(("grade", "release_frames", "release_scale"), [
    (0, (96, 139, 144, 149, 154, 159), 1),
    (1, (96, 139, 144, 149, 154, 159, 184, 189, 194, 199, 204), 1),
    (2, (96, 139, 144, 149, 154, 159, 184, 189, 194, 199, 204), 1.15),
])
def test_javelin_constellation_release_frames_and_multipliers(registry, grade, release_frames, release_scale):
    # The explicit second-form command remains available for isolated skill estimates.
    throw, = run_xiaer(registry, "z2", grade).steps
    release_hits = [event for event in throw.parallel_events_settled if event.action == "z2"]
    assert [event.t for event in release_hits] == pytest.approx([frame / 60 for frame in release_frames])
    assert throw.time_range[1] == pytest.approx((238 if grade else 193) / 60)
    damage_hits = [hit for hit in throw.step_settlement.breakdown if hit.track == "normal"]
    attack = float(throw.active_hero_state.stage3_live.atk)
    release = [1.4, 0.4, 4.0, 0.4, 0.4, 0.4]
    if grade:
        release += [0.6, 1.6, 0.6, 0.6, 0.6]
    assert [float(hit.base_damage) / attack for hit in damage_hits] == pytest.approx(
        [0.2] * 5 + [value * release_scale for value in release],
    )
