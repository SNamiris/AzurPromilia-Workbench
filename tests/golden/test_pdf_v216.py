"""PDF v2.16 golden examples and combat settlement regressions."""

import pytest
import yaml

from ap_workbench.domain.combat import CombatantState, DamageSpec, EnemyBuildConfig
from ap_workbench.domain.common import Element
from ap_workbench.domain.effects import BuffSpec, Stage3ModifierPool
from ap_workbench.domain.stats import PanelStats, Stage2Modifiers, Stage3Stats
from ap_workbench.domain.team import (
    EquipLoadoutConfig, EquipPieceConfig, HeroBuildConfig, KiboBuildConfig, PartySlotConfig,
    SoulessenceBuildConfig, TeamBuildConfig,
)
from ap_workbench.engine.combat.enemy import build_enemy, calc_dynamic_max_poise, classify_poise_status, split_hp_bars
from ap_workbench.engine.combat.reactions import (
    MARK_EFFECTS, OVERLIMIT_SECONDARY, calc_fire_overlimit_burn_tick, calc_light_mark_periodic,
    calc_light_overlimit_true_followup, calc_overlimit_burst,
)
from ap_workbench.engine.combat.settlement import (
    apply_shield_and_hp, calc_coop_link_strike, calc_counter_poise_damage, calc_crit_mult, calc_heal,
    calc_level_pressure, calc_lifesteal, calc_normal_damage, calc_reflect, calc_restraint_mult,
    calc_skill_poise_damage, settle_damage,
)
from ap_workbench.engine.stats.equip import build_equip
from ap_workbench.engine.stats.hero import get_skill_info
from ap_workbench.engine.stats.stage3 import eval_conversion, eval_stage3, tags_match
from ap_workbench.engine.stats.team import build_team
from ap_workbench.paths import builtin_presets_dir
from ap_workbench.precision import bankers_round, bp_to_f32, f32, f32_add, f32_div, f32_mul, f32_sub


def player(level=100, **stats):
    return CombatantState(level=level, camp="player", elements=[], stats=Stage3Stats(**stats))


def enemy(level=100, elements=(), *, broken=False, **stats):
    return CombatantState(level=level, camp="enemy", elements=elements, is_broken=broken,
                          stats=Stage3Stats(break_dmg_up=0.50, **stats))


def buff(channel, value, *, stage="stage3_flat", tags=()):
    return BuffSpec(id=channel, name=channel, source="pdf", stat_channel=channel, stage=stage, value=value, tags=tags)


def team(hero, **slot):
    return TeamBuildConfig(slots=[PartySlotConfig(hero=HeroBuildConfig(hero_id=hero, favorability=10), **slot)])


def test_pdf_01_normal_damage_with_action_tags(registry):
    base = PanelStats(atk=1850, mastery=200, cri_dmg=2.70, dmg_up=0.10, def_pen_pct=0.10,
                      elem_dmg_up={Element.FIRE: 0.20}, other={107: 50})
    tagged = Stage2Modifiers()
    tagged.add(21, f32(0.15), "贯击", tags=("a", "z"))
    stats = eval_stage3(base, stage2_tagged=tagged, active_tags={"a", "fire"}, registry=registry)
    caster = CombatantState(level=80, camp="player", elements=[Element.FIRE], stats=stats)
    target = enemy(85, [Element.WOOD], def_=900, elem_dmg_down={Element.FIRE: 0.05})
    hit = settle_damage(caster, target, DamageSpec(element=Element.FIRE, skill_mult=2.4, crit_mode="crit",
                                                  tags=("a", "fire")), registry)
    assert hit.damage == 9969
    assert (hit.base_damage, hit.effective_def, hit.general_mult, hit.mastery_mult) == (4440, 765, 1.25, f32(1.05))
    assert hit.level_pressure == f32(0.96**5)


