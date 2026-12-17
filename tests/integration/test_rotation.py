"""Rotation mechanics and end-to-end sample rotations."""

from copy import deepcopy
from pathlib import Path
from random import Random

import pytest
import yaml

from ap_workbench.cli.main import main
from ap_workbench.domain.combat import CombatantState, DamageSpec
from ap_workbench.domain.common import Element
from ap_workbench.domain.effects import TriggerSpec
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import SoulessenceBuildConfig, TeamBuildConfig
from ap_workbench.engine.combat.enemy import build_enemy
from ap_workbench.engine.combat.settlement import settle_damage
from ap_workbench.engine.rotation.dsl import RotationValidationError, validate_rotation
from ap_workbench.engine.rotation.service import compare_rotation_factors, preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.stage3 import eval_stage3
from ap_workbench.engine.stats.team import build_team
from ap_workbench.paths import builtin_presets_dir


def team(*heroes, kibo=None):
    slots = [{"hero": {"hero_id": hero}} for hero in heroes]
    if kibo:
        slots[0]["kibo"] = {"pet_id": kibo}
    return TeamBuildConfig.model_validate({"slots": slots})


def configure(registry, hero_id=109002, **actions):
    records = registry["actions"]
    key = str(hero_id)
    hero = deepcopy(records["heroes"][key])
    hero["actions"].update(actions)
    hero["transitions"] = []
    heroes = registry["heroes"]
    synthetic_skills = {}
    # Hand-built actions need a resource row without inheriting the real skill's cooldown.
    for index, name in enumerate(("e", "r"), 1):
        if name in actions:
            skill_id = -(hero_id * 10 + index)
            hero["actions"][name] = actions[name] | {"skill_id": skill_id}
            synthetic_skills[str(skill_id)] = {"sp_cost": 0, "cool_down_sec": 0}
    return registry | {
        "actions": records | {"heroes": records["heroes"] | {key: hero}},
        "heroes": heroes | {"skills": heroes["skills"] | synthetic_skills},
    }


def hit(t=0.1, mult=1, **kwargs):
    return dict(t=t, mult=mult, **kwargs)


def action(duration=0.5, *hits, **kwargs):
    return dict(full_duration=duration, hits=list(hits), **kwargs)


def buff(name, duration, value=0.2):
    return {"id": name, "name": name, "source": "fixture", "stat_channel": "atk", "stage": "stage3_pct",
            "value": value, "duration_sec": duration, "target_scope": "team"}


def run(registry, script, build=None, **settings):
    settings.setdefault("kibo_auto_skill_mode", "OFF")
    return simulate_rotation(build or team(109002), RotationConfig(script=script, **settings), registry)


@pytest.mark.parametrize(("pet_id", "slot", "counts"), [
    (500115, 1, [3, 3, 5, 3, 3, 5]),
    (500045, 2, [8, 8, 8, 8, 4, 8]),
    (500125, 2, [9, 9, 9, 9, 5, 9]),
    (500175, 1, [8, 8, 8, 8, 8, 13, 8]),
    (500313, 1, [4, 4, 4, 4, 4, 4, 10, 4]),
    (500320, 1, [3, 3, 3, 6, 3]),
    (500220, 2, [4, 4, 13, 4, 4, 24, 4]),
])
def test_kibo_cast_phases_repeat_with_the_skill(registry, pet_id, slot, counts):
    build = team(109002, kibo=pet_id)
    config = RotationConfig(script="w(0)", kibo_auto_skill_mode="OFF")
    timeline = _Timeline(build, config, registry, build_team(build, registry), damage=True)
    unit = (1, True)
    bp = timeline.actors[unit].actions["small_skills"][slot - 1]
    for expected in counts:
        timeline.parallel.clear()
        timeline._cast_kibo(unit, bp, f"qs{slot}", "kibo_auto_hit")
        timeline._advance(timeline.t + 5)
        assert len(timeline.parallel) == expected
        assert all(event.dmg > 0 for event in timeline.parallel)


@pytest.mark.parametrize(("pet_id", "regular", "enhanced"), [
    (500609, 1, 3), (500610, 3, 7), (500640, 3, 7), (500611, 9, 12),
])
def test_fox_selects_phase_from_existing_yuan_and_respects_expiration(registry, pet_id, regular, enhanced):
    unit = team(109002, kibo=pet_id)
    kibos = registry["kibos"]
    skill_id = str(registry["actions"]["kibos"][str(pet_id)]["q"]["skill_id"])
    skills = kibos["skills"]
    q = skills[skill_id] | {"sp_cost": 0, "cool_down_sec": 0}
    isolated = registry | {"kibos": kibos | {"skills": skills | {skill_id: q}}}
    result = run(isolated, "q w(6.1) q w(6.1) q w(6.1) q w(6.1) w(16) q w(6.1)", unit)
    q_hits = [
        sum(event.type == "kibo_hit" and event.dmg > 0 for event in step.parallel_events_settled)
        for step in result.steps if step.action.startswith("w(")
    ]
    assert q_hits == [regular, regular, regular, enhanced, 0, regular]


def test_armor_charge_followup_starts_after_the_hit_and_replaces_the_pending_phase(registry):
    armor = team(109002, kibo=500137)
    result = run(registry, "q w(4)", armor).steps[-1]
    hits = [event.t for event in result.parallel_events_settled if event.type == "kibo_hit" and event.dmg > 0]
    assert hits == pytest.approx([frame / 60 for frame in [62, 76, 80, 84, 178, 190, 202, 216, 220, 227, 234]])
    assert result.team_marks_after["earth"] == 1

    actions = deepcopy(registry["actions"])
    actions["kibos"]["500137"]["q"]["hits"][0]["condition"] = "missed_charge_test"
    result = run({**registry, "actions": actions}, "q w(4)", armor).steps[-1]
    hits = [event.t for event in result.parallel_events_settled if event.type == "kibo_hit" and event.dmg > 0]
    assert hits == pytest.approx([frame / 60 for frame in [126, 130, 134]])
    assert result.team_marks_after["earth"] == 0


def test_dsl_modes_comments_and_insertion_validation(registry):
    parsed = validate_rotation("a1-6 a*12 z2 z*4 q w(.2) # 注释\n2 q r 1!")
    assert parsed["valid"]
    tokens = parsed["tokens"]
    assert [item["text"] for item in tokens if item["cancel_intro"]] == ["2", "1!"]
    assert next(token["seconds"] for token in tokens if token["kind"] == "wait") == 0.2
    assert [(token["text"], token["target_slot"], token["seconds"]) for token in tokens
            if token["kind"] == "kibo"] == [("q", 1, 0.01), ("q", 2, 0.01)]
    with pytest.raises(RotationValidationError):
        run(registry, "11")
    with pytest.raises(ValueError, match="原始轴"):
        run(registry, "a", combo_insertions=[2])
    result = run(registry, "a1-6 a*12 z*4 w(0.5)")
    assert [row.action for row in result.steps[:6]] == [f"a{i}" for i in range(1, 7)]
    assert len(result.steps) == 23


def test_initial_slot_prefix_does_not_cast_swap_actions(registry):
    party = team(109002, 112001, 101014)
    reg = configure(registry, 109002, outro=action(0.5, hit(detached=True)))
    reg = configure(reg, 101014, intro=action(0.5, hit(detached=True)))
    direct = run(reg, "@3 e q r", party, initial_slot=2)
    switched = run(reg, "@1 3 e q r", party)
    legacy = run(reg, "3 e q r", party)
    assert direct.steps[0].active_slot == 3 and direct.steps[0].action == "e"
    assert switched == legacy
    assert direct.summary.duration_sec < switched.summary.duration_sec
    assert {event.action for event in switched.steps[0].parallel_events_settled} == {"intro", "outro"}
    assert all(event.action not in {"intro", "outro"} for step in direct.steps for event in step.parallel_events_settled)
    assert direct.expanded_script == "@3 e q r"
    assert run(reg, direct.expanded_script, party) == direct


