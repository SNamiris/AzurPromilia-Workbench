"""Check client-derived damage routes, mark handling and buff timing."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import simulate_rotation
from ap_workbench.engine.rotation.timeline import ENEMY, _Context, _Timeline
from ap_workbench.engine.stats.team import build_team


HERO = (1, False)


def _party(hero, grade=0, levels=None):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero, "grade": grade, "skill_levels": levels or {}}},
    ]})


def _config(script=""):
    return RotationConfig(script=script, crit_mode="non_crit", kibo_auto_skill_mode="OFF")


def _timeline(registry, hero, grade=0):
    party = _party(hero, grade)
    return _Timeline(party, _config(), registry, build_team(party, registry), damage=False)


def _effects(timeline, buff_id):
    return [active for active in timeline.buffs.values() if active.spec.id == buff_id]


def _hit_count(result, action):
    return sum(hit.track == "normal" and action in hit.tags
               for step in result.steps for hit in step.step_settlement.breakdown)


def test_falanta_r_consumes_two_of_the_same_color_and_applies_poise_buff(registry):
    party = _party(111001, levels={11100113: 11})
    dry = simulate_rotation(party, _config("r"), registry).steps[-1]
    wet = simulate_rotation(party, _config("e r"), registry).steps[-1]
    for step in (dry, wet):
        hits = [hit for hit in step.step_settlement.breakdown if hit.track == "normal" and "r" in hit.tags]
        atk = float(step.active_hero_state.stage3_live.atk)
        assert len(hits) == 8
        assert sum(float(hit.base_damage) / atk for hit in hits) == pytest.approx(22.2)
    assert dry.enemy_state.pursuit_stacks == 0
    assert wet.enemy_state.pursuit_stacks == 2
    assert wet.step_settlement.poise_damage > dry.step_settlement.poise_damage
    assert any(buff.id == "falanta-storm" and buff.value == pytest.approx(0.4)
               for buff in wet.active_hero_state.triggered_buffs)

    mixed = _timeline(registry, 111001)
    mixed.marks[Element.WIND] = 1
    mixed.marks[Element.THUNDER] = 1
    blueprint = registry["actions"]["heroes"]["111001"]["actions"]["r"]
    mixed._cast("r", HERO, blueprint, blueprint["full_duration"])
    mixed._advance(2)
    assert mixed.marks[Element.WIND] == mixed.marks[Element.THUNDER] == 1
    assert not _effects(mixed, "falanta-storm")


def test_falanta_mark_arms_on_hit_until_first_break(registry):
    timeline = _timeline(registry, 111001)
    blueprint = registry["actions"]["heroes"]["111001"]["actions"]["e"]
    timeline._cast("e", HERO, blueprint, blueprint["full_duration"])
    timeline._advance(0.1)
    assert timeline.marks[Element.WIND] == 1
    assert not _effects(timeline, "falanta-break-mark")
    timeline._advance(2)
    assert timeline.marks[Element.WIND] == 2
    timeline._advance(60)
    timeline._break(_Context(HERO, "a"))
    active, = _effects(timeline, "falanta-break-mark")
    assert active.targets == (ENEMY,)
    assert active.spec.value == pytest.approx(-0.15)
    assert active.until == pytest.approx(75)
    timeline._advance(76)
    timeline._break(_Context(HERO, "a"))
    assert not _effects(timeline, "falanta-break-mark")


def test_falanta_grade_one_pursuits_repeat_twice_and_cast_a_single_third_stage(registry):
    base = simulate_rotation(_party(111001), _config("z2 w(1)"), registry)
    assert _hit_count(base, "z") == 20
    upgraded = simulate_rotation(_party(111001, 1), _config("r a a a"), registry)
    assert [step.action for step in upgraded.steps[1:3]] == ["z2", "z2"]
    assert upgraded.steps[3].action == "a1"


def test_falanta_grade_six_resistance_layers_expire_separately(registry):
    timeline = _timeline(registry, 111001, 6)
    overlimit = _Context(HERO, "r", Element.WIND)
    timeline._event("on_overlimit", overlimit)
    timeline._advance(10)
    timeline._event("on_overlimit", overlimit)

    def wind_layers():
        return [active.stacks for active in timeline.buffs.values() if active.spec.stat_channel == "elem_dmg_down:2"]

    assert wind_layers() == [2]
    timeline._advance(21)
    assert wind_layers() == [1]
    timeline._advance(31)
    assert wind_layers() == []


@pytest.mark.parametrize("hero", [199001, 199002])
@pytest.mark.parametrize(("grade", "vulnerability", "r_multiplier"), [(0, 0.10, 1.0), (4, 0.20, 1.10), (6, 0.20, 1.25)])
def test_traveler_first_hit_resonance_copy_fallback_and_ultimate_grade(registry, hero, grade, vulnerability, r_multiplier):
    timeline = _timeline(registry, hero, grade)
    blueprints = registry["actions"]["heroes"][str(hero)]["actions"]
    timeline.last_mark = Element.FIRE
    timeline.marks[Element.FIRE] = 5
    timeline._cast("e", HERO, blueprints["e"], blueprints["e"]["full_duration"])
    timeline._advance(0.27)
    assert timeline.marks[Element.FIRE] == 5
    assert sum(timeline.marks.values()) == 6
    active, = _effects(timeline, "xinglinzhe-resonance")
    assert active.spec.value == pytest.approx(-vulnerability)
    base = _timeline(registry, hero)
    first_hit = blueprints["r"]["hits"][0]
    context = _Context(HERO, "r")
    assert timeline._mult(first_hit, context) == pytest.approx(base._mult(first_hit, context) * r_multiplier)


def test_nuonuo_three_charges_and_ultimate_consumption(registry):
    party = _party(199003)
    result = simulate_rotation(party, _config("z z* z2"), registry)
    assert _hit_count(result, "z") == 14
    dry = simulate_rotation(party, _config("r"), registry).steps[-1]
    wet = simulate_rotation(party, _config("e r"), registry).steps[-1]
    for step in (dry, wet):
        hits = [hit for hit in step.step_settlement.breakdown if hit.track == "normal" and "r" in hit.tags]
        assert len(hits) == 8
    assert wet.enemy_state.pursuit_stacks == 1
    assert dry.enemy_state.pursuit_stacks == 0
    assert wet.step_settlement.poise_damage > dry.step_settlement.poise_damage


def test_ainisi_derived_heavy_keeps_damage_separate_from_healing(registry):
    standalone = simulate_rotation(_party(112002), _config("a3 z2 w(1)"), registry)
    assert _hit_count(standalone, "a") == 7
    assert _hit_count(standalone, "z") == 14
    for grade, action in ((0, "z"), (2, "z3")):
        steps = simulate_rotation(_party(112002, grade), _config("e z w(1)"), registry).steps
        assert steps[1].action == action


@pytest.mark.parametrize(("grade", "bonus"), [(0, 0.15), (6, 0.30)])
def test_ainisi_ultimate_consumes_mark_and_buffs_at_frame_39(registry, grade, bonus):
    timeline = _timeline(registry, 112002, grade)
    timeline.marks[Element.LIGHT] = 1
    blueprint = registry["actions"]["heroes"]["112002"]["actions"]["r"]
    timeline._cast("r", HERO, blueprint, blueprint["full_duration"])
    timeline._advance(0.64)
    assert timeline.marks[Element.LIGHT] == 1
    assert not _effects(timeline, "ainisi-treatment")
    timeline._advance(0.66)
    assert timeline.marks[Element.LIGHT] == 0
    active, = _effects(timeline, "ainisi-treatment")
    assert active.spec.value == pytest.approx(bonus)
    assert active.until == pytest.approx(24.65)


def test_fengtang_whirlwind_and_heavy_buffs_match_client_frames(registry):
    blueprints = registry["actions"]["heroes"]["199008"]["actions"]
    timeline = _timeline(registry, 199008)
    timeline._cast("e", HERO, blueprints["e"], blueprints["e"]["full_duration"])
    timeline._advance(0.88)
    assert timeline.marks[Element.LIGHT] == 1
    assert not _effects(timeline, "fengtang-whirlwind-atk")
    timeline._advance(0.91)
    assert _effects(timeline, "fengtang-whirlwind-atk")
    timeline = _timeline(registry, 199008)
    timeline._cast("z", HERO, blueprints["z"], blueprints["z"]["full_duration"])
    timeline._advance(0.68)
    assert not timeline._state(HERO, "miaomiao_combo")
    timeline._advance(0.69)
    assert timeline._state(HERO, "miaomiao_combo")


@pytest.mark.parametrize(("casts", "frames", "ratio"), [
    (1, [26, 30, 35], 0.198),
    (2, [26, 30, 35, 39, 42, 45], 0.396),
    (3, [30, 39, 39, 41, 42, 42, 45, 45, 45, 48, 51, 51, 54, 57], 1.111),
])
def test_lanxiangzi_coffin_uses_the_client_hits_for_each_form(registry, casts, frames, ratio):
    party = _party(101014, levels={10101412: 2})
    heroes = registry["heroes"]
    skills = heroes["skills"]
    skill_id = "10101412"
    # Exercise each coffin form at fixed times without imposing E's base cooldown.
    isolated = registry | {"heroes": heroes | {"skills": skills | {
        skill_id: skills[skill_id] | {"cool_down_sec": 0},
    }}}
    result = simulate_rotation(party, _config("e " * casts + "w(3.1)"), isolated)
    wait = result.steps[-1]
    assert [event.t for event in wait.parallel_events_settled if event.action == "e" and event.dmg] == pytest.approx(
        [(5 + 180 + frame) / 60 for frame in frames],
    )
    hits = [hit for hit in wait.step_settlement.breakdown if hit.track == "normal" and "e" in hit.tags]
    attack = float(wait.active_hero_state.stage3_live.atk)
    assert sum(float(hit.base_damage) / attack for hit in hits) == pytest.approx(ratio)


def test_lanxiangzi_coffin_latches_form_and_counts_third_form_shocks(registry):
    timeline = _timeline(registry, 101014)
    blueprint = registry["actions"]["heroes"]["101014"]["actions"]["e"]
    timeline._cast("e", HERO, blueprint, blueprint["full_duration"])
    timeline._advance(3.1)
    # An upgrade between launch and contact changes the next round.
    timeline.states[HERO]["coffin_level"] = (3, 18.1)
    timeline._advance(4)
    assert [event.t for event in timeline.parallel if event.t > 3.1 and event.action == "e"] == pytest.approx(
        [(5 + 180 + frame) / 60 for frame in (26, 30, 35)],
    )
    timeline._advance(7)
    assert timeline.marks[Element.ICE] == 1
    timeline._advance(10)
    assert timeline.marks[Element.ICE] == 2

    timeline._advance(19.1)
    assert any(event.t == pytest.approx((5 + 1080 + 57) / 60) for event in timeline.parallel)


@pytest.mark.parametrize(("first", "second", "birth_frame"), [("e", "r", 5), ("r", "e", 65)])
def test_coffin_both_summons_share_one_clock_across_upgrades(registry, first, second, birth_frame):
    clock = _timeline(registry, 101014)
    actions = registry["actions"]["heroes"]["101014"]["actions"]
    clock._cast(first, HERO, actions[first], actions[first]["full_duration"])
    clock._advance(1.6)
    clock._cast(second, HERO, actions[second], actions[second]["full_duration"])
    clock._advance(3)
    assert clock.states[HERO]["coffin_level"] == pytest.approx((3, birth_frame / 60 + 21))
    rounds = [item for item in clock.queue if item.hit and item.hit.get("summon_tick")
              and item.hit.get("condition", {}).get("has_state") == "coffin_level"]
    assert sorted(item.t for item in rounds) == pytest.approx([birth_frame / 60 + i * 3 for i in range(1, 7)])
    beat = birth_frame / 60 + 3.6
    clock._advance(beat)
    assert clock._state(HERO, "coffin_attack_form") == 3
    assert [e.t for e in clock.parallel if e.action == "e" and e.t > beat - 0.6] == pytest.approx([beat - 0.1])
    clock._advance(24)
    assert not clock._state(HERO, "coffin_level")
    assert not any(item.hit and item.hit.get("summon_tick") for item in clock.queue)


def test_coffin_r_alone_uses_e_multiplier_without_an_extra_cast(registry):
    result = simulate_rotation(_party(101014), _config("r w(4)"), registry)
    wait = result.steps[-1]
    assert [e.t for e in wait.parallel_events_settled if e.action == "e" and e.dmg] == pytest.approx(
        [(65 + 180 + f) / 60 for f in (26, 30, 35, 39, 42, 45)]
    )
    assert not any(e.action == "e" for e in result.steps)
    assert not any(e.action == "e" for s in simulate_rotation(
        _party(101014), _config("r w(4)").model_copy(update={"timing_mode": "step"}), registry,
    ).steps for e in s.parallel_events_settled)


@pytest.mark.parametrize("action", ["a1", "a2", "a3", "a*"])
def test_lumi_volleys_share_a_clock_and_use_three_projectiles(registry, action):
    clock = _timeline(registry, 107001)
    actions = registry["actions"]["heroes"]["107001"]["actions"]
    clock._cast(action, HERO, actions[action], 0.2)
    clock._advance(0.2)
    clock._cast("a1", HERO, actions["a1"], 0.2)
    volley = sorted(item for item in clock.queue if item.hit and item.hit.get("summon_tick"))
    assert [item.t for item in volley] == pytest.approx([frame / 60 for frame in (24, 29, 34)])
    assert all(item.context.action == action and item.detached for item in volley)
    assert [item.hit["poise_mult"] for item in volley] == pytest.approx([0.1833] * 3)
    assert all(not item.hit.get("energy") for item in volley)
    for level in range(1, 13):
        clock.actors[HERO].skills[10700101] = level
        assert [clock._mult(item.hit, item.context) for item in volley] == pytest.approx(
            [(400 + (level - 1) * 40) / 10000] * 3
        )
    clock._advance(1.5)
    clock._cast("a2", HERO, actions["a2"], 0.2)
    assert sum(bool(item.hit and item.hit.get("summon_tick")) for item in clock.queue) == 3