def test_pdf_02_true_damage_shield_and_non_lethal(registry):
    hit = settle_damage(player(mastery=200), enemy(broken=True), DamageSpec(
        track="true", base_override=3000, part_mult=1.10,
    ), registry)
    assert (hit.raw_float, hit.damage) == (f32(5197.4995), 5197)
    result = apply_shield_and_hp(hit.damage, 10_000, 3000)
    assert (result.shield_absorbed, result.shield_after, result.hp_after) == (3000, 0, 7803)
    assert apply_shield_and_hp(4200, 10_000, 3000).hp_after == 8800
    protected = apply_shield_and_hp(hit.damage, 1000, 3000, non_lethal=True)
    assert protected.non_lethal_triggered and protected.hp_after == 1 and protected.output_damage == 2197
    assert apply_shield_and_hp(hit.damage, 1000, 3000).hp_after == 0


def test_pdf_03_fixed_penetration_precedes_percent(registry):
    caster = player(90, mastery=200, cri_dmg=2, def_pen_flat=150, def_pen_pct=0.2, dmg_up=0.3,
                    elem_dmg_up={Element.FIRE: 0.2})
    target = build_enemy(EnemyBuildConfig(def_ratio_override=1.15), registry).as_combatant()
    hit = calc_normal_damage(caster, target, DamageSpec(
        base_override=3000, element=Element.FIRE, crit_mode="crit",
    ), registry)
    assert (target.stats.def_, hit.k_lv, hit.effective_def, hit.damage) == (1150, 950, 800, 3547)


def test_pdf_04_han_youyou_fire_marks_and_bond(registry):
    path = builtin_presets_dir() / "teams" / "han_youyou_pdf_case4.yaml"
    config = TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    slot, = build_team(config, registry).slots
    assert slot.stage1.atk == 1583 and slot.hero_panel.live.atk == f32(2436.824)
    marks = MARK_EFFECTS[Element.FIRE](5)
    assert eval_stage3(slot.hero_panel.live, buffs=marks, registry=registry).atk == f32(2497.7446)
    nono = buff("atk", 0.15, stage="stage3_pct")
    assert eval_stage3(slot.hero_panel.live, buffs=(*marks, nono), registry=registry).atk == f32(2863.2681)
    config.slots[0].kibo = KiboBuildConfig(pet_id=500001)
    bonded, = build_team(config, registry).slots
    assert eval_stage3(bonded.hero_panel.live, buffs=marks, registry=registry).atk == f32(2600.2446)


def test_pdf_05_luluka_conversion_keeps_stage2_hp_fraction(registry):
    config = team(
        108002, soulessence=SoulessenceBuildConfig(soulessence_id=10240),
        equips=EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1460111, quality=1, level=15, skill_entries={})]),
        kibo=KiboBuildConfig(pet_id=500001),
    )
    built = build_team(config, registry)
    live = built.slots[0].hero_panel.live
    conversion, = built.conversions
    effect = eval_conversion(conversion, live)
    assert live.max_hp == f32(15966.094727) and effect.value == f32(0.19978809)
    effects = effect, buff("max_hp", 0.20, stage="stage3_pct")
    combat = eval_stage3(live, buffs=effects, registry=registry)
    assert (combat.max_hp, combat.cri) == (19159, f32(0.24978809))
    snapshot = eval_stage3(live, buffs=effects, is_snapshot=True, registry=registry)
    assert snapshot.max_hp == f32_mul(live.max_hp, 1.20) and snapshot.cri == combat.cri


def test_pdf_06_float_butterfly_to_sivliya_damage(registry):
    config = team(
        "西芙莉雅", soulessence=SoulessenceBuildConfig(soulessence_id="猛攻对决"),
        kibo=KiboBuildConfig(pet_id="浮蝶", starsoul_stage=6, potentials={"mastery": "SSS"},
                             factors={2: 533069, 3: 533099}),
    )
    built = build_team(config, registry)
    slot, = built.slots
    conversion, = built.conversions
    effect = eval_conversion(conversion, slot.kibo_panel.live)
    stats = eval_stage3(slot.hero_panel.live, buffs=[effect], registry=registry)
    assert slot.kibo_panel.live.mastery == f32(1490.833)
    assert (effect.value, stats.atk, stats.mastery) == (f32(0.20884496), 1814, f32(1437.3165))
    caster = CombatantState(level=100, camp="player", elements=slot.hero.elements, stats=stats)
    skill = get_skill_info(slot.hero.hero_id, 10700113, 11, registry)
    ratio, = [row["values"]["1"] for row in skill["parameters"] if row["element_id"] == 107001150]
    hit = settle_damage(caster, enemy(def_=900), DamageSpec(
        element=skill["element"], skill_mult=bp_to_f32(ratio), crit_mode="crit",
    ), registry)
    assert hit.damage == 6327


