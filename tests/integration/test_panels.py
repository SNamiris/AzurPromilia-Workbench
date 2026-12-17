"""Static build and panel regressions."""

from collections import Counter

import pytest
import yaml
from pydantic import ValidationError

from ap_workbench.domain.common import Element, Profession
from ap_workbench.domain.team import (
    CustomModifier, EquipLoadoutConfig, EquipPieceConfig, GlobalBonusConfig, HeroBuildConfig,
    KiboBuildConfig, PartySlotConfig, SoulessenceBuildConfig, TeamBuildConfig,
)
from ap_workbench.engine.stats.equip import build_equip
from ap_workbench.engine.stats.hero import build_hero, get_skill_info, list_heroes
from ap_workbench.engine.stats.kibo import build_kibo, calc_crown_aptitude
from ap_workbench.engine.stats.soulessence import build_soulessence
from ap_workbench.engine.stats.team import build_team, compare_factors
from ap_workbench.paths import builtin_presets_dir
from ap_workbench.precision import bankers_round, bp_to_f32, f32, f32_add, f32_mul, f32_sub, trunc_zero


def preset(name):
    return TeamBuildConfig.model_validate(yaml.safe_load(
        (builtin_presets_dir() / "teams" / f"{name}.yaml").read_text(encoding="utf-8"),
    ))


def team(hero_id, **kwargs):
    return TeamBuildConfig(slots=[PartySlotConfig(hero=HeroBuildConfig(hero_id=hero_id, favorability=10),
                                                **kwargs)])


def main_stats(values):
    return values.atk, values.def_, values.max_hp, values.mastery


@pytest.mark.parametrize(("hero_id", "white", "total", "break_value"), [
    (101003, (979, 267, 5324, 682), (997, 267, 5434, 682), 375),
    (109001, (1175, 278, 6160, 898), (1193, 278, 6270, 898), 375),
    (101008, (1332, 275, 6065, 200), (1350, 275, 6175, 200), 560),
])
def test_naked_hero_panels(registry, hero_id, white, total, break_value):
    snapshot = build_team(team(hero_id), registry).slots[0]
    assert main_stats(snapshot.stage1) == white
    assert main_stats(snapshot.hero_panel.ui_white) == white
    assert main_stats(snapshot.hero_panel.ui_total) == total
    assert snapshot.stage1.break_value == f32(break_value)


def test_character_lookup_growth_and_skill_rows(registry):
    assert len(list_heroes(registry)) == 24
    result = build_hero(HeroBuildConfig(hero_id="寒悠悠", rank=1, rank_star_gifts=[2]), registry)
    assert result.stage1.atk == 635
    assert result.stage1.def_ == 150
    assert sum(result.skill_bonuses.values()) == 0
    maxed = build_hero(HeroBuildConfig(hero_id="寒悠悠"), registry)
    assert set(maxed.skill_bonuses.values()) == {10}
    assert set(maxed.skill_levels.values()) == {11}
    skill = get_skill_info("寒悠悠", 10100301, 11, registry)
    assert skill["name"] == "鸢回影"
    assert skill["element"] == Element.FIRE
    assert skill["display_multipliers"]
    assert skill["parameters"]
    traveler = build_hero(HeroBuildConfig(hero_id="星临者(女)", favorability=10), registry)
    assert not traveler.out_modifiers.contributions and traveler.warnings
    with pytest.raises(ValueError, match="没有技能"):
        get_skill_info("寒悠悠", 10800212, 11, registry)


def test_grade_three_and_five_math_white_display_green(registry):
    config = preset("han_youyou_pdf_case4")
    normal = build_team(config, registry).slots[0]
    config.slots[0].hero.grade = 3
    third = build_team(config, registry).slots[0]
    assert third.stage1.atk == f32(1623)
    assert third.stage1.display_green_flat == {"atk": f32(40)}
    assert third.stage1.display_green_contributions[0].source == "hero:101003:grade:3"
    assert third.hero_modifiers.out_pct.per_atk == f32(0.528)
    assert third.hero_panel.live.atk == f32_add(f32_mul(1623, f32(1.528)), 18)
    assert round(float(f32_sub(third.hero_panel.live.atk, normal.hero_panel.live.atk)), 2) == 61.12
    assert third.hero_panel.ui_white.atk == 1583
    assert third.hero_panel.ui_green.atk == 915
    assert third.hero_panel.ui_total.sp_get_up == 400
    config.slots[0].hero.grade = 5
    fifth = build_team(config, registry).slots[0]
    assert fifth.hero_panel.ui_white.def_ == normal.hero_panel.ui_white.def_
    assert fifth.hero_panel.ui_green.def_ == 50
    assert fifth.hero_panel.ui_green.max_hp == normal.hero_panel.ui_green.max_hp + 600
    assert any(t.event == "on_cast" and t.name == "齿轮旋转" for t in fifth.hero.triggers)