def test_active_hero_buff_follows_switch_and_clears_only_for_its_owner(registry):
    active = buff("frontline", 5) | {"target_scope": "active_hero"}
    clear = action(buff_ops=[{"at": "cast", "buff_clear": "frontline"}])
    reg = configure(registry, 109002, e=action(buff_ops=[{"at": "cast", "buff": active}]), z=clear)
    reg = configure(reg, 112001, z=clear)
    result = run(reg, "e 2! z 1! z w(0)", team(109002, 112001))
    carries = [any(item.id == "frontline" for item in step.active_hero_state.carried_buffs) for step in result.steps]
    assert carries == [False, True, True, True, True, False]


@pytest.mark.parametrize(("water", "wood", "minimum", "left"), [
    (1, 1, 2, (1, 1)),
    (1, 2, 2, (1, 0)),
    (1, 2, 1, (0, 2)),
    (2, 2, 2, (0, 2)),
])
def test_mark_packet_consumes_only_one_eligible_element(registry, water, wood, minimum, left):
    op = {"elements": [6, 4], "max_count": 2, "min_element_count": minimum, "trigger_overlimit": False}
    reg = configure(registry, e=action(0.5, hit(mult=0, mark_add={"6": water, "4": wood})),
                    z=action(0.5, hit(mark_consume=[op])))
    marks = run(reg, "e z").steps[-1].team_marks_after
    assert (marks["water"], marks["wood"]) == left


def test_copy_at_the_mark_cap_can_choose_another_element(registry):
    base = configure(registry, e=action(0.5, hit(mult=0, mark_add={"6": 5})),
                     r=action(0.5, hit(mult=0, copy_last_mark=1)))
    opt_in = configure(base, r=action(0.5, hit(mult=0, copy_last_mark=1, copy_last_mark_fallback=True)))
    regular, fallback = (run(reg, "e r").steps[-1].team_marks_after for reg in (base, opt_in))
    assert regular["water"] == fallback["water"] == 5
    assert sum(regular.values()) == 5 and sum(fallback.values()) == 6


def test_hit_start_can_read_new_marks_before_damage_and_consumption(registry):
    bonus = {"at": "hit_start", "condition": {"has_mark": "wood"}, "buff": buff("pre-hit", 1, 0.5)}
    consume = {"elements": [4], "max_count": 1, "trigger_overlimit": False}
    first = hit(mark_add={"4": 1}, mark_consume=[consume])
    base = configure(registry, e=action(0.5, first))
    amended = configure(base, e=action(0.5, first | {"buff_ops": [bonus]}))
    normal, higher = (run(reg, "e").steps[0] for reg in (base, amended))
    assert normal.team_marks_after["wood"] == higher.team_marks_after["wood"] == 0
    assert higher.step_settlement.normal_dmg > normal.step_settlement.normal_dmg


def test_unbounded_break_listener_applies_one_enemy_buff(registry):
    op = {"at": "hit_last", "defer_until": "break", "buff": buff("enemy-break", 15) | {
        "target_scope": "enemy", "stat_channel": "dmg_down", "stage": "stage3_flat", "value": -0.15,
    }}
    reg = configure(registry, e=action(0.5, hit(buff_ops=[op])), z=action(0.5, hit(poise_mult=1000)))
    first, _, broken, _, broken_again = run(reg, "e w(20) z w(20) z").steps
    assert all(item.id != "enemy-break" for item in first.enemy_state.active_debuffs)
    assert any(item.id == "enemy-break" for item in broken.enemy_state.active_debuffs)
    assert all(item.id != "enemy-break" for item in broken_again.enemy_state.active_debuffs)


def test_independent_buff_layers_keep_separate_expiration_at_cap(registry):
    effect = buff("separate-ends", 2) | {"max_stacks": 2, "stack_rule": "stack", "independent_duration": True}
    reg = configure(registry, e=action(0.5, buff_ops=[{"at": "cast", "buff": effect}]))
    result = run(reg, "e e e w(.6) w(.5) w(.5) w(0)")
    waits = [step.active_hero_state for step in result.steps[3:]]
    expired = [[item.stacks for item in view.triggered_buffs if item.id == "separate-ends" and item.op == "EXPIRE"]
               for view in waits]
    carried = [[item.stacks for item in view.carried_buffs if item.id == "separate-ends"] for view in waits]
    assert expired == [[], [1], [1], []]
    assert carried == [[2], [2], [1], []]


def test_action_startup_offsets_the_release_hits_and_cancel_window(registry):
    reg = configure(registry, e=action(1.0, hit(0.5, detached=True, launch_t=0.4),
                                       startup_sec=1.2, cancel_to={"z": 0.2}))
    full, = run(reg, "e").steps
    shortened = run(reg, "e z").steps[0]
    assert full.time_range == pytest.approx((0, 2.2))
    assert [event.t for event in full.parallel_events_settled] == pytest.approx([1.7])
    assert shortened.time_range == pytest.approx((0, 1.4))
    assert shortened.step_settlement.step_total_dmg == 0


@pytest.mark.parametrize(("team_size", "rotation_size"), [(2, 3), (3, 2)])
def test_rotation_engine_enforces_preset_size(registry, team_size, rotation_size):
    party = team(*(109002, 112001, 101014)[:team_size])
    config = RotationConfig(script="@1 e", slot_count=rotation_size)
    for rotate in (preprocess_rotation, simulate_rotation, compare_rotation_factors):
        with pytest.raises(ValueError, match=f"该轴为 {rotation_size} 人轴，不能用于 {team_size} 人编队"):
            rotate(party, config, registry)


def test_rotation_cli_initial_slot_roundtrips(capsys):
    command = ["rotation", "--example", "xiaer_break_6gold", "--format", "json", "--pass1-only"]
    assert main([*command, "--script", "e q r", "--initial-slot", "3"]) == 0
    result = capsys.readouterr().out
    assert '"expanded_script": "@3 e q r"' in result
    assert main([*command, "--script", "@3 e q r", "--initial-slot", "1"]) == 0
    assert capsys.readouterr().out == result


def test_combo_and_q_transitions(registry):
    aa = run(registry, "aa")
    repeated = run(registry, "a1 a1")
    assert aa.summary.total_damage != repeated.summary.total_damage
    assert aa.summary.duration_sec != repeated.summary.duration_sec
    assert run(registry, "ez").summary.duration_sec != run(registry, "ze").summary.duration_sec
    separated = run(registry, "a q a")
    assert [row.action for row in separated.steps] == ["a1", "q", "a2"]
    assert separated.steps[0].duration_reason == "a1.cancel_to.a"
    assert separated.summary.duration_sec == pytest.approx(aa.summary.duration_sec + 0.01)
    derived = run(registry, "e q z")
    assert derived.steps[-1].action == "z2"
    assert derived.summary.duration_sec == pytest.approx(run(registry, "ez").summary.duration_sec + 0.01)


def test_cut_late_attached_preserve_detached_and_boundary_cast(registry):
    reg = configure(registry, e=action(1, hit(), hit(0.6), hit(0.4, detached=True),
                                       hit(0.7, detached=True, launch_t=0.5),
                                       cancel_to={"a": 0.4}),
                    a1=action(0.5, hit(), buff_ops=[{"at": "cast", "buff": buff("start", 5)}]))
    result = run(reg, "e a")
    assert len(result.steps[0].step_settlement.breakdown) == 1
    delayed, main = result.steps[1].step_settlement.breakdown
    assert delayed.base_damage == main.base_damage
    assert delayed.base_damage > result.steps[0].step_settlement.breakdown[0].base_damage
    assert result.steps[1].parallel_events_settled[0].type == "detached_hit"
    assert result.steps[1].parallel_events_settled[0].t == 0.4