def test_pdf_07_xiaer_javelin_branches(registry):
    stats = eval_stage3(
        PanelStats(atk=2000, cri_dmg=2, elem_dmg_up={Element.LIGHT: 0.20}),
        buffs=[buff("dmg_up", 0.10, tags=("z",))], active_tags={"z", "light"}, registry=registry,
    )
    caster = CombatantState(level=100, camp="player", elements=[Element.LIGHT], stats=stats)
    dummy = build_enemy(EnemyBuildConfig(), registry).as_combatant()
    hits = [calc_normal_damage(caster, dummy, DamageSpec(
        element=Element.LIGHT, skill_mult=ratio, base_mult_scale=1.15, crit_mode="crit",
    ), registry) for ratio in (4.20, 6.30, 10.5)]
    assert [hit.damage for hit in hits] == [12751, 19127, 31878]


def fire_duel():
    return (
        player(80, atk=1850, mastery=60, mastery_cr=0.25, elem_dmg_up={Element.FIRE: 0.20}),
        enemy(85, [Element.WOOD], broken=True, def_=900, elem_dmg_down={Element.FIRE: 0.05}),
    )


def test_pdf_08_fire_overlimit_burst(registry):
    caster, target = fire_duel()
    hit = calc_overlimit_burst(caster, target, 5, Element.FIRE, crit_mode="crit", part_mult=1.10,
                              buffs=[buff("dmg_up", 0.10, tags=("overlimit",))], registry=registry)
    assert hit.damage == 11449
    assert (hit.base_damage, hit.part_mult, hit.crit_mult, hit.break_base_mult) == (3700, 1, 2, 1.5)
    assert hit.tags == ("overlimit", "fire")


def test_pdf_09_burn_and_light_followup(registry):
    caster, target = fire_duel()
    for tags, expected in [((), (1431, 2862)), (("overlimit",), (1301, 2602))]:
        for mode, damage in zip(("non_crit", "crit"), expected):
            ticks = [calc_fire_overlimit_burn_tick(
                caster, target, 5, crit_mode=mode, buffs=[buff("dmg_up", 0.10, tags=tags)], registry=registry,
            ) for _ in range(OVERLIMIT_SECONDARY[Element.FIRE]["ticks"])]
            assert len(ticks) == 6 and all(tick.damage == damage and tick.tags == ("dot", "fire") for tick in ticks)
    for elements in ([Element.WOOD], [Element.DARK]):
        dark = target.model_copy(update={"elements": elements})
        true = calc_light_overlimit_true_followup(caster, dark, 5, registry=registry)
        assert (true.damage, true.base_damage, true.restraint_mult, true.tags) == (4225, 2775, 1, ())


def test_pdf_10_wood_mark_and_overlimit_expected_gain(registry):
    live = PanelStats(atk=100, mastery=200, mastery_cr=0.20)
    wood = OVERLIMIT_SECONDARY[Element.WOOD]
    reaction = buff(wood["channel"], f32_mul(wood["per_mark"], 5), stage=wood["stage"])
    before, after = [CombatantState(level=100, camp="player", elements=[], stats=stats) for stats in (
        eval_stage3(live, registry=registry),
        eval_stage3(live, buffs=(*MARK_EFFECTS[Element.WOOD](5), reaction), registry=registry),
    )]
    hits = [calc_overlimit_burst(caster, enemy(), 5, Element.WOOD, registry=registry) for caster in (before, after)]
    mults = [f32_mul(hit.mastery_mult, hit.crit_mult) for hit in hits]
    assert after.stats.mastery == 206 and after.stats.mastery_cr == f32_add(0.20, 0.01)
    assert mults == pytest.approx([3.600, 3.7026], abs=1e-6)
    assert f32_sub(f32_div(mults[1], mults[0]), 1) == pytest.approx(0.0285, abs=1e-6)