def test_case4_han_youyou_two_stage_and_fire_f32(registry):
    config = preset("han_youyou_pdf_case4")
    no_partner = build_team(config, registry).slots[0]
    assert no_partner.stage1.atk == f32(1583)
    assert no_partner.hero_panel.live.atk == f32(2436.824)
    assert (no_partner.hero_panel.ui_total.atk, no_partner.hero_panel.ui_white.atk,
            no_partner.hero_panel.ui_green.atk) == (2437, 1583, 854)
    assert f32_mul(no_partner.hero_panel.live.atk, f32(1.025)) == f32(2497.7446)
    config.slots[0].kibo = KiboBuildConfig(pet_id=500001)
    with_partner = build_team(config, registry).slots[0]
    assert with_partner.hero_panel.live.atk == f32(2536.824)
    assert with_partner.hero_panel.ui_total.atk == 2537
    assert f32_mul(with_partner.hero_panel.live.atk, f32(1.025)) == f32(2600.2446)


def test_case5a_luluka_continuous_hp_conversion(registry):
    config = team(108002, soulessence=SoulessenceBuildConfig(soulessence_id=10240),
                  equips=EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1460111, quality=1,
                                                                   level=15, skill_entries={})]),
                  kibo=KiboBuildConfig(pet_id=500001))
    result = build_team(config, registry)
    slot = result.slots[0]
    assert slot.equips.pieces[0]["main_attrs"] == {2005: 2520}
    assert slot.stage1.max_hp == f32(10067)
    assert slot.hero_panel.live.max_hp == f32(15966.094727)
    assert slot.hero_panel.ui_total.max_hp == 15966
    conversion, = result.conversions
    assert conversion.source_stage == "stage2_live"
    assert conversion.slope == f32(0.00000625)
    ratio = min(conversion.cap, f32_add(conversion.base_offset,
                                       f32_mul(slot.hero_panel.live.max_hp, conversion.slope)))
    assert ratio == f32(0.19978809)


@pytest.mark.parametrize(("in_party", "stage1_mastery", "live", "ui", "ui_white", "ui_green"), [
    (True, 890.8330, 1490.8330, 1491, 336, 1155),
    (False, 336.43298, 1272.4330, 1272, 336, 936),
])
def test_case5b_float_butterfly(registry, in_party, stage1_mastery, live, ui, ui_white, ui_green):
    config = team("西芙莉雅", kibo=KiboBuildConfig(pet_id="浮蝶", starsoul_stage=6, in_party=in_party,
                                                   potentials={"mastery": "SSS"}, factors={2: 533069, 3: 533099}))
    snapshot = build_team(config, registry)
    slot = snapshot.slots[0]
    assert slot.kibo.stage1.mastery == f32(stage1_mastery)
    assert slot.kibo_panel.live.mastery == f32(live)
    assert slot.kibo_panel.ui_total.mastery == ui
    assert slot.kibo_panel.ui_white.mastery == ui_white
    assert slot.kibo_panel.ui_green.mastery == ui_green
    if in_party:
        pollen, = snapshot.conversions
        assert pollen.source_owner == "kibo" and pollen.target_stage == "stage3_pct"
        ratio = min(pollen.cap, f32_add(pollen.base_offset, f32_mul(slot.kibo_panel.live.mastery, pollen.slope)))
        assert round(float(ratio) * 100, 4) == 20.8845
    else:
        assert not snapshot.conversions


def test_kibo_white_attack_uses_client_half_up_rounding(registry):
    config = team(109002, kibo=KiboBuildConfig(pet_id=500091, level=53, potentials={"atk": "F"}))
    slot = build_team(config, registry).slots[0]
    panel = slot.kibo_panel
    assert slot.kibo.stage1.atk == f32(214.5)
    assert panel.ui_white.atk == 215
    assert panel.ui_green.atk == panel.ui_total.atk - 215