def test_terminal_xiaoyu_heavy_settles_launched_tail(registry):
    party = team(101010)
    terminal = run(registry, "r z", party)
    cutoff = run(registry, "r z w(0)", party)
    waited = run(registry, "r z w(0.35)", party)

    heavy = terminal.steps[-1]
    assert heavy.action == "z3"
    assert heavy.duration_reason == "z3.full.detached_tail"
    assert heavy.time_range[1] - heavy.time_range[0] == pytest.approx(1.986666667)
    assert heavy.step_settlement.overlimit_dmg > 0
    assert terminal.summary.total_damage == waited.summary.total_damage > cutoff.summary.total_damage
    assert cutoff.steps[-1].time_range[1] - heavy.time_range[0] == pytest.approx(1.65)


def test_q_cast_buff_applies_immediately(registry):
    party = team(109002, kibo=500364)
    reg = configure(registry, e=action(0.5, hit(0, element=6)))
    first = run(reg, "q e", party)
    second = run(reg, "e q", party)
    assert first.steps[1].time_range == (0.01, 0.51)
    assert first.steps[1].step_settlement.normal_dmg > second.steps[0].step_settlement.normal_dmg


def test_kibo_auto_scheduler_preserves_detached_hits_after_swap(registry):
    party = team(109002, 112001, kibo=500364)
    automatic = run(registry, "w(10)", party, kibo_auto_skill_mode="AUTO_CD")
    disabled = run(registry, "w(10)", party)
    events = [event for event in automatic.steps[0].parallel_events_settled if event.type == "kibo_auto_hit"]
    assert automatic.summary.kibo_dmg > 0 and disabled.summary.kibo_dmg == 0
    assert events[0].t == pytest.approx(0.50 + 55 / 60)
    assert any(event.action == "qs1" and event.t == pytest.approx(5 + 55 / 60) for event in events)
    assert any(view.name == "层浪" and view.stacks > 1 for view in automatic.steps[0].active_hero_state.triggered_buffs)
    swapped = run(registry, "w(3.75) 2! w(2)", party, kibo_auto_skill_mode="AUTO_CD")
    sustained = run(registry, "w(6)", party, kibo_auto_skill_mode="AUTO_CD")
    outgoing_hits = [event.t for row in swapped.steps[1:] for event in row.parallel_events_settled
                     if event.type == "kibo_auto_hit" and event.action == "qs2" and event.slot == 1]
    assert swapped.steps[1].active_slot == 2 and outgoing_hits
    assert outgoing_hits == pytest.approx([event.t for event in sustained.steps[0].parallel_events_settled
                                          if event.action == "qs2" and event.t >= 3.75])
    no_damage = run(registry, "w(10)", party, kibo_auto_skill_mode="AUTO_CD", include_kibo_damage=False)
    assert no_damage.summary.kibo_dmg == 0 and no_damage.steps[0].parallel_events_settled
    assert no_damage.steps[0].enemy_state.poise == automatic.steps[0].enemy_state.poise


def test_nine_marks_overlimit_and_light_tags(registry):
    elements = list(range(1, 10))
    mark_all = {str(element): 9 for element in elements}
    consume = [{"elements": [element], "max_count": 5} for element in elements]
    reg = configure(registry, a1=action(0.5, hit(mark_add=mark_all)),
                    e=action(0.5, hit()), r=action(0.5, hit(mark_consume=consume)))
    result = run(reg, "a w(5) e r w(7)")
    assert set(result.steps[0].team_marks_after.values()) == {5}
    assert set(result.steps[3].team_marks_after.values()) == {0}
    periodic = result.steps[2].step_settlement.breakdown[-1]
    assert periodic.track == "overlimit" and "overlimit" not in periodic.tags
    burst = result.steps[3]
    assert sum(row.track == "overlimit" for row in burst.step_settlement.breakdown) == 9
    assert burst.step_settlement.true_dmg > 0
    assert burst.enemy_state.freeze_remaining_sec > 0
    channels = {view.stat_channel for view in burst.enemy_state.active_debuffs}
    assert channels == {"def_", "all_elem_dmg_down", "poise_taken_mult"}
    burn = result.steps[-1]
    assert len([event for event in burn.parallel_events_settled if event.type == "fire_burn"]) == 6
    assert all("overlimit" not in row.tags for row in burn.step_settlement.breakdown)
    assert any("回能" in line for line in burst.events_log)
    assert {"mastery", "def_pen_pct"} <= {view.stat_channel for view in burst.active_hero_state.triggered_buffs}


@pytest.mark.parametrize("gain_on_spend", [False, True])
def test_soulessence_mark_grace_starts_when_marks_drop_below_threshold(registry, gain_on_spend):
    hero = 101010
    party = team(hero)
    party.slots[0].soulessence = SoulessenceBuildConfig(soulessence_id=10239)
    grants = {"1": 2, "2": 1}
    spend = [{"elements": [1], "max_count": 1, "trigger_overlimit": False}]
    reg = configure(
        registry, hero,
        a1=action(0.5, hit(0, 0, mark_add=grants)),
        a2=action(0.5, hit(0, 0, mark_consume=spend)),
        e=action(0.5, hit(0.25, 0, mark_add=grants if gain_on_spend else {}, mark_consume=spend)),
        r=action(0.5, hit(0)),
    )
    opening = "w(5)" if gain_on_spend else "a w(4.5)"
    setup = f"{opening} e w(2.5) a2"
    before_expiry = run(reg, f"{setup} w(4.749999) r", party).steps[-1]
    on_expiry = run(reg, f"{setup} w(4.75) r", party).steps[-1]
    assert before_expiry.time_range[0] == pytest.approx(13.249999, abs=1e-9, rel=0)
    assert on_expiry.time_range[0] == 13.25
    assert sum(before_expiry.team_marks_after.values()) == sum(on_expiry.team_marks_after.values()) == 1
    assert any(buff.stat_channel == "mastery" for buff in before_expiry.active_hero_state.carried_buffs)
    assert not any(buff.stat_channel == "mastery" for buff in on_expiry.active_hero_state.carried_buffs)
    assert before_expiry.step_settlement.breakdown[0].mastery_mult > on_expiry.step_settlement.breakdown[0].mastery_mult


def test_pursuit_caps_and_uses_core_break_multipliers(registry):
    reg = configure(registry, 112001, e=action(0.5, hit(mark_add={"7": 5, "9": 5})),
                    r=action(0.5, hit(mark_consume=[
                        {"elements": [7], "max_count": 5, "apply_pursuit": True},
                        {"elements": [9], "max_count": 5, "apply_pursuit": True},
                    ])), z=action(0.5, hit(poise_mult=100)))
    result = run(reg, "e r z e", team(112001))
    assert result.steps[1].enemy_state.pursuit_stacks == 6
    damage, = result.steps[-1].step_settlement.breakdown
    assert damage.break_base_mult == 1.5 and damage.break_direct_mult == pytest.approx(1.6)


def test_break_previews_carry_expiry_and_reset(registry):
    reg = configure(registry, a1=action(0.5, hit(poise_mult=12.5),
                                      buff_ops=[{"at": "cast", "buff": buff("short", 1.1)}]),
                    a2=action(0.5, hit(poise_mult=15)),
                    a3=action(0.5, hit(poise_mult=0.01)),
                    f=action(1.35, hit()))
    config = RotationConfig(script="a a a w(11) a", kibo_auto_skill_mode="OFF",
                            enemy={"enable_dynamic_toughness": True})
    party = team(109002)
    report = preprocess_rotation(party, config, reg)
    assert report.annotated_steps[0].enemy_poise_after.status == "STAGE1_COMBO"
    assert report.annotated_steps[1].enemy_poise_after.status == "CRITICAL_EXECUTE"
    assert [window.kind for window in report.combo_windows[:2]] == ["STAGE1_70PCT", "CRITICAL_EXECUTE"]
    assert report.combo_windows[0].valid_insert_after_steps == [1]
    assert 2 not in report.combo_windows[0].valid_insert_after_steps
    assert any(item.name == "short" and item.op == "APPLY" for item in report.annotated_steps[0].triggered_buffs)
    assert report.annotated_steps[2].carried_buffs[0].name == "short"
    critical = report.combo_windows[1].insert_previews[0]
    assert critical.after_step == 2 and critical.triggers_break
    assert critical.break_window == (1, 12)
    assert any("short" in message for message in critical.broken_buffs_warning)
    confirmed = config.model_copy(update={"combo_insertions": [2]})
    final = preprocess_rotation(party, confirmed, reg)
    settled = simulate_rotation(party, confirmed, reg)
    assert final.annotated_steps[2].enemy_poise_after.status == "BROKEN"
    assert final.annotated_steps[-2].enemy_poise_after.max == 32000
    assert settled.summary.break_summary.windows == [(1, 12)]
    assert [row.enemy_state.poise for row in settled.steps] == [row.enemy_poise_after for row in final.annotated_steps]