def poise_pair(registry, caster_lv, target_lv, cancel=False):
    target = build_enemy(EnemyBuildConfig(level=target_lv, cancel_level_pressure=cancel), registry)
    results = []
    for id_, skill, efficiency in ((199003, 0.2083, 0.20), (109002, 1.40, 0)):
        points = registry["heroes"]["heroes"][str(id_)]["meta"]["break_base"]
        results.append(calc_skill_poise_damage(player(caster_lv, break_value=points), target, skill,
                                               skill_break_eff=efficiency, registry=registry))
    return results


def test_pdf_11_same_level_skill_poise(registry):
    hits = poise_pair(registry, 100, 100)
    assert [hit.poise_damage for hit in hits] == [192, 784]
    assert all(hit.level_pressure == 1 for hit in hits)


def test_pdf_12_cross_level_skill_poise_and_waiver(registry):
    for lv, expected in ((85, [157, 639]), (100, [85, 347])):
        hits = poise_pair(registry, 80, lv)
        assert [hit.poise_damage for hit in hits] == expected
        assert all(hit.level_pressure == f32(0.96**(lv - 80)) for hit in hits)
        assert [hit.poise_damage for hit in poise_pair(registry, 80, lv, cancel=True)] == [192, 784]


def test_pdf_13_counter_poise_hero_ratios(registry):
    metas = registry["heroes"]["heroes"]
    for level, normal, high in ((85, 1205, 1721), (100, 1400, 2000)):
        target = build_enemy(EnemyBuildConfig(level=level), registry)
        for hero_id, expected in ((107003, normal), (111001, high), (112001, high), (199003, high)):
            result = calc_counter_poise_damage(target, metas[str(hero_id)]["meta"]["parry_ratio"])
            assert (result.poise_damage, result.level_pressure) == (expected, 1)


def test_pdf_14_coop_link_strike_per_hit_rounding(registry):
    caster = player(85, mastery=400, cri_dmg=1.50, dmg_up=0.20, elem_dmg_up={Element.FIRE: 0.30})
    target = enemy(85, broken=True, def_=800)
    for mode, count, light, finisher, total, hero_sp, kibo_sp in (
        ("2p", 9, 5751, 51760, 103519, 5.7990, 22.7990),
        ("3p", 8, 8626, 69006, 138014, 5.2191, 20.5191),
    ):
        result = calc_coop_link_strike(100_000, mode, caster, target, registry=registry)
        assert (result.light_hit_damage, result.light_hit_count, result.finisher_damage, result.total_damage) == (
            light, count, finisher, total,
        )
        assert [hit.damage for hit in result.hits] == [light] * count + [finisher]
        assert (result.hero_energy_gain, result.kibo_energy_gain) == pytest.approx((hero_sp, kibo_sp), abs=2e-6)


def test_pdf_15_wild_sun_and_cumulative_momentum(registry):
    gear = EquipLoadoutConfig(pieces=[
        EquipPieceConfig(equip_id="旷野烈阳", quality=5, level=15, skill_entries={1001: 5}),
        EquipPieceConfig(equip_id=1467311, skill_entries={1001: 5}),
    ])
    equipped = build_equip(gear, registry)
    assert equipped.pieces[0]["main_attrs"] == {1001: 3000, 52: 3600}
    assert equipped.entries[1001]["level"] == 10 and equipped.out_modifiers.out_flat.extra_atk == 390
    triggered, = [t for t in equipped.triggers if t.name == "累势"]
    effect, = triggered.effects
    assert effect.max_stacks == 10
    slot, = build_team(team(101003, equips=gear), registry).slots
    stacked = effect.model_copy(update={"value": f32_mul(effect.value, effect.max_stacks)})
    combat = eval_stage3(slot.hero_panel.live, buffs=[stacked], registry=registry)
    assert combat.dmg_up == f32(0.120000005) and bankers_round(f32_mul(combat.dmg_up, 10000)) == 1200