def test_swift_wolf_growth_and_stage_selection(registry):
    d = KiboBuildConfig(pet_id="迅狼", starsoul_stage=6)
    built = build_kibo(d, registry)
    assert (built.stage1.atk, built.stage1.def_, built.stage1.cri, built.stage1.break_value) == (
        f32(717.2000), f32(87.9984), bp_to_f32(3919), f32(185),
    )
    assert trunc_zero(built.stage1.max_hp) == 4967
    assert (built.out_modifiers.out_flat.extra_atk, built.out_modifiers.out_flat.extra_def,
            built.out_modifiers.out_flat.extra_max_hp, built.out_modifiers.out_flat.cri) == (
        f32(450), f32(338), f32(13500), bp_to_f32(3375),
    )
    d_panel = build_team(team(101003, kibo=d.model_copy(update={"in_party": False})), registry).slots[0].kibo_panel
    assert (d_panel.live.atk, d_panel.live.def_, d_panel.ui_total.max_hp, d_panel.ui_total.cri, d_panel.live.break_value) == (
        f32(1167.2000), f32(425.9984), 18467, 7294, f32(185),
    )
    assert (d_panel.ui_white.atk, d_panel.ui_white.def_, d_panel.ui_white.max_hp, d_panel.ui_white.cri, d_panel.ui_white.break_value) == (
        717, 88, 4968, 3919, 160,
    )
    assert (d_panel.ui_green.atk, d_panel.ui_green.def_, d_panel.ui_green.max_hp, d_panel.ui_green.cri, d_panel.ui_green.break_value) == (
        450, 338, 13499, 3375, 25,
    )
    sss = dict.fromkeys(("atk", "def_", "max_hp", "break_value", "mastery"), "SSS")
    active = build_team(team(101003, kibo=d.model_copy(update={"potentials": sss})), registry).slots[0]
    preview = build_team(team(101003, kibo=d.model_copy(update={"potentials": sss, "in_party": False})), registry).slots[0]
    assert (preview.kibo_panel.live.atk, preview.kibo_panel.ui_total.max_hp,
            active.kibo_panel.live.break_value, preview.kibo_panel.live.break_value) == (f32(1633.38), 21696, f32(305.25), f32(289))
    assert round(float(preview.kibo_panel.live.def_), 4) == 483.1974
    assert (preview.kibo_panel.ui_total.atk, preview.kibo_panel.ui_total.def_, active.kibo_panel.ui_total.break_value) == (1633, 483, 305)
    assert (active.kibo_panel.ui_white.break_value, active.kibo_panel.ui_green.break_value) == (264, 41)
    early = build_kibo(d.model_copy(update={"starsoul_stage": 1}), registry)
    assert early.out_modifiers.out_flat.extra_atk < built.out_modifiers.out_flat.extra_atk


def test_kibo_starsoul_is_stage2_green_and_unscaled_by_percent_factors(registry):
    # Matches client PetStarSoulAttrProvider + PetGeneAttrProvider: 2001/2003/2005 are
    # Stage 2 green extras and are not multiplied by 1001/1003/1005 percent factors.
    butterfly = KiboBuildConfig(
        pet_id=500185, level=64, starsoul_stage=1, in_party=False,
        potentials={"atk": "C", "def_": "SSS", "max_hp": "C", "mastery": "C", "break_value": "D", "cri": "C"},
        factors={2: 533090, 3: 533052, 5: 533054, 6: 533079},  # +6.6% ATK, +2.3% MAXHP
    )
    slot = build_team(team(101003, kibo=butterfly), registry).slots[0]
    panel = slot.kibo_panel
    assert (panel.ui_white.atk, panel.ui_white.def_, panel.ui_white.max_hp) == (331, 447, 7883)
    assert (panel.ui_total.atk, panel.ui_total.def_, panel.ui_total.max_hp) == (378, 468, 8863)
    assert (panel.ui_green.atk, panel.ui_green.def_, panel.ui_green.max_hp) == (47, 21, 980)
    assert any(item.source == "kibo:500185:starsoul:1" and item.attr_id == 2005 and item.value == f32(800)
               for item in slot.kibo.out_modifiers.contributions)


@pytest.mark.parametrize(("favor", "values"), [(1, (89, 24, 489)), (10, (179, 48, 978))])
def test_naked_hero_bond_survives_factor_toggle(registry, favor, values):
    config = team(101003, kibo=KiboBuildConfig(pet_id=500001, favorability=favor))
    snapshot = build_team(config, registry).slots[0]
    assert tuple(snapshot.inherited_ui.values()) == values
    assert main_stats(snapshot.hero_pre_kibo.ui_total) == (997, 267, 5434, 682)
    assert main_stats(snapshot.hero_panel.ui_total) == (997 + 10*favor, 267 + 2*favor, 5434 + 40*favor, 682 + 5*favor)


def test_swift_wolf_inheritance_and_factors_stay_separate(registry):
    config = preset("swift_wolf_bond_case")
    report = compare_factors(config, registry)
    active, stripped = report.enabled.slots[0], report.disabled.slots[0]
    assert main_stats(active.hero_pre_kibo.live) == (f32(2436.824), 419, 8854, 682)
    assert tuple(active.inherited_ui.values()) == (438, 75, 1593)
    assert active.inherited_live["atk"] == f32_mul(f32(2436.824), bp_to_f32(1800))
    assert active.inherited_live == stripped.inherited_live
    assert active.hero_panel == stripped.hero_panel
    assert active.kibo_panel.live.atk == f32_add(
        f32_add(f32_mul(active.kibo.stage1.atk, f32(1.1)), active.kibo.out_modifiers.out_flat.extra_atk),
        active.inherited_live["atk"],
    )
    assert active.kibo_panel.ui_total.atk == 1677
    assert (active.kibo_panel.ui_white.atk, active.kibo_panel.ui_green.atk) == (717, 960)
    assert stripped.kibo_panel.ui_total.atk == 1605
    assert (stripped.kibo_panel.ui_white.atk, stripped.kibo_panel.ui_green.atk) == (717, 888)
    assert set(active.kibo.factors) == {1, 2}
    assert not stripped.kibo.factors
    assert all(not trigger.source.startswith("dna:") for trigger in stripped.kibo.triggers)
    assert [trigger.name for trigger in report.added_triggers] == ["凌厉·优良"]
    assert active.kibo_panel.ui_total.atk == bankers_round(
        f32_add(f32_add(f32_mul(active.kibo.stage1.atk, f32(1.1)), 450), 438),
    )