def test_combo_stage_override_and_skipped_after_poise_gone(registry):
    path = builtin_presets_dir() / "teams" / "xiaer_break_6gold.yaml"
    party = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    script = "3 e q r 2 e q r 1 q r z2 e z2 a a z2"
    enemy = {"stage_poise_mult": 0.70}

    # 一阶段窗口严格在进入二阶段前截止，不与二阶段重叠；架势归零（破韧）后不再出现二阶段窗口
    plan = preprocess_rotation(party, RotationConfig(script=script, enemy=enemy), registry)
    assert [(w.kind, w.valid_insert_after_steps) for w in plan.combo_windows] == [
        ("STAGE1_70PCT", [8]),
        ("CRITICAL_EXECUTE", list(range(11, 16))),
    ]

    # 破韧（架势条消失）后手写大写 F 不触发、不耗时、不计伤害、不计合击步位
    broken_manual = simulate_rotation(
        party, RotationConfig(script="3 e q r 2 e q r 1 q r z2 e f F z2 a a z2", enemy=enemy), registry,
    )
    skipped = broken_manual.steps[14]
    assert skipped.action == "f" and skipped.duration_reason == "f.skipped_broken"
    assert skipped.time_range[0] == skipped.time_range[1]
    assert skipped.step_settlement.step_total_dmg == 0 and skipped.step_settlement.kibo_dmg == 0
    assert broken_manual.summary.break_summary.combo_insertions == [14]

    # 同一管架势已选二阶段合击后不再重复提供该管二阶段窗口；多重插入导致后续合击落入破韧态时跳过不计
    confirmed = preprocess_rotation(party, RotationConfig(script=script, enemy=enemy, combo_insertions=[13]), registry)
    assert [w.kind for w in confirmed.combo_windows] == ["STAGE1_70PCT"]
    double = simulate_rotation(party, RotationConfig(script=script, enemy=enemy, combo_insertions=[13, 14]), registry)
    assert double.summary.break_summary.combo_insertions == [14]
    second_f = double.steps[15]
    assert second_f.action == "f" and second_f.duration_reason == "f.skipped_broken"
    assert second_f.step_settlement.step_total_dmg == 0 and second_f.time_range[0] == second_f.time_range[1]
    skipped_combo, = double.summary.break_summary.skipped_combos
    assert (skipped_combo.step_index, skipped_combo.original_step, skipped_combo.reason) == (16, 14, "f.skipped_broken")
    assert skipped_combo.message in second_f.events_log

    # 无架势杂兵与未达阈值的普通架势态同样跳过合击不计入计算
    no_poise = simulate_rotation(party, RotationConfig(script="3 e f", enemy={"enemy_type": 3}), registry)
    assert no_poise.steps[-1].duration_reason == "f.skipped_no_poise"
    assert no_poise.steps[-1].step_settlement.step_total_dmg == 0
    assert no_poise.summary.break_summary.skipped_combos[0].reason == "f.skipped_no_poise"
    normal_poise = simulate_rotation(party, RotationConfig(script="3 e f"), registry)
    assert normal_poise.steps[-1].duration_reason == "f.skipped_normal"
    assert normal_poise.steps[-1].step_settlement.step_total_dmg == 0
    assert normal_poise.summary.break_summary.skipped_combos[0].reason == "f.skipped_normal"


def test_team_unique_gear_applies_once_and_timed_vs_step(registry):
    path = builtin_presets_dir() / "teams" / "xiaer_direct_6gold.yaml"
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    loaded["slots"][2]["equips"] = loaded["slots"][1]["equips"]
    party = TeamBuildConfig.model_validate(loaded)
    report = run(registry, "2 e 3 e 1 a", party)
    last = report.steps[-1].active_hero_state
    matching = [view for view in last.carried_buffs if view.stat_channel == "all_elem_dmg_up"
                and view.value == pytest.approx(0.25)]
    assert len(matching) == 1 and matching[0].stacks == 1
    synthetic = configure(registry, e=action(0.5, hit(),
                                             buff_ops=[{"at": "cast", "buff": buff("短", 1.1)}]),
                          a1=action(0.5, hit()))
    timed = run(synthetic, "e w(2) a")
    step = run(synthetic, "e w(2) a", timing_mode="step")
    assert step.summary.duration_sec is None and step.summary.dps is None
    assert step.steps[-1].time_range is None
    assert step.steps[-1].step_settlement.normal_dmg > timed.steps[-1].step_settlement.normal_dmg


def test_single_hit_matches_direct_core_settlement(registry):
    reg = configure(registry, a1=action(0.5, hit(element=8, mult=2.4)))
    build = team(109002)
    config = RotationConfig(script="a", crit_mode="non_crit")
    slot, = build_team(build, reg).slots
    tags = ("a", "light")
    stats = eval_stage3(slot.hero_panel.live, stage2_tagged=slot.hero_modifiers, active_tags=tags, registry=reg)
    caster = CombatantState(level=100, camp="player", elements=slot.hero.elements, stats=stats)
    target = build_enemy(config.enemy, reg).as_combatant()
    expected = settle_damage(caster, target, DamageSpec(element=Element.LIGHT, skill_mult=2.4,
                                                       tags=tags, crit_mode="non_crit"), reg)
    result = simulate_rotation(build, config, reg)
    assert result.steps[0].step_settlement.breakdown == [expected]
    assert result.summary.total_damage == expected.damage


def test_skill_levels_scale_special_and_common_actions(registry):
    for hero_id in (109002, 101003):
        low = team(hero_id)
        build = low.slots[0].hero
        skill_id = registry["heroes"]["heroes"][str(hero_id)]["forms"][0]["skillSystem"][1]
        high = low.model_copy(update={"slots": [
            low.slots[0].model_copy(update={"hero": build.model_copy(update={"skill_levels": {skill_id: 12}})}),
        ]})
        low.slots[0].hero.skill_levels[skill_id] = 1
        assert run(registry, "e", high).summary.total_damage > run(registry, "e", low).summary.total_damage


@pytest.mark.parametrize(("setup", "marks", "bonus"), [
    ("e", {}, 4),
    ("e", {"6": 1, "8": 1}, 4),
    ("a6", {"8": 2}, 6),
    ("e w(4.4)", {"6": 2}, 6),
    ("e", {"6": 2}, 10),
    ("r w(4.95)", {"8": 1}, 10),
])
def test_xiaer_z2_client_frames_and_mark_branches(registry, setup, marks, bonus):
    reg = configure(registry, a1=action(0.5, hit(mark_add=marks)))
    result = run(reg, f"a1 {setup} z2", crit_mode="non_crit")
    before, throw = result.steps[-2:]
    hits = [entry for entry in throw.step_settlement.breakdown if entry.track == "normal" and "z" in entry.tags]
    attack = float(throw.active_hero_state.stage3_live.atk)
    assert [float(entry.base_damage) / attack for entry in hits] == pytest.approx(
        [0.2] * 5 + [1.4, 0.4, bonus, 0.4, 0.4, 0.4],
    )
    start, end = throw.time_range
    assert end - start == pytest.approx(193 / 60)
    assert [event.t - start for event in throw.parallel_events_settled if event.action == "z2"] == pytest.approx(
        [frame / 60 for frame in (96, 139, 144, 149, 154, 159)],
    )
    assert throw.team_marks_after == before.team_marks_after
    assert "brave" not in throw.active_hero_state.states