def test_pdf_16_species_scaling_and_multi_bar_remainder(registry):
    swift = build_enemy(EnemyBuildConfig(enemy_id=300032, level=20), registry)
    water = build_enemy(EnemyBuildConfig(enemy_id=300111, level=20), registry)
    assert (swift.name, swift.stats.atk, swift.max_hp) == ("迅狼", 227, 911)
    assert (water.name, water.stats.atk, water.max_hp) == ("水灵仔", 111, 952)
    assert [build_enemy(EnemyBuildConfig(enemy_id=i, level=1), registry).stats.atk
            for i in (300032, 300111)] == [33, 16]
    assert split_hp_bars(1_000_000, [2, 2, 1]) == [400000, 400000, 200000]
    assert split_hp_bars(1_000_003, [2, 2, 1]) == [400001, 400001, 200001]
    rows = [row for row in registry["enemies"]["enemies"].values() if len(row["hp_bar_weights"]) > 1]
    assert len(rows) == 30
    for row in rows:
        assert row["enemy_type"] == 1
        built = build_enemy(EnemyBuildConfig(enemy_id=row["id"]), registry)
        assert len(built.hp_bars) == len(row["hp_bar_weights"])
        assert built.max_hp == sum(built.hp_bars)


def test_stage3_channel_routing_and_limits(registry):
    assert tags_match(("a", "z", "wind", "fire"), {"z", "wind"})
    assert not tags_match(("a", "fire"), {"a"})
    assert not tags_match(("a", "fire"), {"fire"})
    assert tags_match((), ())
    source = PanelStats(atk=100, max_hp=90.75, def_=-1, mastery=-20, cri=-1, cri_dmg=-1, dmg_down=0.50,
                        elem_dmg_up={Element.FIRE: 0.05}, other={101: 1.5, 102: 1.2})
    pool = Stage3ModifierPool(
        battle_base_delta={"atk": 20}, battle_pct={"atk": 0.5},
        battle_flat={"atk": 15, "cri": -1, "dmg_down": 1, "elem_dmg_up:1": 0.10},
        tagged_modifiers=[buff("elem_dmg_up", 0.30, tags=("a", "wind")), buff("poise_damage_taken", 0.35)],
        overrides={"def_": -5},
    )
    effects = (*MARK_EFFECTS[Element.DARK](5), buff("all_elem_dmg_down", -1.5), buff("suffer_heal_up", -3))
    combat = eval_stage3(source, pool, effects, active_tags=("a", "wind"), registry=registry)
    assert (combat.atk, combat.def_, combat.max_hp, combat.mastery, combat.cri, combat.cri_dmg) == (195, -5, 90, 0, 0, 0)
    assert (combat.dmg_down, combat.cri_def, combat.cri_dmg_down) == (f32(0.95),) * 3
    assert (combat.suffer_heal_up, combat.poise_taken_mult) == (-1, f32(1.35))
    assert combat.elem_dmg_up[Element.WIND] == f32_add(0.30, f32_mul(5, 0.004))
    assert combat.elem_dmg_up[Element.FIRE] == f32_add(0.05, f32_add(0.10, f32_mul(5, 0.004)))
    assert combat.elem_dmg_up[Element.NONE] == f32_mul(5, 0.004)
    assert combat.elem_dmg_down == dict.fromkeys(Element, f32(-1))
    assert source.atk == 100 and source.other == {101: f32(1.5), 102: f32(1.2)} and pool.battle_flat["atk"] == 15


def test_equipment_tagged_entries_only_apply_once(registry):
    gear = EquipLoadoutConfig(pieces=[EquipPieceConfig(equip_id=1469611, skill_entries={1014: 10, 1015: 10})])
    mods = build_equip(gear, registry).out_modifiers
    both = eval_stage3(PanelStats(), stage2_tagged=mods, active_tags={"a", "z", "e", "r"}, registry=registry)
    projected = eval_stage3(PanelStats(), stage2_tagged=mods.tagged_modifiers,
                            active_tags={"a", "z", "e", "r"}, registry=registry)
    assert both.dmg_up == projected.dmg_up == f32_add(mods.tagged_modifiers["a"][21], mods.tagged_modifiers["e"][21])
    assert eval_stage3(PanelStats(), stage2_tagged=mods, active_tags={"q"}, registry=registry).dmg_up == 0