@pytest.mark.parametrize(("quality", "atk_bp", "fire_bp"), [
    (1, 2400, 2880), (2, 2550, 3060), (3, 2700, 3240), (4, 2850, 3420), (5, 3000, 3600),
])
def test_wild_sun_quality_on_multiple_elements(registry, quality, atk_bp, fire_bp):
    gear = EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id="旷野烈阳", level=15, quality=quality,
                                                      skill_entries={})])
    out = build_equip(gear, registry)
    assert out.pieces[0]["main_attrs"] == {1001: atk_bp, 52: fire_bp}
    assert out.out_modifiers.out_pct.per_atk == bp_to_f32(atk_bp)
    assert out.out_modifiers.out_flat.elem_dmg_up[Element.FIRE] == bp_to_f32(fire_bp)
    fire = build_team(team(101003, equips=gear), registry).slots[0]
    water = build_team(team(108002, equips=gear), registry).slots[0]
    assert fire.equips == water.equips == out


def test_gear_entry_aggregation_and_set_count(registry):
    gear = EquipLoadoutConfig(pieces=[
        EquipPieceConfig(equip_id=1468111, level=15, skill_entries={}),
        *[EquipPieceConfig(equip_id=i, skill_entries={1001: 5} if n < 2 else {})
          for n, i in enumerate((1467311, 1467411, 1467511, 1467711))],
    ])
    out = build_equip(gear, registry)
    assert out.entries[1001]["level"] == 10
    assert out.out_modifiers.out_flat.extra_atk == 390
    stack = next(t for t in out.triggers if t.name == "累势")
    buff, = stack.effects
    assert stack.event == "on_hit" and buff.max_stacks == 10 and buff.duration_sec == 15
    assert buff.value == f32(0.012)
    assert out.sets[11] == {"name": "行旅磨锋", "count": 4, "two_piece": True, "four_piece": True}
    assert out.out_modifiers.out_pct.per_atk >= f32(0.10)
    config = TeamBuildConfig(slots=[
        PartySlotConfig(hero=HeroBuildConfig(hero_id=101003), equips=gear),
        PartySlotConfig(hero=HeroBuildConfig(hero_id=108002), equips=gear),
    ])
    snap = build_team(config, registry)
    assert snap.team_unique_conflicts == {"set_11_all_elem": [1, 2]}
    assert snap.warnings == ["行旅磨锋 在位置 [1, 2] 重复，战斗中沿用同源唯一规则"]
    assert sum(t.name == "行旅磨锋" for t in snap.triggers) == 2


def test_equipment_slots_thresholds_and_tagged_stats(registry):
    level = EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1020111, level=6)])
    with pytest.raises(ValueError, match="上限"):
        build_equip(level, registry)
    with pytest.raises(ValueError, match="部位"):
        build_equip(EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1469611, slot=2)]), registry)
    with pytest.raises(ValueError, match="重复"):
        build_equip(EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1469611)] * 2), registry)
    out = build_equip(EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1469611, star=2)]), registry)
    assert out.entries[1009]["level"] == 3 and out.entries[1022]["level"] == 1
    gear = EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1469611, skill_entries={1014: 99})])
    out = build_equip(gear, registry)
    assert out.warnings and out.entries[1014]["level"] == 10
    assert out.out_modifiers.tagged_modifiers == {"a": {21: bp_to_f32(2200)}, "z": {21: bp_to_f32(2200)}}
    assert out.out_modifiers.out_flat.dmg_up == 0


def test_soulessence_scale_curves_and_profession_gate(registry):
    def soul(level, grade=1, profession=Profession.BREAKER):
        return build_soulessence(SoulessenceBuildConfig(soulessence_id=10238, level=level, grade=grade),
                                profession, registry)
    levels = [soul(i) for i in range(49, 52)]
    assert [r.stage1.atk for r in levels] == [330, 335, 341]
    assert [r.out_modifiers.out_flat.break_value for r in levels] == [91, 98, 98]
    first, fifth = soul(100), soul(100, 5)
    assert first.passive_parameters["skill_level"] == 1 and fifth.passive_parameters["skill_level"] == 5
    assert first.triggers[0].event == "on_break"
    assert fifth.triggers[0].effects[0].value == f32_mul(first.triggers[0].effects[0].value, 2)
    wrong = soul(100, 5, Profession.AMPLIFIER)
    assert wrong.stage1 == fifth.stage1 and wrong.out_modifiers == fifth.out_modifiers
    assert not wrong.passive_active and not wrong.triggers and wrong.warnings


