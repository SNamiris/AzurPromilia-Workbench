"""Client frame and branch regressions for the audited character rules."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import _commands
from ap_workbench.engine.rotation.timeline import ENEMY, _Timeline
from ap_workbench.engine.stats.team import build_team


class _Trace(_Timeline):
    def __init__(self, party, config, registry):
        super().__init__(party, config, registry, build_team(party, registry), damage=True)
        self.hits = []
        self.applied = []
        self.consumed = []

    def _hit(self, hit, ctx):
        if not hit.get("heal") and (multiplier := self._mult(hit, ctx)):
            self.hits.append((ctx.action, self.t, multiplier))
        return super()._hit(hit, ctx)

    def _apply_buff(self, spec, owner, **kwargs):
        self.applied.append((spec.id, self.t, spec.value))
        super()._apply_buff(spec, owner, **kwargs)

    def _remove_marks(self, element, count):
        self.consumed.append((element, self.t, count))
        super()._remove_marks(element, count)


def _run(registry, hero_id, script, *, grade=0, marks=None, allies=()):
    party = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero_id, "grade": grade, "skill_levels": {hero_id * 100 + i: 11 for i in (1, 12, 13)}}},
        *({"hero": {"hero_id": ally}} for ally in allies),
    ]})
    config = RotationConfig(script=script, crit_mode="non_crit", kibo_auto_skill_mode="OFF")
    timeline = _Trace(party, config, registry)
    timeline.marks.update(marks or {})
    _, steps, _ = timeline.run(_commands(config, len(party.slots), None))
    return timeline, steps


def _damage(timeline, action):
    return [(t, mult) for name, t, mult in timeline.hits if name == action]


@pytest.mark.parametrize(("hero_id", "grade", "axis", "marks", "soulessence", "names"), [
    (101014, 2, "e r w(1)", {}, None, {"鼓起勇气", "百毒不侵", "深窟幽兰"}),
    (101014, 6, "e r w(1)", {}, None, {"鼓起勇气", "百毒不侵", "深窟幽兰"}),
    (108002, 0, "e w(1)", {}, None, {"洑流之源"}),
    (108002, 1, "e w(2) r w(1)", {Element.WATER: 1}, None, {"洑流之源", "祖灵啊，请回应我", "万灵的誓约"}),
    (107002, 6, "z r e w(1)", {Element.WOOD: 1}, None, {"森之祈愿", "育树之风", "树冠于风语中延展", "果实于岁月中酝酿"}),
    (199008, 0, "e w(2)", {}, 10200, {"未来之星"}),
])
def test_client_hero_only_buffs_reach_both_heroes_without_reaching_kibos(
    registry, hero_id, grade, axis, marks, soulessence, names,
):
    party = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero_id, "grade": grade}, "kibo": {"pet_id": 500042},
         "soulessence": {"soulessence_id": soulessence} if soulessence else None},
        {"hero": {"hero_id": 101008}, "kibo": {"pet_id": 500042}},
    ]})
    config = RotationConfig(script=axis, kibo_auto_skill_mode="OFF")
    timeline = _Trace(party, config, registry)
    timeline.marks.update(marks)
    timeline.run(_commands(config, len(party.slots), None))

    shared_buffs = [buff for buff in timeline.buffs.values() if buff.spec.name in names]
    assert {buff.spec.name for buff in shared_buffs} == names
    assert all(buff.targets == ((1, False), (2, False)) for buff in shared_buffs)


def test_misha_new_life_targets_heroes_while_thorns_reduces_defense_for_kibo(registry):
    party = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 107002, "skill_levels": {10700201: 11}},
         "soulessence": {"soulessence_id": 10146}},
        {"hero": {"hero_id": 101008}, "kibo": {"pet_id": 500042}},
    ]})
    config = RotationConfig(script="z 2! q w(2)", kibo_auto_skill_mode="OFF")
    timeline = _Trace(party, config, registry)
    timeline.mark_history.update(wood=0, wind=0)
    _, steps, _ = timeline.run(_commands(config, len(party.slots), None))

    buffs = {buff.spec.name: buff for buff in timeline.buffs.values()}
    assert buffs["新生"].targets == ((1, False), (2, False))
    assert buffs["荆棘"].targets == (ENEMY,)
    kibo_hits = [hit for step in steps for hit in step.step_settlement.breakdown if "q" in hit.tags]
    assert [hit.effective_def for hit in kibo_hits] == [800] * 3


def test_xiaoyu_bond_starts_on_cast_then_continues_from_frame_271(registry):
    trace, (ult,) = _run(registry, 101010, "r", grade=1, marks={Element.WIND: 3})
    times = [t for key, t, _ in trace.applied if key == "tushanxiaoyu-bond"]
    assert times == pytest.approx([0, (271 - 134) / 60])
    assert trace.states[1, False]["yujun_jieyuan"][1] == pytest.approx(10 + 137 / 60)
    assert [t for element, t, _ in trace.consumed if element == Element.WIND] == pytest.approx(
        [(frame - 134) / 60 for frame in (219, 225, 231)]
    )
    assert ult.team_marks_after["wind"] == 2


def test_chiyo_child_skills_use_parent_level_and_only_one_ghost_per_charge(registry):
    normal, _ = _run(registry, 104001, "a a a a a")
    assert sum(mult for _, _, mult in normal.hits) == pytest.approx(11.82)
    assert len(_damage(normal, "a3")) == 13
    charged, (heavy, third) = _run(registry, 104001, "z2 a", grade=2)
    assert heavy.team_marks_after["dark"] == 1
    assert heavy.active_hero_state.states["hellfire"] == 4
    assert third.action == "a3" and "hellfire" not in third.active_hero_state.states
    assert sum(mult for _, mult in _damage(charged, "z2")) == pytest.approx(10.6)
    assert sum(mult for _, mult in _damage(charged, "a3")) == pytest.approx(6.1 + 4 * 1.8)
    fast, (_, heavy, third) = _run(registry, 104001, "e z a", grade=2)
    assert heavy.action == "z_fast" and heavy.team_marks_after["dark"] == 2
    assert third.active_hero_state.states["hellfire"] == 2
    assert sum(mult for _, mult in _damage(fast, "a3")) == pytest.approx(6.1 + 4 * 2.7)


def test_chiyo_grade_six_refills_only_after_spending_remaining_fire(registry):
    trace, steps = _run(registry, 104001, "r a a a", grade=6)
    assert [step.action for step in steps] == ["r", "a3", "a4", "a5"]
    assert [step.active_hero_state.states["hellfire"] for step in steps] == [4, 6, 5, 6]
    assert "chiyo_refill" not in steps[1].active_hero_state.states
    assert sum(key == "chiyo-dark" for key, _, _ in trace.applied) == 6


def test_xiaer_skill_talent_and_ultimate_follow_elements(registry):
    trace, _ = _run(registry, 109002, "e z2 r")
    assert [(when, value) for key, when, value in trace.applied if key == "xiaer-pegasus"] == [
        (pytest.approx(70 / 60), pytest.approx(0.2))
    ]
    assert sum(mult for _, mult in _damage(trace, "r")) == pytest.approx(30.8)


def test_moyin_pursuit_uses_skill_damage_from_e_or_entry(registry):
    for axis in ("e a", "2! 1 a"):
        trace, steps = _run(registry, 109001, axis, allies=(109002,))
        assert steps[-1].action == "a*"
        assert [mult for _, mult in _damage(trace, "a*")] == pytest.approx([0.84] * 3)
        hits = [h for h in steps[-1].step_settlement.breakdown if h.track == "normal"]
        assert len(hits) == 3 and all("e" in h.tags and "a" not in h.tags for h in hits)


def test_ruby_seventh_shot_after_dry_entry_or_only_early_thunder_consumption(registry):
    for axis, marks in (("2! 1 a", {}), ("r a", {Element.THUNDER: 1})):
        _, steps = _run(registry, 103002, axis, grade=1, allies=(109002,), marks=marks)
        assert steps[-1].action == "a*"
        assert steps[-1].active_hero_state.states["ruby_shot_8"] == 1
        crit = [b for b in steps[-1].active_hero_state.carried_buffs if b.name == "火焰在黎明前低语"]
        assert len(crit) == 1 and crit[0].value == pytest.approx(0.2)


def test_falanta_pursuit_stacks_follow_new_active_hero(registry):
    _, steps = _run(registry, 111001, "e a 2 a", grade=1, allies=(109002,))
    flight, = [b for b in steps[-1].active_hero_state.carried_buffs if b.name == "扬翼"]
    assert flight.stacks == 3 and flight.value == pytest.approx(0.08)


def test_full_coffin_can_still_grant_courage_once_per_upgrade(registry):
    trace, (skill, burst, attack) = _run(registry, 101014, "e r a4")
    assert [s.active_hero_state.states["coffin_level"] for s in (skill, burst, attack)] == [1, 3, 3]
    assert [t for key, t, _ in trace.applied if key == "lanxiangzi-courage"] == pytest.approx([
        5 / 60, burst.time_range[0] + 65 / 60, attack.time_range[0] + 28 / 60,
    ])


def test_luluka_grade_one_long_summon_scales_with_skill(registry):
    trace, _ = _run(registry, 108002, "e w(24)", grade=1)
    assert [mult for _, mult in _damage(trace, "e")] == pytest.approx([0.08] * 80)


def test_misha_fast_heavy_is_spent_once_and_applies_thorns_on_the_real_hit(registry):
    trace, (_, swift, normal) = _run(registry, 107002, "r z z", grade=2)
    assert (swift.action, normal.action) == ("z_fast", "z")
    for step, frames in ((swift, 65), (normal, 96)):
        start, end = step.time_range
        assert end - start == pytest.approx(frames / 60)
        assert len(_damage(trace, step.action)) == 7
    thorns = [t for label, t, _ in trace.applied if label == "misha-thorns"]
    assert thorns == pytest.approx([swift.time_range[0] + 32 / 60, normal.time_range[0] + 63 / 60])


def test_abi_ultimate_finisher_has_damage_in_both_branches_and_consumes_one_attribute(registry):
    dry, _ = _run(registry, 107003, "r")
    marked, _ = _run(registry, 107003, "r", marks={Element.WATER: 1, Element.WOOD: 2})
    for trace in (dry, marked):
        hits = _damage(trace, "r")
        assert [value for _, value in hits] == pytest.approx([1.4] * 11 + [8])
        assert hits[-1][0] == pytest.approx(76 / 60)
    assert marked.marks[Element.WOOD] == 2
    assert [element for element, _, _ in marked.consumed] == [Element.WATER]
    assert not dry.consumed
    for trace in (dry, marked):
        [(when, value)] = [(t, v) for key, t, v in trace.applied if key == "abi-dragon-breath-vulnerability"]
        assert (when, value) == pytest.approx((76 / 60, -0.30))


def test_abi_third_heavy_requires_a_same_element_pair(registry):
    split, _ = _run(registry, 107003, "a3 z", marks={Element.WATER: 1, Element.WOOD: 1})
    paired, (_, heavy) = _run(registry, 107003, "a3 z", marks={Element.WATER: 1, Element.WOOD: 2})
    assert not split.consumed
    assert paired.consumed == [(Element.WOOD, pytest.approx(heavy.time_range[0] + 207 / 60), 2)]
    assert [rate for _, rate in _damage(paired, "z3")][-4:] == pytest.approx([1.6] * 4)


def test_telala_ultimate_separates_its_two_consumes(registry):
    trace, _ = _run(registry, 108001, "r w(.5)", marks={Element.FIRE: 1, Element.WIND: 1})
    assert [value for _, value in _damage(trace, "r")] == pytest.approx([1] + [0.4] * 8)
    assert trace.consumed == [(Element.FIRE, pytest.approx(8 / 60), 1), (Element.WIND, pytest.approx(38 / 60), 1)]


def test_telala_spin_deals_damage_while_healing_and_penetrates_on_ending_jabs(registry):
    trace, (_, spin) = _run(registry, 108001, "e z", grade=4)
    values = [value for _, value in _damage(trace, "z2")]
    assert values == pytest.approx([0.4] * 12 + [1.2] + [0.4] * 3)
    penetrations = [t for key, t, _ in trace.applied if key == "telala-spin-finisher-penetration"]
    assert penetrations == pytest.approx([spin.time_range[0] + frame / 60 for frame in (159, 163, 167)])


def test_luluka_grade_one_spirit_adds_40_ticks_and_grade_four_has_a_direct_heavy_window(registry):
    for grade, hits in ((0, 40), (1, 80)):
        trace, _ = _run(registry, 108002, "e w(21)", grade=grade)
        assert len(_damage(trace, "e")) == hits
    _, (_, heavy) = _run(registry, 108002, "r z", grade=4)
    assert heavy.action == "z2"
    _, expired = _run(registry, 108002, "r w(4) z", grade=4)
    assert expired[-1].action == "z"


@pytest.mark.parametrize(("script", "grade", "action", "launch"), [
    ("r z", 4, "z2", 10 / 60),
    ("e z w(1)", 0, "z_fast", 116 / 60),
])
def test_luluka_third_stage_late_wave_defaults_to_hit(registry, script, grade, action, launch):
    trace, (_, heavy, *_) = _run(registry, 108002, script, grade=grade)
    assert heavy.action == action
    hits = _damage(trace, action)
    assert [value for _, value in hits] == pytest.approx([0.5] * 4 + [1.6] + [0.3] * 4)
    start = heavy.time_range[0]
    assert hits[4][0] == pytest.approx(start + launch + 0.46)
    assert trace.marks[Element.WATER] == 1
    assert trace.mark_history["water"] == pytest.approx(hits[4][0])
    flow = [(t, value) for key, t, value in trace.applied if key == "luluka-flow"]
    assert flow == [(pytest.approx(t), pytest.approx(-0.2)) for t, _ in hits[5:]]


@pytest.mark.parametrize("grade", [3, 4])
def test_xiaer_grade_four_recovery_triggers_at_release_with_ten_second_interval(registry, grade):
    trace, (first, _, _, third) = _run(registry, 109002, "z2 z2 w(10) z2", grade=grade)
    for effect, amount in (("xiaer-release-energy", 3), ("xiaer-release-cd", 1)):
        recovery = [(t, value) for key, t, value in trace.applied if key == effect]
        expected = [(pytest.approx(step.time_range[0] + 1.5), amount) for step in (first, third)]
        assert recovery == (expected if grade == 4 else [])


def test_midi_routes_a_single_fast_charge_and_keeps_arrow_counts_mutually_exclusive(registry):
    ordinary, _ = _run(registry, 108003, "z*", grade=4)
    charged, _ = _run(registry, 108003, "e z*", grade=4)
    fast, steps = _run(registry, 108003, "r z z*", grade=4)
    assert len(_damage(ordinary, "z*")) == 13
    assert len(_damage(charged, "z*")) == 39
    assert (steps[1].action, steps[2].action) == ("z_fast", "z*")
    assert _damage(fast, "z_fast")[0][0] == pytest.approx(steps[1].time_range[0] + 17 / 60)
    assert _damage(fast, "z*")[0][0] == pytest.approx(steps[2].time_range[0] + 55 / 60)
    assert fast._state((1, False), "midi_energy_restore") == 6


@pytest.mark.parametrize(("grade", "vulnerability"), [(0, -0.1), (6, -0.2)])
def test_katalu_debuff_follows_successful_consume_and_attack_conversion_tracks_the_active_hero(registry, grade,
                                                                                                vulnerability):
    trace, (_, skill, *_) = _run(registry, 108005, "r e 2! 3! a", grade=grade, allies=(109002, 101014))
    assert [(t, value) for key, t, value in trace.applied if key == "katalu-charge"] == [
        (pytest.approx(skill.time_range[0] + 86 / 60), pytest.approx(vulnerability)),
    ]
    active = [buff for buff in trace.buffs.values() if buff.spec.id == "katalu-indomitable"]
    assert len(active) == 1 and active[0].spec.target_scope == "active_hero"
    assert trace._targets(active[0].spec, active[0].owner) == ((3, False),)


def test_moyin_grade_six_radiance_begins_before_the_hit_and_clears_after_ultimate_damage(registry):
    trace, (_, followup, _) = _run(registry, 109001, "e a r", grade=6)
    assert [(t, value) for key, t, value in trace.applied if key == "moyin-radiance-mastery"] == [
        (pytest.approx(followup.time_range[0] + 10 / 60), pytest.approx(0.1)),
    ]
    assert not any(active.spec.id == "moyin-radiance-mastery" for active in trace.buffs.values())