def test_asymmetric_pressures_and_restraint(registry):
    caster = player(80, restraint_bonus=-0.15)
    target = enemy(100, [Element.WOOD])
    assert calc_level_pressure(caster, target, registry=registry) == f32(0.96**20)
    assert calc_level_pressure(caster, target.model_copy(update={"level": 190}), registry=registry) == f32(0.01121590007096529)
    assert calc_level_pressure(target.model_copy(update={"level": 80}), player(), registry=registry) == 1
    assert calc_level_pressure(caster, target.model_copy(update={"level": 191}), registry=registry) == 1
    assert calc_level_pressure(caster, target.model_copy(update={"level_pressure_enabled": False}), registry=registry) == 1
    player_target = caster.model_copy(update={"elements": [Element.WOOD]})
    assert calc_restraint_mult(target, player_target, Element.FIRE, registry) == (0, 1)
    assert calc_restraint_mult(caster, target, Element.NONE, registry) == (0, 1)
    assert calc_restraint_mult(caster, target, Element.FIRE, registry) == (0.25, f32(1.10))
    assert calc_restraint_mult(player(), enemy(elements=[Element.WOOD], be_restraint_bonus=-0.15),
                               Element.FIRE, registry) == (0.25, f32(1.10))
    matrix = registry["core_dict"]["elements"]["1"]["restraint"]
    wins = [Element(int(e)) for e, ratio in matrix.items() if ratio == 2500]
    losses = [Element(int(e)) for e, ratio in matrix.items() if ratio == -2500]
    for elements, expected in ((wins, (0.5, 1.5)), ([wins[0], losses[0]], (0, 1)), (losses, (-0.5, 0.5))):
        assert calc_restraint_mult(player(), enemy(elements=elements), Element.FIRE, registry) == expected


def test_refractive_skin_and_broken_target_mastery(registry):
    built = build_team(team(101003, kibo=KiboBuildConfig(pet_id=500206)), registry)
    skin, = [e for t in built.triggers for e in t.effects
             if isinstance(e, BuffSpec) and e.stat_channel == "mastery" and e.tags == ("light",)]
    happy_data = next(factor for factor in registry["kibos"]["factors"].values()
                      if factor["name"] == "愉快·卓越")
    happy = BuffSpec.model_validate(happy_data["rule"]["triggers"][0]["effects"][0])
    assert (skin.value, happy.value) == (f32(0.22), 1)
    caster = player(atk=1000, mastery=100)
    target = enemy(broken=True)
    lit = eval_stage3(caster.stats, buffs=[skin, happy], active_tags=("a", "light"), registry=registry)
    dark = eval_stage3(caster.stats, buffs=[skin, happy], active_tags=("a", "dark"), registry=registry)
    assert (lit.mastery, dark.mastery, lit.dmg_up) == (222, 200, 0)
    hit = calc_normal_damage(caster.model_copy(update={"stats": lit}), target, DamageSpec(
        element=Element.LIGHT, crit_mode="non_crit",
    ), registry)
    periodic = calc_light_mark_periodic(caster, target, 5, buffs=[skin, happy], registry=registry)
    followup = calc_light_overlimit_true_followup(caster, target, 5, buffs=[skin, happy], registry=registry)
    assert hit.mastery_mult == f32_add(1, f32_div(222, 4000))
    assert (periodic.track, periodic.tags, periodic.mastery_mult) == ("overlimit", ("normal", "light"), f32(3.22))
    assert followup.mastery_mult == f32_add(1, f32_div(200, 4000))


def test_break_vulnerability_and_special_multiplier(registry):
    caster, target = player(atk=100), enemy(broken=True, break_direct_dmg_up=0.60)
    for track, expected, direct, part in (("normal", 480, 1.6, 2), ("true", 480, 1.6, 2),
                                         ("overlimit", 150, 1, 1)):
        hit = settle_damage(caster, target, DamageSpec(
            track=track, part_mult=2, special_mult=3, skip_special_mult=True, crit_mode="non_crit",
        ), registry)
        assert (hit.damage, hit.break_base_mult, hit.break_direct_mult, hit.part_mult) == (expected, 1.5, f32(direct), part)
    empty = settle_damage(player(), target, DamageSpec(track="normal", conflict_mult=0, special_mult=2), registry)
    assert (empty.base_damage, empty.mid_floored, empty.damage) == (0, 1, 5)
    true = settle_damage(player(), target, DamageSpec(track="true", conflict_mult=0), registry)
    assert (true.mid_floored, true.damage) == (0, 0)