@pytest.mark.parametrize(("factors", "reason"), [
    ({1: 533818}, "类型"),
    ({2: 532050}, "类型"),
    ({2: 533818, 3: 533818}, "相同因子"),
    ({2: 533801, 3: "捣蛋鬼"}, "最多只能装配一个闪光因子"),
])
def test_factor_slots_validate(registry, factors, reason):
    with pytest.raises(ValueError, match=reason):
        build_kibo(KiboBuildConfig(pet_id=500001, factors=factors), registry)


def test_same_family_different_rarity_factors_coexist(registry):
    result = build_kibo(KiboBuildConfig(pet_id=500001, factors={2: 533067, 3: 533068, 4: 533069}), registry)
    assert set(result.factors) == {2, 3, 4}
    assert {entry["dna_id"] for entry in result.factors.values()} == {533067, 533068, 533069}
    assert {entry["family_root_id"] for entry in result.factors.values()} == {533067}
    assert result.out_modifiers.out_flat.extra_mastery == f32(600)


@pytest.mark.parametrize(("pet", "changes", "expected"), [
    (500001, {"atk": "SSS", "cri": "SSS"}, (20, "天赋异禀")),
    (500002, {"max_hp": "A"}, (5, "充满潜力")),
    (500002, {"max_hp": "S", "atk": "A", "def_": "A"}, (12, "天资出众")),
])
def test_crown_aptitude_examples(registry, pet, changes, expected):
    base = "F" if pet == 500001 else "B"
    potentials = dict.fromkeys(("atk", "def_", "max_hp", "cri", "break_value", "mastery"), base)
    assert calc_crown_aptitude(pet, potentials | changes, registry) == expected


def test_factor_disable_keeps_intrinsics_and_link_decay(registry):
    build = KiboBuildConfig(pet_id=500206, factors={1: 532082, 2: 533818}, link_decay_ratio=0.25)
    config = team(101003, kibo=build)
    report = compare_factors(config, registry)
    assert [t.name for t in report.added_triggers] == ["开朗·卓越"]
    intrinsic, signature = sorted(report.disabled.triggers, key=lambda trigger: trigger.event)
    effect, = intrinsic.effects
    assert effect.stage == "stage3_pct" and effect.stat_channel == "mastery"
    assert effect.tags == ("light",) and effect.value == bp_to_f32(2200)
    assert "kibo_skill:50020601" in signature.source
    assert signature.event == "on_cast" and signature.condition == {"action": "q"}
    conversion, = signature.effects
    assert (conversion.source_stat, conversion.target_owner, conversion.target_stat) == ("max_hp", "team", "atk")
    slot = report.disabled.slots[0]
    assert slot.kibo_panel.live.atk == f32_mul(f32_add(slot.kibo.stage1.atk, slot.inherited_live["atk"]), 0.75)
    armor = build_team(team(101003, kibo=KiboBuildConfig(pet_id=500137)), registry)
    skill, = armor.conversions
    assert skill.source_owner == "target_ally" and skill.source_stat == "def_" and skill.slope == bp_to_f32(3000)


def test_team_rejects_duplicate_hero(registry):
    config = TeamBuildConfig(slots=[PartySlotConfig(hero=HeroBuildConfig(hero_id=i)) for i in (101003, "寒悠悠")])
    with pytest.raises(ValueError, match="角色.*重复"):
        build_team(config, registry)


@pytest.mark.parametrize(("model", "fields"), [
    (HeroBuildConfig, {"hero_id": 101003, "star_gift_count": 60}),
    (HeroBuildConfig, {"hero_id": 101003, "star_gift_slots": [1, 2]}),
    (KiboBuildConfig, {"pet_id": 500001, "starsoul_nodes": 21}),
    (KiboBuildConfig, {"pet_id": 500001, "use_truncated_inheritance": False}),
])
def test_legacy_build_fields_are_rejected(model, fields):
    with pytest.raises(ValidationError, match="extra_forbidden"):
        model.model_validate(fields)


def test_rank_star_gift_selection(registry):
    picks = HeroBuildConfig(hero_id=101003, rank=4, rank_star_gifts=[5, 2])
    assert picks.rank_star_gifts == [2, 5]
    gifts = registry["heroes"]["heroes"]["101003"]["star_gifts"]
    empty = build_hero(picks.model_copy(update={"rank_star_gifts": []}), registry)
    partial = build_hero(picks, registry)
    total = Counter()
    for gift in gifts[:15]:
        total.update({int(attr): value for attr, value in gift["skills"].items()})
    assert list(empty.skill_bonuses.values()) == [total[i] for i in range(4)]
    for index in (16, 19):
        total.update({int(attr): value for attr, value in gifts[index]["skills"].items()})
    assert list(partial.skill_bonuses.values()) == [total[i] for i in range(4)]
    for positions in ([1, 1], [0], [6]):
        with pytest.raises(ValidationError):
            HeroBuildConfig(hero_id=101003, rank_star_gifts=positions)


