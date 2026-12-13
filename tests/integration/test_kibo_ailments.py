"""Periodic effects share one target clock, including casts already expanded in the blueprints."""

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.rotation.timeline import _Context, _Timeline
from ap_workbench.engine.stats.team import build_team


def party(*pets):
    return TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": hero}, "kibo": {"pet_id": pet}} for hero, pet in zip((109002, 101010, 107002), pets)
    ]})


def clock(registry, *pets, mode="non_crit"):
    team = party(*pets)
    config = RotationConfig(script="", kibo_auto_skill_mode="OFF", crit_mode=mode)
    return _Timeline(team, config, registry, build_team(team, registry), damage=True)


def advance(t, end):
    t._advance(end, include_boundary=True)


@pytest.mark.parametrize(("pet", "element", "chance", "effect", "count", "ratio"), [
    (500214, Element.FIRE, 1000, "burn", 16, 0.04),
    (500095, Element.DARK, 3000, "curse", 6, 0.04),
    (500896, Element.WOOD, 1500, "poison", 30, 0.004),
])
def test_damage_trigger_threshold_snapshot_and_expiration(registry, pet, element, chance, effect, count, ratio):
    t = clock(registry, pet)
    ctx = _Context(t.kibo, "q", element)
    t.random.randrange = lambda n: chance
    t._hit({"mult": 1}, ctx)
    assert not t.ailments.layers
    t.random.randrange = lambda n: chance - 1
    t._hit({"mult": 1, "tags": ["dot"]}, ctx)
    assert not t.ailments.layers
    t._hit({"mult": 1}, ctx)
    layer, = t.ailments.layers
    assert layer.effect == effect
    original_atk = layer.attacker.stats.atk
    t.actors[t.kibo].panel.atk = 10000
    t.finish_damage()
    assert not t.ailments.layers
    records = [h for h in t.settlement.breakdown if effect in h.tags]
    assert len(records) == count
    assert all(h.base_damage == pytest.approx(original_atk * ratio) for h in records[:count-1])
    if effect == "poison":
        assert all(h.def_mult == 1 and h.track == "normal" for h in records)
    if effect == "curse":
        assert [x.t for x in t.parallel] == [2, 4, 6, 8, 10, 10]
        assert records[-1].base_damage == pytest.approx(original_atk * 0.12)
        assert "terminal" in records[-1].tags
    else:
        assert [x.t for x in t.parallel] == list(range(1, count+1))


def test_curse_refresh_preserves_cadence_without_double_finisher(registry):
    t = clock(registry, 500095, 500096)
    t.random.randrange = lambda n: 0
    t._hit({"mult": 1}, _Context((1, True), "q", Element.DARK))
    advance(t, 3)
    t._hit({"mult": 1}, _Context((2, True), "q", Element.DARK))
    t.finish_damage()
    assert [(x.slot, x.t) for x in t.parallel] == [(1, 2), (2, 4), (2, 6), (2, 8), (2, 10), (2, 12), (2, 13)]
    assert sum("terminal" in h.tags for h in t.settlement.breakdown) == 1


def test_plant_toxin_requires_wood_and_obeys_half_second_gate(registry):
    t = clock(registry, 500896)
    t.random.randrange = lambda n: 0
    ctx = _Context(t.kibo, "qs1", Element.WOOD)
    t._hit({"mult": 1}, _Context(t.kibo, "qs1", Element.FIRE))
    assert not t.ailments.layers
    for n in range(12):
        advance(t, n/2)
        t._hit({"mult": 1}, ctx)
        advance(t, n/2 + 0.499)
        t._hit({"mult": 1}, ctx)
        layer, = t.ailments.layers
        assert layer.stacks == min(n+1, 9)
        assert layer.until == n/2 + 30
    t.finish_damage()
    assert not t.ailments.layers


def test_fog_and_passive_poison_count_only_layers_of_their_own_element(registry):
    t = clock(registry, 500602, 500896)
    t._cast_kibo(t.kibo, t.actors[t.kibo].actions["q"], "q", "kibo_hit")
    advance(t, 5.7)
    fog, = t.ailments.layers
    assert fog.stacks == 9 and fog.effect == "fog_poison" and t.ailments.has("poison")
    assert fog.until == pytest.approx(35 + 40/60)
    assert [hit.base_damage for hit in t.settlement.breakdown if "fog_poison" in hit.tags] == pytest.approx(
        [fog.attacker.stats.atk * fog.mult * n for n in (2, 4, 6, 8, 9)])
    t.random.randrange = lambda n: 0
    t._hit({"mult": 1}, _Context((2, True), "qs1", Element.WOOD))
    assert {v.id: v.stacks for v in t.ailments.views(t.t, True)} == {"dot:fog_poison": 9, "dot:poison": 1}
    advance(t, 35.68)
    passive, = t.ailments.layers
    assert passive.effect == "poison" and passive.context.unit == (2, True)
    t.finish_damage()
    assert not t.ailments.layers
    assert any(e.slot == 2 and e.type == "kibo_dot" for e in t.parallel)


@pytest.mark.parametrize(("mode", "count"), [("non_crit", 0), ("crit", 3)])
def test_steel_tail_critical_only_shared_cap_and_shadow_dance(registry, mode, count):
    t = clock(registry, 500129, 500573, mode=mode)
    other = _Context((2, True), "qs1", Element.DARK)

    def bonus():
        return float(t._combatant(other.unit, other, ()).stats.cri_dmg)

    before = bonus()
    for _ in range(5):
        t._hit({"mult": 1}, _Context(t.kibo, "q", Element.WATER))
    assert sum(v.stacks for v in t.ailments.layers) == count
    assert bonus() == pytest.approx(before + (0.22 if count else 0))
    t.finish_damage()
    assert len(t.parallel) == (30 if count else 0) and bonus() == before


