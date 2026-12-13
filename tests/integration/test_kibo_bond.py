"""Shared fox stacks use the grantor's base mastery and are read before Q adds three stacks."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.replay import _cycle_state
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.team import build_team

YUAN = "kibo_skill_520174_yuan"
FULL = "kibo_skill_520174_full"


def party(*pets):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero}, "kibo": {"pet_id": pet}}
        for hero, pet in zip((103002, 109002, 108001), pets)
    ]})


def config(script):
    return RotationConfig(script=script, kibo_auto_skill_mode="OFF")


def clock(registry, *masteries):
    team = party(*(500609, 500610, 500611)[:len(masteries)])
    static = build_team(team, registry)
    for slot, mastery in zip(static.slots, masteries, strict=True):
        slot.kibo.stage1.mastery = mastery
        slot.kibo_panel.live.mastery = 9999
    return _Timeline(team, config(""), registry, static, damage=True, check_legality=True)


def grant(battle, index, action="qs1"):
    battle._event("on_cast", _Context((index, True), action, Element.FIRE))


def fire_bonus(battle, target):
    effects = [buff for buff in battle._buffs_for(target, _Context(target, "a1"))
               if buff.team_unique_key in (YUAN, FULL)]
    return sum(float(b.value) for b in effects)


@pytest.mark.parametrize(("pet", "frame"), [(500609, 40), (500610, 55), (500640, 55), (500611, 70)])
def test_q_grants_three_stacks_only_on_its_frame_and_skips_failed_cast(registry, pet, frame):
    team = party(pet)
    wait = frame / 60 - 0.025
    result = simulate_rotation(team, config(f"q q w({wait:.5f}) w(0.01) w(1)"), registry)
    assert [(w.original_step, w.code) for w in result.legality.warnings] == [(2, "cooldown"), (2, "energy")]
    layers = [(s.step_index, b) for s in result.steps for b in s.active_hero_state.triggered_buffs if b.id == YUAN]
    assert len(layers) == 1
    step, buff = layers[0]
    assert step == 4 and buff.stacks == 3
    assert buff.value == pytest.approx(0.003 + build_team(team, registry).slots[0].kibo.stage1.mastery * 0.000018)
    assert result.steps[2].active_hero_state.stage3_live.elem_dmg_up.get(Element.FIRE, 0) == 0
    assert result.steps[3].active_hero_state.stage3_live.elem_dmg_up[Element.FIRE] == pytest.approx(buff.value * 3)


def test_different_grantors_share_one_counter_and_one_full_bonus_until_expiry(registry):
    battle = clock(registry, 0, 100, 2000)
    grant(battle, 1, "q")
    grant(battle, 2, "e")
    assert not battle._named_buffs(YUAN, battle.hero)
    for action in ("qs1", "qs2", "f"):
        grant(battle, 1, action)
    battle._advance(15)
    for _ in range(3):
        grant(battle, 2)
    for _ in range(2):
        grant(battle, 3)
    expected = 3 * 0.003 + 3 * 0.0048 + 2 * 0.03
    assert fire_bonus(battle, battle.hero) == pytest.approx(expected)
    grant(battle, 3)
    expected += 0.03 + 0.05
    for unit in battle.actors:
        assert fire_bonus(battle, unit) == pytest.approx(expected)
    before = _cycle_state(battle)
    grant(battle, 3)
    assert _cycle_state(battle) != before
    expected += 0.03 - 0.003
    battle._advance(30.99)
    assert fire_bonus(battle, battle.hero) == pytest.approx(expected)
    (_, shared), = battle._named_buffs(YUAN, battle.kibo)
    assert shared.stacks == 9
    assert float(battle._buff_view(shared, "CARRIED").value) * 9 == pytest.approx(expected - 0.05)
    battle._advance(31)
    assert not battle._named_buffs(YUAN, battle.hero)
    assert fire_bonus(battle, battle.hero) == 0


def test_team_axis_locks_selected_q_before_new_stacks_and_keeps_mark_and_energy_balance(registry):
    team = party(500609, 500610, 500611)
    script = "q w(1) 2! q w(1.1) 3! q w(1.5) 1! a1 e w(16)"
    cfg = config(f"[{script}]")
    result = simulate_rotation(team, cfg, registry)
    assert result.legality == preprocess_rotation(team, cfg, registry).legality
    assert [(w.round, w.original_step, w.code) for w in result.legality.warnings] == [
        (2, 1, "energy"), (2, 4, "energy"), (2, 7, "energy"),
    ]
    assert [b.stacks for step in result.steps for b in step.active_hero_state.triggered_buffs
            if b.id == YUAN and b.op != "EXPIRE"] == [3, 6, 9]
    assert sum(b.id == FULL for b in result.steps[9].active_hero_state.carried_buffs) == 1
    contacts = [e for s in result.steps for e in s.parallel_events_settled
                if e.action == "q" and e.type == "kibo_hit" and e.dmg]
    assert [sum(e.slot == i for e in contacts) for i in (1, 2, 3)] == [1, 3, 9]
    assert [result.steps[i].team_marks_after["fire"] for i in (1, 4, 7)] == [0, 1, 2]
    assert result.steps[-1].active_hero_state.stage3_live.elem_dmg_up.get(Element.FIRE, 0) == 0
    manual = simulate_rotation(team, config(script), registry)
    assert manual.summary.total_damage == result.summary.total_damage > 0
    assert [s.step_settlement for s in manual.steps] == [s.step_settlement for s in result.steps]
    assert manual.steps[-1].team_marks_after == result.steps[-1].team_marks_after