@pytest.mark.parametrize("name", ["han_youyou_pdf_case4", "swift_wolf_bond_case"])
def test_missing_global_bonuses_equals_explicitly_empty(registry, name):
    raw = yaml.safe_load((builtin_presets_dir() / "teams" / f"{name}.yaml").read_text(encoding="utf-8"))
    assert "global_bonuses" not in raw
    implicit = TeamBuildConfig.model_validate(raw)
    explicit = TeamBuildConfig.model_validate(raw | {"global_bonuses": {}})
    assert implicit.global_bonuses == GlobalBonusConfig()
    assert build_team(implicit, registry) == build_team(explicit, registry)


def test_all_totems_and_vitality_use_the_hero_base_and_bond(registry):
    rows = registry["globals"]["totems"]
    assert len(rows) == 10
    assert rows["140010"]["levels"]["1"] == {"attr_id": 5, "value": 80}
    config = preset("swift_wolf_bond_case")
    config.global_bonuses = GlobalBonusConfig(custom_modifiers=[
        CustomModifier(id="hp", stage="stage2_pct", stat="max_hp", value=0.10),
    ])
    baseline = build_team(config, registry).slots[0]
    config.global_bonuses.totems = dict.fromkeys(range(140001, 140011), 15)
    result = build_team(config, registry)
    boosted, = result.slots
    assert len(result.global_summary.totems) == 10
    for element in range(1, 10):
        assert rows[str(140000 + element)]["levels"]["1"] == {"attr_id": 51 + element, "value": 20}
        assert boosted.hero_modifiers.out_flat.elem_dmg_up[element] == f32_add(
            baseline.hero_modifiers.out_flat.elem_dmg_up.get(element, 0), bp_to_f32(300),
        )
    assert boosted.stage1.max_hp == baseline.stage1.max_hp + 500
    assert boosted.stage1.display_green_flat == {"max_hp": 500}
    trace, = boosted.stage1.display_green_contributions
    assert (trace.source, trace.bucket, trace.value) == ("totem:140010:15", "stage1_green", 500)
    assert boosted.hero_panel.live.max_hp - baseline.hero_panel.live.max_hp == pytest.approx(550, abs=0.001)
    assert boosted.hero_panel.ui_white.max_hp == baseline.hero_panel.ui_white.max_hp
    assert boosted.hero_panel.ui_green.max_hp - baseline.hero_panel.ui_green.max_hp == 550
    assert boosted.inherited_live["max_hp"] == f32_mul(boosted.hero_pre_kibo.live.max_hp, bp_to_f32(1800))
    assert boosted.inherited_ui["max_hp"] - baseline.inherited_ui["max_hp"] == 99
    assert boosted.kibo_panel.ui_total.max_hp - baseline.kibo_panel.ui_total.max_hp == 99


@pytest.mark.parametrize("in_party", [True, False])
def test_iconography_first_row_priority_flat_channels_and_decay(registry, in_party):
    data = registry["globals"]["iconography"]
    assert len(data["species"]) == 216
    assert data["level_labels"] == [
        "未解锁", "新星Ⅰ", "新星Ⅱ", "新星Ⅲ", "合星Ⅰ", "合星Ⅱ", "合星Ⅲ", "伴星Ⅰ", "伴星Ⅱ", "伴星Ⅲ", "结星",
    ]
    assert data["species"]["500639"]["name"] == "薄金鬼"
    assert data["elements"]["1"]["max_element_attrs"] == {"2001": 144, "2003": 144, "2005": 840}
    assert data["elements"]["2"]["max_element_attrs"] == {"2001": 168, "2003": 108, "2005": 720}
    config = preset("swift_wolf_bond_case")
    config.slots[0].kibo.in_party = in_party
    config.slots[0].kibo.link_decay_ratio = 0.25
    baseline = build_team(config, registry).slots[0]
    config.global_bonuses = GlobalBonusConfig(kibo_iconography={
        "default_level": 2, "element_levels": {2: 4},
        "pet_overrides": {500001: 10, 500764: 4, 500765: 4, 500766: 4},
    })
    result = build_team(config, registry)
    slot, = result.slots
    summary = result.global_summary
    assert summary.iconography_elements[Element.FIRE] == {2001: 24, 2003: 6, 2005: 120}
    bonus = summary.kibo_iconography[1]
    assert bonus.level == 10 and bonus.first_element == Element.WIND
    assert bonus.single == {2001: 16, 2003: 8, 2005: 80}
    assert bonus.element == {2001: 168, 2003: 108, 2005: 720}
    assert bonus.total == {2001: 184, 2003: 116, 2005: 800}
    assert bonus.effective_total == {2001: 138, 2003: 87, 2005: 600}
    assert slot.kibo.stage1 == baseline.kibo.stage1
    assert slot.hero_panel == baseline.hero_panel
    assert slot.kibo.out_modifiers.out_pct == baseline.kibo.out_modifiers.out_pct
    assert slot.kibo.out_modifiers.out_flat.extra_atk == 450 + 184
    assert {item.source for item in slot.kibo.out_modifiers.contributions if item.source.startswith("iconography:")} == {
        "iconography:single:500001:10", "iconography:element:2",
    }
    scaled = f32_mul(slot.kibo.stage1.atk, f32(1.1))
    assert slot.kibo_panel.live.atk == f32_mul(f32_add(f32_add(scaled, 450 + 184), slot.inherited_live.get("atk", 0)), 0.75)
    assert slot.kibo_panel.live.atk - baseline.kibo_panel.live.atk == pytest.approx(184 * 0.75, abs=0.001)
    assert slot.kibo_panel.ui_green.atk - baseline.kibo_panel.ui_green.atk == 138


