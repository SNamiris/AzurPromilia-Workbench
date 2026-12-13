"""Alternate species share only compatible actions. Empty slots stay empty."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import _Timeline
from ap_workbench.engine.stats.team import build_team


def party(pet):
    return TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002}, "kibo": {"pet_id": pet}}]})


def test_fallback_dispatch_and_reused_trajectories(registry):
    catalog = registry["actions"]
    fallback = catalog["kibo_fallbacks"]
    assert [k for k, row in fallback.items() if any(row.values())] == ["500062", "500538"]
    wolf, bird = fallback["500062"], fallback["500538"]
    assert [action["skill_id"] for action in wolf["small_skills"]] == [509001, 509002, 509004, 509007]
    assert [action["skill_id"] for action in bird["small_skills"]] == [505001, 505002]
    assert wolf["q"] is wolf["break_skill"] is None
    assert all("qs1" in h["tags"] for h in wolf["small_skills"][0]["hits"])
    assert all("qs2" in h["tags"] for h in catalog["kibos"]["500095"]["small_skills"][1]["hits"])
    assert bird["q"] == catalog["kibos"]["500024"]["q"]
    assert bird["break_skill"] == catalog["kibos"]["500024"]["break_skill"]
    result = simulate_rotation(party(500062), RotationConfig(script="q w(9)"), registry)
    assert [w.code for w in result.legality.warnings] == ["missing_skill_data"]
    events = [e for step in result.steps for e in step.parallel_events_settled]
    assert [e.action for e in events] == ["qs1"]*3 + ["qs2"] + ["qs1"]*3 + ["qs3"]


@pytest.mark.parametrize(("pet", "index", "frames", "poise"), [
    (500062, 0, [40]*3, 0.006), (500062, 1, [45], 0.035), (500062, 2, [40], 0.052),
    (500062, 3, [74+60*i for i in range(6)], 1.0),
    (500538, 0, [61]*3, 0.017), (500538, 1, [55, 64, 73, 82, 91, 99, 108, 117, 126], 0.015),
])
def test_fallback_individual_contacts_and_element_parameters(registry, pet, index, frames, poise):
    team = party(pet)
    config = RotationConfig(script="", kibo_auto_skill_mode="OFF", crit_mode="non_crit")
    t = _Timeline(team, config, registry, build_team(team, registry), damage=True)
    bp = t.actors[t.kibo].actions["small_skills"][index]
    assert all(h["poise_mult"] == poise for h in bp["hits"])
    t._cast_kibo(t.kibo, bp, f"qs{index+1}", "kibo_auto_hit")
    t.finish_damage()
    assert [e.t * 60 for e in t.parallel] == pytest.approx(frames)
    assert len(t.settlement.breakdown) == len(frames)
    assert t.total == sum(e.dmg for e in t.parallel) > 0
    sid = bp["skill_id"]
    for level, data in registry["kibos"]["skills"][str(sid)]["levels"].items():
        t.actors[t.kibo].skills[sid] = int(level)
        params = data["parameters"]
        expected = [params[0]["values"]["1"] / 10000] * len(frames)
        if sid == 509007:
            assert params[1]["element_id"] == 500900906
            assert bp["hits"][-1]["skill_ref"] is None
            expected[-1] = 0.35  # 50900906 has no matching skill-level row.
        actual = [t._skill_mult(t.kibo, h["skill_ref"]) if h["skill_ref"] else h["mult"] for h in bp["hits"]]
        assert actual == pytest.approx(expected)


def test_bird_defers_mark_and_combo_requires_window(registry):
    team = party(500538)
    config = RotationConfig(script="q w(0.54) w(0.03) w(1)", kibo_auto_skill_mode="OFF")
    r = simulate_rotation(team, config, registry)
    assert [s.team_marks_after["wood"] for s in r.steps] == [0, 0, 1, 1]
    assert [e.t*60 for e in r.steps[-1].parallel_events_settled] == pytest.approx([48,52,57])
    for ratio, expected in ((0.03,1), (0.2,0)):
        cfg = RotationConfig(script="e f w(3)", kibo_auto_skill_mode="OFF", enemy={"stage_poise_mult":ratio})
        trial = simulate_rotation(team, cfg, registry)
        assert sum(e.type=="kibo_combo_hit" for s in trial.steps for e in s.parallel_events_settled) == expected


def test_medical_package_stays_with_original_partner_after_swap(registry, monkeypatch):
    team = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 109002}, "kibo": {"pet_id": 500606}},
        {"hero": {"hero_id": 101010}, "kibo": {"pet_id": 500095}},
    ]})
    targets = []
    original = _Timeline._event

    def observe(t, event, ctx, **kwargs):
        if t.damage and event=="on_heal" and ctx.unit == (1, True):
            targets.append((t.t, t.slot, kwargs["target"]))
        return original(t, event, ctx, **kwargs)

    monkeypatch.setattr(_Timeline, "_event", observe)
    config = RotationConfig(script="q 2! w(6)", kibo_auto_skill_mode="OFF")
    simulate_rotation(team, config, registry)
    assert targets == [(i+0.733, 2, (1, False)) for i in range(5)]