def test_crit_expected_and_integer_random_rolls(registry):
    assert calc_crit_mult(0.6, 2, 0.1, 0.5, "expected") == (0.5, 1.5, 1.25, None)
    assert calc_crit_mult(0.25, 2, 0, 0, "random", 2499)[2:] == (2, True)
    assert calc_crit_mult(0.25, 2, 0, 0, "random", 2500)[2:] == (1, False)
    assert calc_crit_mult(0.123425, 2, 0, 0, "random", 1234)[2:] == (2, True)
    assert calc_crit_mult(0, 0.9, 1, 0.95, "crit") == (0, 1, 1, True)
    hit = settle_damage(player(atk=100, cri=1, cri_dmg=9, mastery_cr=0.25), enemy(), DamageSpec(
        track="overlimit", crit_mode="random", rng_int=2500,
    ), registry)
    assert (hit.eff_crit_rate, hit.eff_crit_dmg, hit.is_crit, hit.damage) == (0.25, 2, False, 100)
    fractional = settle_damage(player(atk=100, mastery_cr=0.123425), enemy(), DamageSpec(
        track="overlimit", crit_mode="random", rng_int=1234,
    ), registry)
    assert (fractional.is_crit, fractional.damage) == (True, 200)
    with pytest.raises(ValueError, match="掷骰"):
        calc_crit_mult(0.25, 2, 0, 0, "random")


def test_heal_shield_lifesteal_and_reflect():
    assert calc_heal(100, 0.20, 0.15, special_mult=2).heal_amount == 270
    assert calc_heal(100, 0.20, 0.15, force_system_heal=True, special_mult=2).heal_amount == 200
    locked = calc_heal(2.5, current_hp=49, max_hp=101, hp_lock_ratio=0.5)
    assert (locked.heal_amount, locked.effective_heal, locked.overflow_heal) == (2, 2, 0)
    locked = calc_heal(25, current_hp=49, max_hp=101, hp_lock_ratio=0.5)
    assert (locked.effective_heal, locked.overflow_heal) == (2, 23)
    shield = apply_shield_and_hp(10.9, 100, 11, pure_shield_break=True)
    assert (shield.incoming_damage, shield.shield_absorbed, shield.shield_after, shield.hp_loss) == (10, 10, 1, 0)
    shield = apply_shield_and_hp(10.9, 100, 5, pure_shield_break=True)
    assert (shield.output_damage, shield.hp_after) == (0, 100)
    result = apply_shield_and_hp(310, 10, 11, non_lethal=True)
    assert result.output_damage == 299 and result.hp_loss == 9
    assert calc_lifesteal(result.output_damage, 0.10) == 29
    assert calc_reflect(result.output_damage, 25, 0.10) == 13
    assert calc_lifesteal(2, 0.10) == calc_reflect(2, 5, 0.5) == 1


def test_poise_gates_clamps_and_status(registry):
    caster = player(80, break_value=200)
    target = enemy(85, poise_taken_mult=1.10, elem_poise_taken_mult={Element.FIRE: 0.5})
    bounded = target.model_copy(update={"wdm_min": f32(100), "wdm_max": f32(120)})
    reduced = calc_skill_poise_damage(caster, bounded, 0.5, element=Element.FIRE, registry=registry)
    assert reduced.poise_damage == 100 and reduced.raw_float < 100
    assert calc_skill_poise_damage(caster, bounded, 1, registry=registry).poise_damage == 120
    assert calc_skill_poise_damage(caster, target, 1, damage_track="true").skip_reason == "true_damage"
    assert calc_skill_poise_damage(caster, target, 1, conflict_mult=0.20).skip_reason == "conflict"
    assert calc_skill_poise_damage(caster, target.model_copy(update={"is_broken": True}), 1).skip_reason == "broken"
    dummy = build_enemy(EnemyBuildConfig(enemy_type=3), registry)
    assert dummy.stats.cri == 0 and dummy.stats.cri_dmg == f32(1.5)
    assert calc_skill_poise_damage(caster, dummy, 1).skip_reason == "no_poise"
    assert calc_counter_poise_damage(dummy, 0.07).skip_reason == "no_poise"
    for remaining, expected in ((15_000, "NORMAL"), (14_000, "STAGE1_COMBO"),
                                (5500, "CRITICAL_EXECUTE"), (0, "BROKEN")):
        assert classify_poise_status(remaining, 20_000) == expected
    assert classify_poise_status(13_000, 20_000, stage1_ratio=0.60) == "NORMAL"
    assert classify_poise_status(7000, 20_000, stage1_ratio=None) == "NORMAL"
    assert classify_poise_status(0, 0) == "NORMAL"