def test_xiaer_a6_can_cancel_into_javelin(registry):
    normal, throw = run(registry, "a6 z").steps
    assert normal.time_range == (0, 0.5)
    assert normal.active_hero_state.states["brave"] == 1
    assert throw.action == "z2"


def test_ice_diminishing_returns_on_real_boss(registry):
    reg = configure(registry, r=action(0.2, hit(0, mark_add={"5": 2},
                                              mark_consume=[{"elements": [5], "max_count": 2}])))
    script = "r w(1) r w(1) r"
    boss = run(reg, script, enemy={"enemy_id": 310054})
    dummy = run(reg, script)
    assert [boss.steps[index].enemy_state.freeze_remaining_sec for index in (0, 2, 4)] == pytest.approx([0.8, 0.3, 0])
    assert [dummy.steps[index].enemy_state.freeze_remaining_sec for index in (0, 2, 4)] == pytest.approx([0.8] * 3)


def test_abyss_break_multiplier_uses_phase_two_track(registry):
    reg = configure(registry, e=action(0.5, hit(poise_mult=100)), a1=action(0.5, hit()))
    party = team(109002)
    party.global_bonuses.abyss_buff_ids = [1020002]
    hit_after_break, = run(reg, "e a", party).steps[-1].step_settlement.breakdown
    assert hit_after_break.break_base_mult == pytest.approx(2.2)


@pytest.mark.parametrize(("name", "script"), [
    ("break", "3 e q r 2 e q r 1 q r z2 e z2 a a z2"),
    ("direct", "2 e q r 3 e z r q 1 q r z2 e z2 a a z2 a a z2"),
])
def test_xiaer_sample_factor_comparison(registry, name, script):
    path = builtin_presets_dir() / "teams" / f"xiaer_{name}_6gold.yaml"
    party = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    config = RotationConfig(script=script, enemy={"stage_poise_mult": 0.55} if name == "break" else {})
    plan = preprocess_rotation(party, config, registry)
    if name == "break":
        critical = next(preview for window in plan.combo_windows if window.kind == "CRITICAL_EXECUTE"
                        for preview in window.insert_previews)
        assert critical.triggers_break
        config = config.model_copy(update={"combo_insertions": [critical.after_step]})
    else:
        assert plan.annotated_steps[-1].enemy_poise_after.break_count == 0
    compared = compare_rotation_factors(party, config, registry)
    summary = compared.enabled.summary
    assert compared.total_damage_delta > 0 and compared.dps_delta > 0
    assert summary.total_damage == sum((summary.normal_dmg, summary.overlimit_dmg, summary.true_dmg, summary.kibo_dmg))
    assert summary.total_damage == sum(item.damage for item in summary.damage_shares)
    assert summary.kibo_dmg > 0
    if name == "break":
        left, right = summary.break_summary.windows[0]
        assert right - left == pytest.approx(11)
        assert summary.break_summary.break_damage_ratio > 0
    off = simulate_rotation(party, config.model_copy(update={"kibo_auto_skill_mode": "OFF"}), registry)
    assert not any(event.type == "kibo_auto_hit" for step in off.steps for event in step.parallel_events_settled)
    assert summary.kibo_dmg > off.summary.kibo_dmg


def test_abi_overlimit_reduces_a_teammates_skill_cooldown(registry):
    party = team(109002, 107003)
    remaining = []
    for grade in (1, 2):
        party.slots[1].hero.grade = grade
        result = run(registry, "e 2 e r 1! e", party)
        warning, = result.legality.warnings
        assert warning.action == "e" and warning.code == "cooldown" and warning.original_step == 6
        remaining.append(warning.remaining_cd_sec)
    assert remaining[0] - remaining[1] == pytest.approx(3)


def test_sudden_inspiration_resets_auto_skills_without_refreshing_signature(registry):
    build = team(104001, kibo=500364)
    build.slots[0].kibo.factors = {2: 533810}
    result = run(registry, "w(1.75) q w(4) q", build, kibo_auto_skill_mode="AUTO_CD")
    assert max(result.steps[0].kibo_state.auto_skill_cds.values()) > 0
    assert max(result.steps[1].kibo_state.auto_skill_cds.values()) == 0
    assert any(w.action == "q" and w.code == "cooldown" for w in result.legality.warnings)


@pytest.mark.parametrize("pet_id, name", [(500557, "恶灵吸取"), (500558, "摄灵领域")])
def test_spirit_crit_damage_uses_base_rate(registry, pet_id, name):
    build = team(104001, kibo=pet_id)
    slot = build_team(build, registry).slots[0]
    step, = run(registry, "q", build).steps
    buff, = [b for b in step.active_hero_state.triggered_buffs if b.name == name]
    assert buff.value == pytest.approx(min(0.075, 0.015 + 0.0857 * slot.kibo.stage1.cri))


def test_bojingui_signature_hits_and_vulnerability(registry):
    build = team(104001, kibo=500639)
    _, wait = run(registry, "q w(4)", build).steps
    times = [e.t for e in wait.parallel_events_settled if e.action == "q"]
    assert times == pytest.approx([f / 60 for f in (24, 29, 34, 105, 126, 172, 183, 186, 189)])
    debuff, = wait.enemy_state.active_debuffs
    assert debuff.name == "狱火连斩" and debuff.value == pytest.approx(-0.04)


@pytest.mark.parametrize("soul, axis, expected", [
    (10086, "e", [[(1, 0.15)]]),
    (10148, "a a a", [[(1, 0.021)], [(2, 0.021)], [(3, 0.021)]]),
    (10164, "e", [[]]),
    (10164, "r e", [[(3, 0.05), (3, 0.14)], [(4, 0.05), (4, 0.14)]]),
])
def test_chiyo_soulessence_passives(registry, soul, axis, expected):
    build = team(104001)
    build.slots[0].soulessence = SoulessenceBuildConfig(soulessence_id=soul)
    result = run(registry, axis, build)
    name = registry["soulessence"]["soulessence"][str(soul)]["name"]
    for step, effects in zip(result.steps, expected, strict=True):
        buffs = [b for b in step.active_hero_state.triggered_buffs if b.name == name]
        assert [b.stacks for b in buffs] == [count for count, _ in effects]
        assert [b.value for b in buffs] == pytest.approx([value for _, value in effects])


def test_completed_rule_coverage_and_factor_variants(registry):
    souls = registry["soulessence"]
    for rarity, count in ((3, 35), (4, 22)):
        ids = [key for key, row in souls["soulessence"].items() if row["rarity"] == rarity]
        assert len(ids) == count
        assert all(grade["rule"] for key in ids for grade in souls["grades"][key].values())

    factors = registry["kibos"]["factors"]
    assert len(factors) == 234
    assert all(row["classification"] != "descriptive" for row in factors.values())
    for timed, permanent in (("531053", "531159"), ("531054", "531160")):
        before, after = (factors[key]["rule"]["triggers"][0] for key in (timed, permanent))
        assert factors[permanent]["family_root_id"] == int(timed)
        assert before["condition"] == {"observe": "combat_start"} and after["condition"] is None
        assert [part["effects"][0]["duration_sec"] for part in (before, after)] == [15, None]
        assert [part["effects"][0]["value"] for part in (before, after)] == [-45, -45]
    for index, value in enumerate((0.05, 0.075, 0.10)):
        effects = factors[str(532056 + index)]["rule"]["triggers"][0]["effects"]
        assert [part["value"] for part in effects] == pytest.approx([value, value])
    for index, value in enumerate((0.03, 0.045, 0.06)):
        effects = factors[str(532065 + index)]["rule"]["triggers"][0]["effects"]
        assert [part["value"] for part in effects] == pytest.approx([-0.02, -0.02, value])
    for index, value in enumerate((0.016, 0.025, 0.032)):
        effect, = factors[str(532092 + index)]["rule"]["triggers"][0]["effects"]
        assert effect["value"] == pytest.approx(value)
    for factor, values in ((533040, {115: -840}), (533041, {115: -1260}), (533042, {115: -1680}),
                           (533809, {115: -1000, 105: 1100}), (533823, {115: -2100})):
        row = factors[str(factor)]
        assert row["classification"] == row["rule"]["kind"] == "static"
        assert {part["attr_id"]: part["value"] for part in row["rule"]["static"]} == values