def test_kibo_iconography_direct_totals_mode(registry):
    config = preset("swift_wolf_bond_case")
    config.slots[0].kibo.link_decay_ratio = 0.25
    baseline = build_team(config, registry).slots[0]
    config.global_bonuses = GlobalBonusConfig(kibo_iconography={
        "mode": "direct_totals",
        "default_level": 2,
        "element_levels": {2: 10},  # ignored in direct_totals mode
        "element_totals": {
            2: {"atk": 48, "def_": 12, "max_hp": 360},
            5: {"max_hp": 360},
        },
        "pet_overrides": {500001: 10},
    })
    result = build_team(config, registry)
    slot, = result.slots
    summary = result.global_summary
    assert summary.iconography_elements[Element.WIND] == {2001: 48, 2003: 12, 2005: 360}
    assert summary.iconography_elements[Element.ICE] == {2005: 360}
    bonus = summary.kibo_iconography[1]
    assert bonus.level == 10
    assert bonus.single == {2001: 16, 2003: 8, 2005: 80}
    assert bonus.element == {2001: 48, 2003: 12, 2005: 360}
    assert bonus.total == {2001: 64, 2003: 20, 2005: 440}
    assert bonus.effective_total == {2001: 48, 2003: 15, 2005: 330}
    assert slot.kibo_panel.ui_green.atk - baseline.kibo_panel.ui_green.atk == 48
    assert slot.kibo_panel.ui_green.def_ - baseline.kibo_panel.ui_green.def_ == 15
    assert slot.kibo_panel.ui_green.max_hp - baseline.kibo_panel.ui_green.max_hp == 330

    # Without pet_override, direct_totals falls back to default_level (not element_levels)
    config.global_bonuses.kibo_iconography.pet_overrides = {}
    fallback = build_team(config, registry).global_summary.kibo_iconography[1]
    assert fallback.level == 2 and fallback.single == {2001: 16}


def test_all_abyss_buffs_are_battle_only(registry):
    config = preset("swift_wolf_bond_case")
    baseline = build_team(config, registry)
    config.global_bonuses.abyss_buff_ids = list(map(int, registry["globals"]["abyss_buffs"]))
    result = build_team(config, registry)
    assert result.slots == baseline.slots
    assert result.global_summary.abyss_buff_ids == config.global_bonuses.abyss_buff_ids
    triggers = {trigger.id: trigger for trigger in result.triggers if trigger.source.startswith("global:abyss:")}
    assert len(triggers) == 28
    assert triggers["global:abyss:1010004:1"].effects[0].value == f32(0.15)
    crit = triggers["global:abyss:1010005:1"]
    assert crit.event == "on_crit" and crit.effects[0].tags == ("a", "z")
    assert crit.effects[0].max_stacks == 5 and crit.effects[0].duration_sec == 15
    vulnerability = triggers["global:abyss:1020002:1"].effects[0]
    assert vulnerability.target_scope == "enemy" and vulnerability.value == f32(2.2)
    assert triggers["global:abyss:1020004:1"].condition == {
        "action": "z", "after_action": "f", "within_sec": 3, "cooldown_sec": 30,
    }
    assert triggers["global:abyss:1030001:2"].effects[0].tags == ("z",)
    assert triggers["global:abyss:2101103:1"].condition == {"actions": ["e", "r"]}