def test_authored_bleed_enables_partner_passive_without_second_schedule(registry):
    t = clock(registry, 500574, 500129, mode="crit")
    ctx = _Context((1, True), "q", Element.DARK)
    t._cast_kibo(ctx.unit, t.actors[ctx.unit].actions["q"], "q", "kibo_hit")
    advance(t, 2.26)
    assert not t.ailments.has("bleed")
    advance(t, 2.27)
    assert t.ailments.has("bleed")
    for _ in range(2):
        t._hit({"mult": 1}, _Context((2, True), "q"))
    bleed, = t.ailments.layers
    assert bleed.stacks == 3
    t.finish_damage()
    records = [h for h in t.settlement.breakdown if "bleed" in h.tags]
    assert len(records) == 30
    assert records[0].base_damage == pytest.approx(bleed.attacker.stats.atk * bleed.mult * 3)
    assert not t.ailments.layers


def test_existing_burn_and_fire_body_share_one_layer(registry):
    t = clock(registry, 500814)
    t.random.randrange = lambda n: 0
    t._cast_kibo(t.kibo, t.actors[t.kibo].actions["small_skills"][0], "qs1", "kibo_auto_hit")
    advance(t, 5)
    layer, = t.ailments.layers
    assert layer.effect == "burn"
    t.finish_damage()
    times = [event.t for event in t.parallel if event.type=="kibo_dot" or event.t > 5]
    assert len(times) == len(set(times))
    assert all(b-a >= 0.999999 for a,b in zip(times, times[1:]))


@pytest.mark.parametrize("branch", range(4))
def test_chaos_draws_exactly_one_status_on_successful_q(registry, branch):
    t = clock(registry, 500220)
    t.random.choice = lambda choices: choices[branch]
    ctx = _Context(t.kibo, "q")
    t.random.randrange = lambda n: 2000
    t._event("on_cast", ctx)
    t.random.randrange = lambda n: 1999
    t._event("on_cast", _Context(t.kibo, "qs1"))

    def states():
        return [t.ailments.has("bleed"), t.ailments.has("poison"), t.freeze_until > t.t,
                any(b.spec.stat_channel == "paralysis" for b in t.buffs.values())]

    assert not any(states())
    t._event("on_cast", ctx)
    assert states() == [i==branch for i in range(4)]
    t._event("on_cast", ctx)
    assert len(t.ailments.layers) == int(branch < 2)
    advance(t, 31)
    assert not any(states())


@pytest.mark.parametrize(("pet","wait"), [(500575,"2.94"),(500574,"3.256666667"),(500602,"1.656666667")])
def test_opening_includes_status_tick_exactly_on_cutoff(registry, pet, wait):
    team = party(pet)
    config = RotationConfig(script=f"q [w({wait})]", crit_mode="non_crit", kibo_auto_skill_mode="OFF")
    result = simulate_rotation(team, config, registry)
    manual = simulate_rotation(team, config.model_copy(update={"script":f"q w({wait})"}), registry)
    assert result.summary.segment_dps.opening.damage == result.summary.total_damage == manual.summary.total_damage
    assert sum("dot" in hit.tags for hit in manual.steps[-1].step_settlement.breakdown) == 1


@pytest.mark.parametrize("pet", [500129, 500095, 500220])
@pytest.mark.parametrize("mode", ["expected", "non_crit", "crit"])
def test_idle_random_passive_does_not_block_hero_only_cycle(registry, pet, mode):
    config = RotationConfig(script="[e w(20)]", kibo_auto_skill_mode="OFF", crit_mode=mode, enemy={"enemy_type":3})
    result = simulate_rotation(party(pet), config, registry)
    assert result.legality.loop.status == "closed"
    assert result.legality.loop.period_rounds == 1


def test_real_probability_rolls_prevent_claiming_closure(registry):
    t = clock(registry, 500095)
    t.random.randrange = lambda n: 9999
    t._hit({"mult": 1}, _Context(t.kibo, "qs1", Element.DARK))
    assert t.proc_rolls == 1 and not t.ailments.layers


@pytest.mark.parametrize("pet", [500129, 500214, 500095, 500896, 500220, 500574])
def test_status_replay_is_reproducible_and_mask_preserves_energy_and_marks(registry, pet):
    team = party(pet)
    config = RotationConfig(script="[q w(4) a1 e r w(6)]", crit_mode="crit", kibo_auto_skill_mode="AUTO_CD")
    preview = preprocess_rotation(team, config, registry)
    result = simulate_rotation(team, config, registry)
    hidden = simulate_rotation(team, config.model_copy(update={"include_kibo_damage": False}), registry)
    assert preview.legality == result.legality == hidden.legality
    assert result.legality.loop.status == "failed"
    assert result.summary.kibo_dmg > 0 and hidden.summary.kibo_dmg == 0
    assert result.summary.total_damage - hidden.summary.total_damage == result.summary.kibo_dmg
    for row, step, masked in zip(preview.annotated_steps, result.steps, hidden.steps, strict=True):
        assert row.team_marks_after == step.team_marks_after == masked.team_marks_after
        assert row.enemy_poise_after == step.enemy_state.poise == masked.enemy_state.poise
        assert step.enemy_state.active_debuffs == masked.enemy_state.active_debuffs