def test_xiaoyu_future_star_and_shared_vulnerability(registry):
    path = Path(__file__).resolve().parents[1] / "fixtures" / "teams" / "小玉超限.yaml"
    party = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    # The heavy attack grants Miaomiao Combo and unlocks Fengtang's second E.
    config = RotationConfig(script="2 z e q w(3) e 3 q w(3) 1 a")
    static = build_team(party, registry)
    plan = preprocess_rotation(party, config, registry)
    result = simulate_rotation(party, config, registry)
    assert static.warnings == plan.warnings == result.warnings == []
    assert static.team_unique_conflicts == {"dna_533817_vuln": [2, 3], "kibo_skill_5101313_atk": [2, 3]}

    first, second = (result.steps[i].active_hero_state for i in (2, 5))
    assert [(item.op, item.stacks) for step in (first, second) for item in step.triggered_buffs
            if item.name == "未来之星"] == [("APPLY", 1), ("STACK", 2)]
    stage2_atk = static.slots[1].hero_panel.live.atk
    # 未来之星 (+10.8% / +21.6%) + 枫糖 E 闪亮旋风 (+5%) + 音霸蛙 Q 演奏家 (+2%)
    # 喵喵连击持有者另获得枫糖 2 弦提供的二阶攻击力 8% 固值。
    assert first.stage3_live.atk == pytest.approx(stage2_atk * 1.238)
    assert second.stage3_live.atk == pytest.approx(stage2_atk * 1.366)
    assert any(item.name == "未来之星" and item.stacks == 2
               for item in result.steps[-1].active_hero_state.carried_buffs)

    refreshed = [item for step in result.steps for item in step.active_hero_state.triggered_buffs
                 if item.name == "灵巧聪慧"]
    assert refreshed[0].op == "APPLY" and refreshed[0].source.startswith("slot:2:")
    assert any(item.op == "REFRESH" and item.source.startswith("slot:3:") for item in refreshed)
    debuffs = {d.name: d for d in result.steps[-1].enemy_state.active_debuffs}
    assert debuffs["灵巧聪慧"].stacks == 1 and debuffs["灵巧聪慧"].value == pytest.approx(-0.15)

    for slot in party.slots[1:]:
        del slot.kibo.factors[2]
    baseline = simulate_rotation(party, config, registry)
    with_debuff = next(b for b in result.steps[-1].step_settlement.breakdown if b.track == "normal")
    without = next(b for b in baseline.steps[-1].step_settlement.breakdown if b.track == "normal")
    assert with_debuff.elem_mult - without.elem_mult == pytest.approx(0.15)
    assert with_debuff.damage > without.damage


def test_xiaoyu_full_rotation_marks_overlimit_and_starlinks(registry):
    path = Path(__file__).resolve().parents[1] / "fixtures" / "teams" / "小玉超限.yaml"
    party = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    result = simulate_rotation(party, RotationConfig(script="2 e q r 3 e q r 1 e q r z"), registry)
    assert result.summary.overlimit_dmg > 0
    assert result.summary.true_dmg > 0
    # 枫糖离场产光印记，涂山小玉入场/E/R/Z 消耗风/光印记打超限
    logs = [entry for step in result.steps for entry in step.events_log]
    assert any("light印记 +" in entry for entry in logs)
    assert any("wind印记 +" in entry for entry in logs)
    assert any("wood印记 +" in entry for entry in logs)
    assert any("wind超限" in entry for entry in logs)
    assert any("light超限" in entry for entry in logs)
    assert result.steps[8].action == "1"
    assert any(event.action == "intro" for event in result.steps[9].parallel_events_settled)
    assert any("wind超限" in entry for entry in result.steps[9].events_log)
    assert result.steps[11].action == "r" and sum(b.damage for b in result.steps[11].step_settlement.breakdown if b.track == "overlimit") > 0

    # q 后立刻切人（q 3 / q 1）不应吞掉奇波 Q 的脱手产风印记，且同步内同源 REFRESH 不重复堆积
    swap_q = simulate_rotation(party, RotationConfig(script="2 r e e q 3 e r q 1 e q r"), registry)
    assert swap_q.steps[5].action == "3" and swap_q.steps[5].team_marks_after["wind"] == 1
    assert swap_q.steps[9].action == "1" and swap_q.steps[9].team_marks_after["wind"] == 4
    assert swap_q.steps[12].action == "r" and swap_q.steps[12].events_log.count("wind超限") == 3
    assert swap_q.steps[12].team_marks_after["wind"] == 3
    for step in swap_q.steps:
        refreshes = [b for b in step.active_hero_state.triggered_buffs if b.op == "REFRESH"]
        keys = [(b.id, b.source, b.stat_channel, b.stacks, b.remaining_sec) for b in refreshes]
        assert len(keys) == len(set(keys))

    hyy_r = registry["actions"]["heroes"]["101003"]["actions"]["r"]
    assert [hit["mark_add"] for hit in hyy_r["hits"] if hit.get("mark_add")] == [{"1": 1}, {"1": 1}, {"1": 1}]


@pytest.mark.parametrize(("grade", "skill_level", "reduction", "stacks"), [
    (0, 4, 0.13, 1), (0, 11, 0.20, 1), (1, 11, 0.20, 2),
])
def test_misha_thorns_use_attack_skill_level_and_grade(registry, grade, skill_level, reduction, stacks):
    party = team(107002)
    party.slots[0].hero.grade = grade
    party.slots[0].hero.skill_levels[10700201] = skill_level
    result = run(registry, "a4 w(0.2) z a1", party)
    first, = [buff for buff in result.steps[1].enemy_state.active_debuffs if buff.name == "荆棘"]
    assert first.value == pytest.approx(-reduction)
    assert first.stacks == 1
    enemy = result.steps[-1].enemy_state
    thorns, = [buff for buff in enemy.active_debuffs if buff.name == "荆棘"]
    assert thorns.value == pytest.approx(-reduction)
    assert thorns.stacks == stacks
    assert enemy.effective_def == pytest.approx(1000 * (1 - stacks * reduction))


def test_misha_wood_and_wind_buffs_use_base_hp(registry):
    path = Path(__file__).resolve().parents[1] / "fixtures" / "teams" / "小玉超限.yaml"
    party = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    last = run(registry, "r e w(1) a1", party, initial_slot=3).steps[-1]
    assert last.active_hero_state.stage1_base.max_hp == 10383
    assert last.active_hero_state.stage2_panel.max_hp > 24000
    buffs = {(buff.name, buff.stat_channel): buff for buff in last.active_hero_state.carried_buffs}
    for channel in ("elem_dmg_up:2", "elem_dmg_up:4"):
        prayer = buffs["森之祈愿", channel]
        seeds = buffs["育树之风", channel]
        assert prayer.value == pytest.approx(0.26383)
        assert seeds.stacks == 4
        assert seeds.value * seeds.stacks == pytest.approx(0.26383)


