"""Check 500124/125's four wind pulses and the three shark redirects at their actual frames."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def party(pet, stage=0, *, duplicate=False):
    heroes = (101010, 102001) if duplicate else (101010,)
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero}, "kibo": {"pet_id": pet, "starsoul_stage": stage}} for hero in heroes
    ]})


def config(script, mode="timed"):
    return RotationConfig(script=script, timing_mode=mode, kibo_auto_skill_mode="OFF", crit_mode="non_crit",
                          enemy={"elements_override": [Element.ICE]})


@pytest.mark.parametrize("pet", [500124, 500125])
@pytest.mark.parametrize("stage,level", [(0, 1), (1, 2), (3, 3), (4, 4), (5, 5)])
def test_wind_field_uses_four_refreshes_and_level_specific_base_mastery(registry, pet, stage, level):
    team = party(pet, stage)
    static = build_team(team, registry)
    timeline = _Timeline(team, config("q"), registry, static, damage=True)
    values = registry["kibos"]["skills"][str(pet * 100 + 2)]["levels"][str(level)]["parameters"][0]["values"]
    per_stack = min(values["2"], values["8"] + values["1"] * static.slots[0].kibo.stage1.mastery / 10000) / 10000
    timeline._kibo_skill((1, True))
    assert not timeline.buffs
    for frame, expected in ((10, 1), (130, 2), (250, 3), (370, 3)):
        now = round(frame / 60, 9)
        timeline._advance(now, include_boundary=True)
        field, = [v for v in timeline.buffs.values() if v.spec.team_unique_key == f"wind_field_{pet}001"]
        assert field.stacks == expected
        assert field.spec.value == pytest.approx(per_stack)
        assert field.until == pytest.approx(now + 4)
    timeline._advance(10.16)
    assert timeline._named_buffs(f"wind_field_{pet}001", timeline.hero)
    timeline._advance(10.17)
    assert not timeline._named_buffs(f"wind_field_{pet}001", timeline.hero)
    assert not timeline.settlement.breakdown


@pytest.mark.parametrize("pet", [500124, 500125])
def test_wind_field_follows_team_and_does_not_duplicate_on_failed_cast(registry, pet):
    team = party(pet, duplicate=True)
    axis = config("q q 2! w(6.5) a1 w(4) a1")
    result = simulate_rotation(team, axis, registry)
    assert [(w.code, w.original_step) for w in result.legality.warnings] == [("cooldown", 2), ("energy", 2)]
    field = f"wind_field_{pet}001"
    effects = [buff for s in result.steps for buff in s.active_hero_state.triggered_buffs if buff.id == field]
    assert [b.op for b in effects] == ["APPLY", "STACK", "STACK", "REFRESH", "EXPIRE"]
    buffed, expired = result.steps[4], result.steps[6]
    assert buffed.step_settlement.step_total_dmg > expired.step_settlement.step_total_dmg
    stacked = simulate_rotation(team, config("q 2! q w(6.4) a1"), registry)
    layers = [b for b in stacked.steps[-1].active_hero_state.carried_buffs if b.id == field]
    assert [b.stacks for b in layers] == [3]
    frozen = simulate_rotation(team, config("q w(8) a1", "step"), registry)
    assert [b.stacks for b in frozen.steps[-1].active_hero_state.carried_buffs if b.id == field] == [1]


@pytest.mark.parametrize(("pet", "gate", "opening", "impacts"), [
    (500293, 80, [], [82]),
    (500294, 183, [131], [188]),
    (500295, 151, [110, 113.6], [157, 160, 163, 166, 169, 172]),
])
def test_heat_selected_at_redirect_including_exact_threshold_and_mid_strike(registry, pet, gate, opening, impacts):
    team = party(pet)
    def trial(seconds, hot):
        result = simulate_rotation(team, config(f"w({seconds:.9f}) q w(5)"), registry)
        assert not result.legality.warnings
        final = result.steps[-1]
        assert final.team_marks_after["water"] == sum(final.team_marks_after.values()) == 1
        rows = final.step_settlement.breakdown
        assert [row.tags[-1] for row in rows] == ["water"] * len(opening) + ["fire" if hot else "water"] * len(impacts)
        times = [e.t for e in final.parallel_events_settled if e.dmg]
        assert times == pytest.approx([seconds + frame / 60 for frame in opening + impacts])
        return rows

    threshold = round(40 - gate / 60, 9)
    # The cast starts before high heat in both cases. Even the first *cold* impact lands after 40s.
    cold = trial(threshold - 0.01, False)
    hot = trial(threshold, True)
    assert [row.damage for row in hot] == [row.damage for row in trial(41, True)]
    assert [row.base_damage for row in cold] == [row.base_damage for row in hot]
    for i, (before, after) in enumerate(zip(cold, hot, strict=True)):
        if i < len(opening):
            assert before.damage == after.damage
        else:
            assert before.restraint_mult == 1 and after.restraint_mult == pytest.approx(1.25)
            assert after.damage > before.damage
    crit = [s.kibo_state.stage3_live.cri for s in simulate_rotation(
        team, config("w(19) w(2) w(18) w(2)"), registry).steps]
    assert [v - crit[0] for v in crit] == pytest.approx([0, 0.05, 0.05, 0.1])


@pytest.mark.parametrize("pet", [500124, 500125, 500293, 500294, 500295])
def test_wind_and_heat_loop_resources_match_manual_repetition(registry, pet):
    team = party(pet)
    axis = "q w(1) a1 e r w(25)"
    cfg = config(f"w(37.5) [{axis}]")
    result = simulate_rotation(team, cfg, registry)
    manual = simulate_rotation(team, config(f"w(37.5) {axis} q"), registry)
    assert result.legality == preprocess_rotation(team, cfg, registry).legality
    assert result.legality.loop.status == "failed" and result.legality.loop.rounds_checked == 2
    warning = result.legality.warnings[0]
    assert (warning.code, warning.round, warning.original_step) == ("energy", 2, 2)
    assert warning.energy == manual.legality.warnings[0].energy
    assert result.summary.total_damage == manual.summary.total_damage > 0
    for a, b in zip(result.steps, manual.steps[:-1], strict=True):
        assert a.step_settlement == b.step_settlement
        assert a.team_marks_after == b.team_marks_after