def test_custom_modifiers_target_and_stage(registry):
    config = TeamBuildConfig(slots=[
        PartySlotConfig(hero=HeroBuildConfig(hero_id=101003), kibo=KiboBuildConfig(pet_id=500001)),
        PartySlotConfig(hero=HeroBuildConfig(hero_id=109001)),
    ])
    baseline = build_team(config, registry)
    config.global_bonuses = GlobalBonusConfig(custom_modifiers=[
        {"id": "white", "name": "基础破韧", "target_scope": "all", "stage": "stage1_white", "stat": "break_value", "value": 23},
        {"id": "slot-def", "target_scope": "slot_hero", "slot_index": 2, "stage": "stage1_white", "stat": "def_", "value": 10},
        {"id": "pct", "stage": "stage2_pct", "stat": "atk", "value": 0.25},
        {"id": "kibo-flat", "target_scope": "team_kibos", "stat": "def_", "value": 50},
        {"id": "crit", "target_scope": "all", "stat": "cri", "value": 0.15},
        {"id": "slot-element", "target_scope": "slot_hero", "slot_index": 1, "stat": "elem_dmg_down:8", "value": -0.2},
        {"id": "kibo-white", "target_scope": "slot_kibo", "slot_index": 1, "stage": "stage1_white", "stat": "mastery", "value": -3},
        {"id": "battle-pct", "target_scope": "team_kibos", "stage": "stage3_pct", "stat": "atk", "value": 0.1},
        {"id": "battle-flat", "target_scope": "slot_kibo", "slot_index": 1, "stage": "stage3_flat", "stat": "dmg_up", "value": 0.2},
        {"id": "empty", "target_scope": "slot_kibo", "slot_index": 2, "stat": "def_", "value": 500},
        {"id": "missing", "target_scope": "slot_hero", "slot_index": 3, "stat": "def_", "value": 500},
        {"id": "off", "stat": "def_", "value": 600, "enabled": False},
    ])
    result = build_team(config, registry)
    first, second = result.slots
    assert result.global_summary.custom_count == 9
    assert len(result.warnings) == 2
    assert first.stage1.display_green_flat == {"break_value": 23}
    assert first.stage1.display_green_contributions[0].source == "global:custom:white:基础破韧"
    assert first.hero_panel.ui_green.break_value == 23
    assert second.stage1.display_green_flat == {"break_value": 23, "def_": 10}
    assert first.kibo.stage1.display_green_flat == {"break_value": 23, "mastery": -3}
    assert first.hero_modifiers.out_pct.per_atk == second.hero_modifiers.out_pct.per_atk == f32(0.25)
    assert first.hero_modifiers.out_flat.elem_dmg_down == {Element.LIGHT: f32(-0.2)}
    assert not second.hero_modifiers.out_flat.elem_dmg_down
    assert first.kibo.out_modifiers.out_flat.extra_def == 50
    assert first.kibo.out_modifiers.out_flat.cri == f32(0.15)
    assert not first.kibo.out_modifiers.out_flat.dmg_up and not first.kibo.out_modifiers.out_pct.per_atk
    battle = {trig.source: trig.effects[0] for trig in result.triggers if trig.source.startswith("global:custom:")}
    assert (battle["global:custom:battle-pct"].target_scope, battle["global:custom:battle-pct"].value) == (
        "team_kibos", f32(0.1),
    )
    assert battle["global:custom:battle-flat"].slot_index == 1
    config.global_bonuses.enabled = False
    paused = build_team(config, registry)
    assert not paused.global_summary.enabled
    assert paused.slots == baseline.slots and paused.triggers == baseline.triggers


@pytest.mark.parametrize("fields", [
    {"totems": {140011: 1}}, {"totems": {140010: 16}},
    {"kibo_iconography": {"element_levels": {0: 4}}},
    {"kibo_iconography": {"element_totals": {0: {"atk": 24}}}},
    {"kibo_iconography": {"element_totals": {2: {"atk": -1}}}},
    {"abyss_buff_ids": [1010001, 1010001]}, {"abyss_buff_ids": [1]},
    {"custom_modifiers": [{"id": "dup", "stat": "atk", "value": 1}] * 2},
    {"custom_modifiers": [{"id": "scope", "stat": "def_", "value": 1, "slot_index": 1}]},
    {"custom_modifiers": [{"id": "scope", "stat": "def_", "value": 1, "target_scope": "slot_hero"}]},
    {"custom_modifiers": [{"id": "stat", "stat": "cri", "stage": "stage1_white", "value": 1}]},
    {"custom_modifiers": [{"id": "stat", "stat": "break_value", "stage": "stage3_pct", "value": 1}]},
])
def test_global_config_validation_while_paused(fields):
    with pytest.raises(ValidationError):
        GlobalBonusConfig(enabled=False, **fields)


def test_invalid_iconography_pet_is_rejected_even_when_paused(registry):
    config = preset("swift_wolf_bond_case")
    config.global_bonuses = GlobalBonusConfig(enabled=False, kibo_iconography={"pet_overrides": {599999: 0}})
    with pytest.raises(ValueError, match="未知图鉴物种"):
        build_team(config, registry)