def test_all_heroes_and_kibos_simulate_cleanly(registry):
    hero_ids = sorted(int(k) for k in registry["heroes"]["heroes"])
    for index, hero_id in enumerate(hero_ids):
        partner_id = hero_ids[(index + 1) % len(hero_ids)]
        party = TeamBuildConfig.model_validate({"slots": [
            {"hero": {"hero_id": hero_id, "grade": 6}},
            {"hero": {"hero_id": partner_id, "grade": 6}},
        ]})
        result = simulate_rotation(party, RotationConfig(script="a*2 z e r 2 e 1 a"), registry)
        assert result.summary.total_damage >= 0
    kibo_ids = sorted(int(k) for k in registry["actions"]["kibos"])
    for pet_id in kibo_ids:
        party = TeamBuildConfig.model_validate({"slots": [
            {"hero": {"hero_id": 101010}, "kibo": {"pet_id": pet_id}},
        ]})
        result = simulate_rotation(party, RotationConfig(script="q w(1.5) a"), registry)
        assert result.summary.total_damage >= 0


def test_star_seed_refreshes_for_wearer_e_and_partner_q(registry):
    party = team(109002, 112001, kibo=500370)
    party.slots[0].soulessence = SoulessenceBuildConfig(soulessence_id=10198)
    party.slots[1].kibo = party.slots[0].kibo.model_copy()
    result = run(registry, "e q a 2! e q 1! a", party)
    operations = [[item.op for item in step.active_hero_state.triggered_buffs if item.name == "星之种"]
                  for step in result.steps]
    assert operations == [["APPLY"] * 2, ["REFRESH"] * 2] + [[]] * 6
    after_q = result.steps[1]
    assert after_q.active_hero_state.stage3_live.elem_dmg_up == {Element.FIRE: pytest.approx(0.07)}
    assert after_q.kibo_state.stage3_live.elem_dmg_up == {Element.FIRE: pytest.approx(0.07)}
    assert all(item.name != "星之种" for item in result.steps[5].active_hero_state.carried_buffs)


def test_shield_conversion_and_katalu_shield_trigger_cub(registry):
    party = team(109002, 108005, 112001)
    party.slots[0].soulessence = SoulessenceBuildConfig(soulessence_id=10216)
    party.slots[1].soulessence = SoulessenceBuildConfig(soulessence_id=10170)
    result = run(registry, "2 z e", party)
    swap, heavy, skill = result.steps
    assert [(item.name, item.stat_channel, item.op) for item in swap.active_hero_state.triggered_buffs
            if item.name in ("耕种之时", "攀高的幼崽")] == [
        ("耕种之时", "shield", "APPLY"), ("攀高的幼崽", "atk", "APPLY"),
    ]
    cub, = [item for item in heavy.active_hero_state.triggered_buffs if item.name == "攀高的幼崽"]
    assert heavy.active_hero_state.states["shield"] == 1
    assert cub.op == "REFRESH" and cub.value == pytest.approx(0.10)
    assert any(item.name == "攀高的幼崽" for item in skill.active_hero_state.carried_buffs)
    off_field, = run(registry, "3", party).steps
    assert [item.name for item in off_field.active_hero_state.triggered_buffs] == ["耕种之时"]


@pytest.mark.parametrize(("factor", "cd_modifier", "hit_interval", "energy_bonus"), [
    (533805, -0.04, 3.84, 0),
    (533809, -0.14, 3.44, 0.11),
    (533042, -0.208, 3.168, 0),
])
def test_unique_kibo_and_team_auras_and_small_skill_cooldown(registry, factor, cd_modifier, hit_interval, energy_bonus):
    party = team(109002, 112001, kibo=500364)
    party.slots[0].kibo.factors = {1: 536020, 2: factor}
    party.slots[1].kibo = party.slots[0].kibo.model_copy(update={"factors": {1: 536020, 2: 533805}})
    actions = registry["actions"]
    pet = actions["kibos"]["500364"]
    only_first = actions["kibos"] | {"500364": {**pet, "small_skills": pet["small_skills"][:1]}}
    isolated = registry | {"actions": actions | {"kibos": only_first}}
    result = run(isolated, "w(6)", party, kibo_auto_skill_mode="AUTO_CD")
    step, = result.steps
    assert 115 not in step.active_hero_state.stage3_live.other
    assert step.active_hero_state.stage3_live.elem_dmg_up[Element.FIRE] == pytest.approx(0.05)
    assert step.kibo_state.stage3_live.other[115] == pytest.approx(cd_modifier)
    assert step.kibo_state.stage3_live.sp_get_up == pytest.approx(energy_bonus)
    first_skill_hits = [event.t for event in step.parallel_events_settled if event.action == "qs1"]
    first = 0.50 + 55 / 60
    assert first_skill_hits == pytest.approx([first, first + hit_interval])


def test_partner_conversion_reads_each_owners_stage2_hp(registry):
    party = team(109002, kibo=500364)
    party.slots[0].kibo.factors = {2: 533803}
    slot, = build_team(party, registry).slots
    step, = run(registry, "w(8)", party).steps
    healing = [item.value for item in step.active_hero_state.triggered_buffs if item.name == "元气满满"]
    assert healing == pytest.approx([slot.kibo_panel.live.max_hp * 0.04, slot.hero_panel.live.max_hp * 0.04])


def test_interval_selects_only_one_effect_and_replays_deterministically(registry):
    party = team(109002, kibo=500364)
    party.slots[0].kibo.factors = {2: 533802}
    config = RotationConfig(script="w(10.1) w(10) w(10)", kibo_auto_skill_mode="OFF")
    plan = preprocess_rotation(party, config, registry)
    result = simulate_rotation(party, config, registry)
    rng = Random(0)
    for planned, step in zip(plan.annotated_steps, result.steps):
        effect, = [item for item in step.active_hero_state.triggered_buffs
                   if item.name == "捣蛋鬼" and item.op != "EXPIRE"]
        channel, value = rng.choice([("def_", -480), ("atk", -260), ("all_elem_dmg_down", -0.10)])
        assert (effect.stat_channel, effect.value) == (channel, pytest.approx(value))
        assert planned.triggered_buffs == step.active_hero_state.triggered_buffs


@pytest.mark.parametrize(("factors", "event", "rate", "channels"), [
    ({2: 533824}, "on_cast", 3000, ["mastery", "cri_dmg"]),
    ({1: 536003}, "on_hit", 500, ["def_"]),
])
def test_factor_chance_rolls(factors, event, rate, channels, registry):
    party = team(109002, kibo=500364)
    party.slots[0].kibo.factors = factors
    timeline = _Timeline(party, RotationConfig(script=""), registry, build_team(party, registry), damage=True)
    rng = Random(0)
    for _ in range(30):
        timeline.transient.clear()
        timeline._event(event, _Context((1, True), "q"))
        source = f"dna:{next(iter(factors.values()))}"
        assert [item.stat_channel for item in timeline.transient if item.source.endswith(source)] == (
            channels if rng.randrange(10_000) < rate else []
        )


def test_max_triggers_counts_successes_separately_from_hits(registry):
    party = team(109002)
    timeline = _Timeline(party, RotationConfig(script=""), registry, build_team(party, registry), damage=True)
    trigger = TriggerSpec(id="limited", name="limited", source="fixture", event="on_hit",
                          condition={"every_hits": 2, "max_triggers": 1}, effects=[buff("limited", 1)])
    for _ in range(6):
        timeline._trigger(trigger, (1, False), _Context((1, False), "a1"))
    applied, = timeline.transient
    assert applied.op == "APPLY"


