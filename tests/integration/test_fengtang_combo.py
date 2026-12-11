"""Fengtang's attack follow-ups survive handoff at the supported grade."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation


def simulate_combo(registry, grade, script, **settings):
    team = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 199008, "grade": grade}},
        {"hero": {"hero_id": 101010}},
    ]})
    config = RotationConfig(script=script, kibo_auto_skill_mode="OFF", **settings)
    return simulate_rotation(team, config, registry)


def combo_hits(step, tag="miaomiao_combo"):
    return [hit for hit in step.step_settlement.breakdown if tag in hit.tags]


def test_first_grade_combo_transfers_with_original_expiration(registry):
    script = "z 2! a1 w(10) a1 1! a1 w(12) a1"
    base = simulate_combo(registry, 0, script)
    upgraded = simulate_combo(registry, 1, script)

    original = combo_hits(base.steps[0])
    improved = combo_hits(upgraded.steps[0])
    assert original
    assert [hit.base_damage for hit in improved] == pytest.approx([hit.base_damage * 1.5 for hit in original])
    assert "miaomiao_combo" not in base.steps[1].active_hero_state.states
    assert not combo_hits(base.steps[4])
    assert combo_hits(upgraded.steps[2]) and combo_hits(upgraded.steps[4]) and combo_hits(upgraded.steps[6])
    assert "miaomiao_combo" not in upgraded.steps[-1].active_hero_state.states
    assert not combo_hits(upgraded.steps[-1])


def test_second_grade_uses_source_attack_and_cooldown_after_handoff(registry):
    script = "z w(.62) 2! a1 a1 w(10) a1 1! a1"
    first = simulate_combo(registry, 1, script)
    second = simulate_combo(registry, 2, script)
    source = second.steps[0].active_hero_state
    recipient = second.steps[3].active_hero_state
    assert recipient.stage3_live.atk - first.steps[3].active_hero_state.stage3_live.atk == pytest.approx(
        source.stage2_panel.atk * 0.08, rel=1e-5,
    )
    hits = combo_hits(second.steps[3])
    assert hits and all(hit.track == "true" for hit in hits)
    assert [hit.base_damage for hit in hits] == pytest.approx([recipient.stage3_live.atk * 0.03] * len(hits))

    extra_tag = "miaomiao_combo_grade_2"
    extra_hits = [hit for step in second.steps for hit in combo_hits(step, extra_tag)]
    assert [hit.base_damage for hit in extra_hits[:4]] == pytest.approx([
        source.stage3_live.atk * 0.625, source.stage3_live.atk * 0.625,
        source.stage2_panel.atk * 0.625, source.stage2_panel.atk * 0.625,
    ])
    extra_events = [event for step in second.steps for event in step.parallel_events_settled if event.action == extra_tag]
    assert len(extra_events) == len(extra_hits) == 8
    assert [event.t for event in extra_events[:4]] == pytest.approx([0.701 + frame / 60 for frame in (55, 58, 61, 64)])
    assert extra_events[4].t - extra_events[0].t >= 10
    assert all(event.slot == 1 and event.source == "枫糖" for event in extra_events)
    recipient_events = [event for event in second.steps[3].parallel_events_settled if event.action == "miaomiao_combo"]
    assert len(recipient_events) == len(hits) == sum(
        row.track == "normal" and {"a", "wind"}.issubset(row.tags)
        for row in second.steps[3].step_settlement.breakdown
    )
    assert all(event.slot == 1 and event.source == "枫糖" for event in recipient_events)


def test_fengtang_r_and_both_e_casts_stack_spirit(registry):
    result = simulate_combo(registry, 1, "r e e e 2! r e")
    stacks = [[buff.stacks for buff in step.active_hero_state.triggered_buffs if buff.name == "喵呜斗志"]
              for step in result.steps]
    assert stacks == [[1, 1], [2, 2], [3, 3], [], [], [], []]
    assert [(warning.original_step, warning.action, warning.code) for warning in result.legality.warnings] == [
        (4, "e", "cooldown"),
    ]
