"""Client-backed checks for corrected hero attacks and grade effects."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.actions import _commands
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.team import build_team


UNIT = (1, False)


def _simulate(registry, hero, script, *, grade=0, marks=None, with_bench=False):
    slots = [{"hero": {"hero_id": hero, "grade": grade}}]
    if with_bench:
        slots.append({"hero": {"hero_id": 109002}})
    team = TeamBuildConfig(slots=slots)
    config = RotationConfig(script=script, kibo_auto_skill_mode="OFF", crit_mode="non_crit")
    timeline = _Timeline(team, config, registry, build_team(team, registry), damage=True)
    timeline.marks.update(marks or {})
    _, steps, _ = timeline.run(_commands(config, len(slots), None))
    return timeline, steps


def _active_buff(timeline, buff_id):
    return next(buff for buff in timeline.buffs.values() if buff.spec.id == buff_id)


def test_peipei_mixed_elements_and_grade_two_intro_derivation(registry):
    actor, steps = _simulate(registry, 101008, "e r", grade=0)
    elements = [tuple(tag for tag in hit.tags if tag in {"earth", "light"})
                for hit in steps[0].step_settlement.breakdown if hit.track == "normal"]
    assert elements == [(element,) for element in ("earth", "light", "earth", "light", "earth", "earth",
                                                   "light", "earth", "light", "light", "light")]
    assert "earth" in steps[1].step_settlement.breakdown[0].tags
    assert actor._state(UNIT, "yinyang")

    _, steps = _simulate(registry, 101008, "@2 1 w(.1) z", grade=2, with_bench=True)
    assert steps[-1].action == "z*"


def test_xifuliya_heavy_and_grade_four_bloom(registry):
    actor, (step,) = _simulate(registry, 107001, "z")
    lumi_frames = (46, 52, 58, 64, 70)
    assert len([h for h in step.step_settlement.breakdown if h.track == "normal"]) == 7
    assert [e.t for e in step.parallel_events_settled if e.action == "z" and e.dmg > 0] == pytest.approx(
        [frame / 60 for frame in (15, 28, *lumi_frames)],
    )
    assert step.time_range == pytest.approx((0, 70 / 60))
    lumi_hits = [h for h in actor._actor_blueprint(UNIT, "z")["hits"] if h["skill_ref"]["display_index"] == 5]
    assert [h["poise_mult"] for h in lumi_hits] == pytest.approx([0.1] * 5)
    actor.actors[UNIT].skills[10700101] = 2
    assert [actor._mult(h, _Context(UNIT, "z")) for h in lumi_hits] == pytest.approx([0.055] * 5)

    _, (heavy, normal, _) = _simulate(registry, 107001, "z a w(1)")
    assert heavy.time_range == pytest.approx((0, 38 / 60))
    assert [e.t for e in normal.parallel_events_settled if e.action == "z" and e.dmg > 0] == pytest.approx(
        [frame / 60 for frame in lumi_frames],
    )

    actor, (step,) = _simulate(registry, 107001, "r", grade=4, marks={Element.WIND: 2, Element.WOOD: 2})
    assert actor.marks[Element.WIND] == actor.marks[Element.WOOD] == 0
    assert step.events_log.count("wood印记 +1") == 1
    assert step.events_log.count("消耗 1 枚wood印记") == 1
    assert step.events_log.count("消耗 2 枚wood印记") == 1


def test_lili_grade_one_will_survives_the_ordinary_expiry(registry):
    for grade, expected in ((0, False), (1, True)):
        _, steps = _simulate(registry, 102001, "e w(25) a*", grade=grade)
        assert bool(steps[-1].step_settlement.normal_dmg) == expected


def test_hanyouyou_firework_conditions_use_live_state(registry):
    actor, steps = _simulate(registry, 101003, "e w(.25) z", grade=1)
    assert len([h for h in steps[-1].step_settlement.breakdown if h.track == "normal"]) == 6
    assert _active_buff(actor, "hanyouyou-firework-vulnerability").spec.value == pytest.approx(-.12)

    actor, _ = _simulate(registry, 101003, "e w(.25) r", grade=6)
    assert any(b.spec.stat_channel == "elem_dmg_up:1" and b.spec.value == pytest.approx(.16)
               for b in actor.buffs.values())


def test_pengpeng_grade_one_double_stacks_and_e_multiplier(registry):
    base, _ = _simulate(registry, 101007, "a4")
    grade_one, _ = _simulate(registry, 101007, "a4", grade=1)
    assert _active_buff(base, "pengpeng-chain-punch").stacks == 1
    assert _active_buff(grade_one, "pengpeng-chain-punch").stacks == 2
    hit = base._actor_blueprint(UNIT, "e")["hits"][2]
    ctx = _Context(UNIT, "e")
    assert grade_one._mult(hit, ctx) == pytest.approx(base._mult(hit, ctx) * 1.08)


def test_xiaoyu_consume_two_refund_one_and_grade_one_bond(registry):
    for grade, expected in ((0, 30), (1, 45)):
        actor, _ = _simulate(registry, 101010, "z", grade=grade)
        assert actor._state(UNIT, "yuanjie") == expected
    actor, (step,) = _simulate(registry, 101010, "z2", grade=6, marks={Element.WIND: 2})
    assert actor.marks[Element.WIND] == 1
    assert "消耗 2 枚wind印记" in step.events_log
    actor, _ = _simulate(registry, 101010, "@2 1", grade=2, with_bench=True)
    jade = _active_buff(actor, "tushanxiaoyu-jade")
    assert jade.stacks == 4 and jade.spec.value == pytest.approx(.12)


def test_ruby_grade_ultimate_frame_ammo_and_heat(registry):
    for grade, duration in ((0, 10), (2, 14), (4, 14)):
        actor, _ = _simulate(registry, 103002, "r", grade=grade, marks={Element.THUNDER: 1, Element.FIRE: 1})
        value, expires = actor.states[UNIT]["infinite_ammo"]
        assert value == 1
        assert expires == pytest.approx((3.15 if grade < 2 else 190 / 60) + duration)
        assert _active_buff(actor, "ruby-heat-cri").stacks == (9 if grade >= 4 else 6)
        if grade >= 2:
            assert _active_buff(actor, "ruby-r-attack").until == pytest.approx(33.1)

    _, steps = _simulate(registry, 103002, "e w(.15) a w(1)", grade=1, marks={Element.FIRE: 1})
    assert steps[-2].action == "a*"
    assert sum(len([h for h in step.step_settlement.breakdown if h.track == "normal" and "a" in h.tags])
               for step in steps[1:]) == 4


def test_ruby_twelve_shot_enhanced_normal_chain_and_reset(registry):
    _, steps = _simulate(registry, 103002, "r a*12", grade=0, marks={Element.FIRE: 1})
    a_steps = [step for step in steps if step.action == "a*"]
    assert len(a_steps) == 12
    a_hits = [h for step in a_steps for h in step.step_settlement.breakdown if h.track == "normal" and "a" in h.tags]
    assert len(a_hits) == 42
    assert a_steps[-1].time_range[1] - a_steps[0].time_range[0] == pytest.approx(5.6, abs=1e-4)
    # Shot 12 hits (80%) are 2x Shot 1..11 hits (40%) under constant buffs (within 1-pt integer rounding).
    assert abs(a_hits[-1].damage - a_hits[0].damage * 2) <= 1

    # Mid-chain E resets back to shot 1 for grade 0 and shot 12 cancels into E at 32f (0.5333s).
    _, steps = _simulate(registry, 103002, "r a*12 e a*12", grade=0, marks={Element.FIRE: 2})
    a_steps = [step for step in steps if step.action == "a*"]
    assert a_steps[11].time_range[1] - a_steps[0].time_range[0] == pytest.approx(311 / 60, abs=1e-4)
    all_a_hits = [h for step in steps for h in step.step_settlement.breakdown if h.track == "normal" and "a" in h.tags]
    assert len(all_a_hits) == 84

    # Grade 1 advances to shot 7 on mark consume and chains 7 -> 8 -> 9 -> 10 -> 11 -> 12 (24 hits).
    _, steps = _simulate(registry, 103002, "r a*6", grade=1, marks={Element.FIRE: 1})
    g1_hits = [h for step in steps[1:] for h in step.step_settlement.breakdown if h.track == "normal" and "a" in h.tags]
    assert len(g1_hits) == 24
    assert abs(g1_hits[-1].damage - g1_hits[0].damage * 2) <= 1

    _, steps = _simulate(registry, 103002, "e w(.15) a*6", grade=1, marks={Element.FIRE: 1})
    g1_e_hits = [h for step in steps[2:] for h in step.step_settlement.breakdown if h.track == "normal" and "a" in h.tags]
    assert len(g1_e_hits) == 24
    assert g1_e_hits[-1].base_damage == pytest.approx(g1_e_hits[0].base_damage * 2)


def test_moonlit_ritual_soulessence_cri_and_cri_dmg_mapping(registry):
    for grade, expected_cri, expected_cd in ((1, 0.10, 0.06), (5, 0.20, 0.12)):
        team = TeamBuildConfig(slots=[{
            "hero": {"hero_id": 103002, "grade": 0},
            "soulessence": {"soulessence_id": 10154, "level": 100, "grade": grade},
        }])
        config = RotationConfig(script="r a*5", kibo_auto_skill_mode="OFF", crit_mode="non_crit")
        timeline = _Timeline(team, config, registry, build_team(team, registry), damage=True)
        timeline.marks[Element.FIRE] = 1
        timeline.run(_commands(config, 1, None))
        cri_buff = _active_buff(timeline, f"slot:1:hero:soulessence:10154:{grade}:1:1")
        cd_buff = _active_buff(timeline, f"slot:1:hero:soulessence:10154:{grade}:2:1")
        assert cri_buff.spec.stat_channel == "cri"
        assert cri_buff.spec.value == pytest.approx(expected_cri)
        assert cd_buff.spec.stat_channel == "cri_dmg"
        assert cd_buff.spec.value == pytest.approx(expected_cd)
        assert cd_buff.stacks == 5