@pytest.mark.parametrize(("boss_factor", "boss_dmg", "boss_break_eff"), [
    (533811, 0.25, 0),
    (533804, 0, 0.52),
])
@pytest.mark.parametrize(("factor", "element", "timing_mode", "bonus"), [
    (536013, Element.ICE, "timed", 0.20),
    (536013, Element.ICE, "step", 0.20),
    (536019, Element.FIRE, "timed", 0.20),
    (536019, Element.FIRE, "step", 0),
])
def test_frozen_and_burning_target_conditions(
    factor, element, timing_mode, bonus, boss_factor, boss_dmg, boss_break_eff, registry,
):
    party = team(109002, kibo=500364)
    party.slots[0].kibo.factors = {1: factor, 2: boss_factor, 4: 531035}
    config = RotationConfig(script="", timing_mode=timing_mode, kibo_auto_skill_mode="OFF")
    static = build_team(party, registry)
    kibo, = static.slots
    panel = kibo.kibo_panel.live
    timeline = _Timeline(party, config, registry, static, damage=False)
    ctx = _Context((1, True), "q", element, count=1)
    before = timeline._combatant(ctx.unit, ctx, ()).stats
    assert before.dmg_up - panel.dmg_up == pytest.approx(boss_dmg)
    assert before.break_eff - panel.break_eff == pytest.approx(boss_break_eff)
    assert before.cri - panel.cri == pytest.approx(-0.017)
    timeline._secondary(ctx)
    assert timeline._combatant(ctx.unit, ctx, ()).stats.dmg_up - before.dmg_up == pytest.approx(bonus)
    timeline._advance(7)
    remaining = bonus if timing_mode == "step" else 0
    assert timeline._combatant(ctx.unit, ctx, ()).stats.dmg_up - before.dmg_up == pytest.approx(remaining)
    timeline.enemy.enemy_type = 2
    against_elite = timeline._combatant(ctx.unit, ctx, ()).stats
    assert against_elite.dmg_up - panel.dmg_up == pytest.approx(remaining)
    assert against_elite.break_eff == panel.break_eff


def test_combo_resets_on_interrupt_but_respects_preserve_combo_and_kibo_q(registry):
    xiaoyu = team(101010, kibo=500185)
    res = run(registry, "a a z a a w(0.5) a a e a a q a", xiaoyu)
    assert [step.action for step in res.steps] == [
        "a1", "a2", "z", "a1", "a2", "w(0.5)", "a1", "a2", "e", "a1", "a2", "q", "a3",
    ]
    peipei = team(101008)
    peipei_res = run(registry, "a a z* a", peipei)
    assert [step.action for step in peipei_res.steps] == ["a1", "a2", "z*", "a3"]


def test_xiaoyu_yuanjie_gauge_and_fan_open_special_heavy(registry):
    xiaoyu = registry["actions"]["heroes"]["101010"]
    assert xiaoyu["actions"]["a1"]["cancel_to"]["a"] == pytest.approx(20 / 60)
    bound = xiaoyu["state_actions"]["yujun_jieyuan"]
    assert [len(bound[name]["hits"]) for name in ("a1", "a2", "a3")] == [9, 12, 5]
    assert [bound["a1"]["cancel_to"]["a"], bound["a2"]["cancel_to"]["a"],
            bound["a3"]["cancel_to"]["z3"]] == pytest.approx([72 / 60, 75 / 60, 40 / 60])
    assert xiaoyu["actions"]["z3"]["cancel_to"]["a"] == pytest.approx(99 / 60)
    assert xiaoyu["actions"]["z3"]["cancel_to"]["a3"] == pytest.approx(60 / 60)
    assert "a1" not in xiaoyu["actions"]["z3"]["cancel_to"]
    assert bound["z3"]["cancel_to"]["a1"] == pytest.approx(60 / 60)
    assert bound["z3"]["cancel_to"]["a"] == pytest.approx(99 / 60)
    assert "a3" not in bound["z3"]["cancel_to"]
    assert [hit["launch_t"] for hit in bound["a3"]["hits"]] == pytest.approx([29 / 60] * 5)
    (light_consume,) = [hit for hit in xiaoyu["actions"]["e"]["hits"] if hit.get("mark_consume")]
    assert light_consume["t"] == pytest.approx(50 / 60)
    party = team(101010)
    res = run(registry, "z z z z a a a a w(.5)", party)
    assert [step.action for step in res.steps[:-1]] == ["z", "z", "z", "z", "a1", "a2", "a3", "z3"]
    assert [res.steps[i].active_hero_state.states.get("yuanjie", 0) for i in range(4)] == [30, 60, 90, 0]
    assert [res.steps[i].team_marks_after["wind"] for i in range(4)] == [0, 0, 0, 2]
    assert res.steps[3].active_hero_state.states == {"yujun_jieyuan": 1}
    assert any(b.name == "与君结缘" for b in res.steps[4].active_hero_state.carried_buffs)
    assert any(b.track == "overlimit" for b in res.steps[-1].step_settlement.breakdown)
    assert res.steps[-1].team_marks_after["wind"] == 1

    # r 先消耗已有印记，随后立刻恢复 2 枚风印记，保证后续两次强化特殊重击 z3 均能触发风超限
    ult = run(registry, "r a a a a a w(.5)", party)
    assert [step.action for step in ult.steps[:-1]] == ["r", "z3", "a1", "a2", "a3", "z3"]
    assert ult.steps[1].duration_reason == "z3.cancel_to.a1"
    assert ult.steps[1].time_range[1] - ult.steps[1].time_range[0] == pytest.approx(60 / 60)
    assert ult.steps[5].duration_reason == "z3.full"
    assert ult.steps[5].time_range[1] - ult.steps[5].time_range[0] == pytest.approx(99 / 60)
    assert ult.steps[0].team_marks_after["wind"] == 2
    assert ult.steps[2].team_marks_after["wind"] == 1
    assert ult.steps[-1].team_marks_after["wind"] == 0
    assert any(b.track == "overlimit" for b in ult.steps[2].step_settlement.breakdown)
    assert any(b.track == "overlimit" for b in ult.steps[-1].step_settlement.breakdown)
    assert "yujun_bound_heavy" not in ult.steps[2].active_hero_state.states

    # 起手增益在 271f 接续为完整的 10 秒结缘，第二轮末次 z3 仍在窗口内。
    hold_ult = run(registry, "r a z* a2 a3 a a a a a", party)
    assert [step.action for step in hold_ult.steps] == ["r", "z3", "a1", "a2", "a3", "z3", "a1", "a2", "a3", "z3"]
    assert hold_ult.steps[1].duration_reason == "z3.cancel_to.a1"
    assert hold_ult.steps[5].duration_reason == "z3.cancel_to.a1"
    assert hold_ult.steps[9].time_range[0] - (271 - 134) / 60 == pytest.approx(518 / 60)

    # 结缘态显式接非 a1 普攻（如 a2）回退至通用 99f 窗口；非结缘态 z3->a 路由指向常态 a3（60f）
    explicit_a2 = run(registry, "r a a2", party)
    assert [step.action for step in explicit_a2.steps] == ["r", "z3", "a2"]
    assert explicit_a2.steps[1].duration_reason == "z3.cancel_to.a"
    assert explicit_a2.steps[1].time_range[1] - explicit_a2.steps[1].time_range[0] == pytest.approx(99 / 60)
    z3_transitions = [t for t in xiaoyu["transitions"] if t["prev"] == "z3" and t["next"] == "a"]
    assert z3_transitions == [
        {"prev": "z3", "next": "a", "override_action": "a1", "prev_duration_override": None,
         "next_duration_override": None, "require_state": "yujun_jieyuan"},
        {"prev": "z3", "next": "a", "override_action": "a3", "prev_duration_override": None,
         "next_duration_override": None, "require_state": None},
    ]

    # 4 阶浮世梦中人：施放 r 时额外产 1 光印记并可被 r 消耗触发光超限
    g4_party = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 101010, "grade": 4}}]})
    g4_res = run(registry, "r", g4_party)
    assert any("light印记 +1" in e for e in g4_res.steps[0].events_log)
    assert any("light超限" in e for e in g4_res.steps[0].events_log)
    assert g4_res.steps[0].team_marks_after["wind"] == 2