def test_enemy_packs_coop_and_dynamic_poise(registry):
    solo = build_enemy(EnemyBuildConfig(enemy_id=400069), registry)
    config = EnemyBuildConfig(enemy_id=400069, pack_id=1, coop_players=3, coop_tier="sub1",
                              stage_atk_mult=1.5, stage_hp_mult=0.75, stage_poise_mult=0.75)
    built = build_enemy(config, registry)
    assert (built.stats.atk, built.stats.def_, built.max_hp, built.max_poise) == (3218, solo.stats.def_, 3276018, 19500)
    assert built.enable_dynamic_toughness and len(built.dynamic_toughness_steps) == 10
    assert calc_dynamic_max_poise(20_000, 1, enable_dynamic_toughness=True) == 32000
    assert calc_dynamic_max_poise(20_000, 3, enable_dynamic_toughness=True) == 56000
    assert calc_dynamic_max_poise(20_000, 10, enable_dynamic_toughness=True) == 140000
    assert calc_dynamic_max_poise(20_000, 100, enable_dynamic_toughness=True,
                                  steps=built.dynamic_toughness_steps) == 140000
    assert calc_dynamic_max_poise(20_000, 10) == 20000
    assert calc_dynamic_max_poise(20_000, 4, enable_dynamic_toughness=True, steps={2: f32(0.5), 5: f32(1.0)}) == 30000
    assert build_enemy(config.model_copy(update={"enable_dynamic_toughness": False}), registry).enable_dynamic_toughness is False
    assert build_enemy(EnemyBuildConfig(enemy_id=310172, pack_id=310172), registry).level_pressure_enabled is False
    for id_, template in ((310370, 300071), (400094, 400084), (400063, 400063)):
        assert registry["enemies"]["enemies"][str(id_)]["species_template_id"] == template
    assert build_enemy(EnemyBuildConfig(enemy_id=400094), registry).break_duration_sec == 19
    with pytest.raises(ValueError, match="对应多个 ID"):
        build_enemy(EnemyBuildConfig(enemy_id="迅狼"), registry)
    with pytest.raises(ValueError, match="缺少物种模板"):
        build_enemy(EnemyBuildConfig(enemy_id=320001), registry)


def test_kibo_skill_and_unlock_compilation(registry):
    kibos = registry["kibos"]
    assert len(kibos["skills"]) == 608
    assert len(kibos["skill_unlocks"]) == 218 and sum(map(len, kibos["skill_unlocks"].values())) == 872
    assert kibos["skill_unlocks"]["500001"] == [
        {"pet_level": lv, "skill_level": skill} for lv, skill in ((21, 2), (41, 3), (61, 4), (81, 5))
    ]
    wolf = kibos["kibos"]["500001"]
    assert wolf["small_skills"][0] == {"slot": 1, "skill_id": 504001, "level": 1}
    assert len({skill["skill_id"] for row in kibos["kibos"].values() if row["isBattle"] for skill in row["small_skills"]}) == 176
    parry = kibos["skills"][str(wolf["break_skills"][0]["skill_id"])]
    assert parry["cool_down_ms"] == 5000 and parry["cool_down_sec"] == 5
    assert all(set(level) == {"parameters", "display_multipliers"} for level in parry["levels"].values())
    signature = kibos["skills"][str(wolf["signature_skills"][0])]
    assert signature["sp_cost"] == 100 and signature["levels"]["1"]["parameters"]
