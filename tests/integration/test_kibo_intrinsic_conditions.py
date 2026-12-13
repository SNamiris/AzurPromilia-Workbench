"""Verify enemy conditions, signed scaling, and repeated Q contacts against the compiled rules."""

from copy import deepcopy

import pytest

from ap_workbench.domain.common import Element
from ap_workbench.domain.effects import ConversionSpec
from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.stats import PanelStats, Stage1Bucket
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.engine.stats.stage3 import eval_conversion
from ap_workbench.engine.stats.team import build_team


def party(pet, hero=109002):
    return TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": hero}, "kibo": {"pet_id": pet}}]})


def config(script, **enemy):
    return RotationConfig(script=script, kibo_auto_skill_mode="OFF", enemy=enemy)


@pytest.mark.parametrize("pet", [500095, 500096, 500213, 500354, 500355, 500602, 500817, 500818, 500819, 500820])
def test_vulnerability_is_one_signed_base_stat_conversion(registry, pet):
    team = party(pet)
    slot = build_team(team, registry).slots[0]
    key = str(pet * 100 + 1)
    book = registry["kibos"]
    for level, rule in book["intrinsic_skills"][key].items():
        trigger, = [t for t in rule["triggers"] if t["active"]]
        effect, = trigger["effects"]
        spec = ConversionSpec.model_validate(effect)
        assert spec.source_stage == "stage1_base"
        values, = [p["values"] for p in book["skills"][key]["levels"][level]["parameters"]
                   if p["values"].get("8", 0) < 0 and p["values"]["2"] < 0]
        for amount in (0, 100, 26000):
            live = PanelStats(atk=9999, mastery=9999)
            base = Stage1Bucket(**{spec.source_stat: amount})
            buff = eval_conversion(spec, live, source_stage1=base)
            expected = max(values["2"], values["8"] + amount * values["1"] / 10000) / 10000
            assert buff.value == pytest.approx(expected)
            assert buff.stack_rule == "unique_team_source"
    prefix = f"kibo_skill_{key}_elem_dmg_down_"
    def debuffs(script):
        final = simulate_rotation(team, config(script), registry).steps[-1]
        return [b for b in final.enemy_state.active_debuffs if b.id.startswith(prefix)]

    assert not debuffs("e w(4)")
    buff, = debuffs("q w(4)")
    assert buff.stacks == 1
    attr = slot.kibo.stage1.mastery if pet in (500354, 500355, 500817, 500818) else slot.kibo.stage1.atk
    slope = 0.00004 if pet in (500354, 500355, 500817, 500818) else 0.00002308
    assert buff.value == pytest.approx(max(-0.075, -0.015 - attr * slope))
    # Poison continues after the last direct contact. It must not maintain the fog debuff.
    assert not debuffs("q w(21)")


def test_two_copies_refresh_same_vulnerability(registry):
    team = party(500095)
    team.slots.append(party(500095, 101014).slots[0])
    result = simulate_rotation(team, config("q w(1) 2! q w(1)"), registry)
    assert not result.legality.warnings
    debuff, = result.steps[-1].enemy_state.active_debuffs
    assert debuff.id == "kibo_skill_50009501_elem_dmg_down_9" and debuff.stacks == 1


def test_smoke_tongue_increases_subsequent_dark_hits_without_changing_resources(registry):
    team = party(500095, 101014)
    axis = config("q w(0.5) [a1 e r q w(16)]")
    # Keep the same source and base vulnerability, suppress only the incremental slope.
    book = registry["kibos"]
    rules = deepcopy(book["intrinsic_skills"]["50009501"])
    for rule in rules.values():
        rule["triggers"][0]["effects"][0]["slope"] = 0
    control = registry | {"kibos": book | {"intrinsic_skills": book["intrinsic_skills"] | {"50009501": rules}}}
    old = simulate_rotation(team, axis, control)
    new = simulate_rotation(team, axis, registry)
    assert new.legality == old.legality == preprocess_rotation(team, axis, registry).legality
    assert new.legality.loop.status == "failed"
    assert [(w.original_step, w.code) for w in new.legality.warnings] == [(6, "cooldown"), (6, "energy")]
    assert [s.team_marks_after for s in old.steps] == [s.team_marks_after for s in new.steps]
    assert old.steps[1].step_settlement == new.steps[1].step_settlement
    # Both runs use the same shifted coffin volleys. Only the vulnerability slope changes.
    assert (old.summary.total_damage, new.summary.total_damage) == (18552, 18594)
    assert new.summary.duration_sec == old.summary.duration_sec
    pairs = list(zip((hit for s in old.steps for hit in s.step_settlement.breakdown),
                     (hit for s in new.steps for hit in s.step_settlement.breakdown), strict=True))
    assert any(a.damage < b.damage for a, b in pairs)
    assert all(a.damage <= b.damage and a.tags == b.tags for a, b in pairs)


@pytest.mark.parametrize(("elements", "bonus"), [([Element.DARK], 0.14), ([Element.WATER], 0),
                                                 ([Element.WATER, Element.DARK], 0.14)])
def test_radiant_pupil_checks_defender_not_hit_element(registry, elements, bonus):
    result = simulate_rotation(party(500313), config("q w(3)", elements_override=elements), registry)
    assert result.steps[-1].kibo_state.stage3_live.dmg_up == pytest.approx(bonus)
    assert result.steps[-1].active_hero_state.stage3_live.dmg_up == 0


@pytest.mark.parametrize(("pet", "start", "duration"), [
    (500072, 68 / 60, 4), (501017, 68 / 60, 4), (500356, 109 / 60, 5), (501018, 109 / 60, 5),
    (500871, 1.943333333, 2),
])
def test_freeze_only_on_dash_large_icicle_or_fifth_stack(registry, pet, start, duration):
    result = simulate_rotation(party(pet), config("q w(1) w(1) w(1) w(4)"), registry)
    times = [s.enemy_state.freeze_remaining_sec for s in result.steps]
    assert times == pytest.approx([0, 0, start + duration - 2.01, start + duration - 3.01, 0])
    if pet == 500871:
        assert len(result.steps[2].enemy_state.active_debuffs) == 5


def test_freeze_lockout_is_shared_for_the_single_enemy(registry):
    team = party(500871)
    team.slots.append(party(500871, 101014).slots[0])
    result = simulate_rotation(team, config("q w(4) 2! q w(2.5)"), registry)
    assert not result.legality.warnings
    assert result.steps[-1].enemy_state.freeze_remaining_sec == 0


def test_hit_filters_have_matching_contacts_on_every_species_sharing_a_signature(registry):
    rules = registry["kibos"]["intrinsic_skills"]
    for owner, actions in registry["actions"]["kibos"].items():
        signature = actions["q"]
        for level in rules.get(str(signature["skill_id"]), {}).values():
            for trigger in level["triggers"]:
                condition = trigger["condition"] or {}
                if trigger["active"] and isinstance(condition, dict) and "hit_tag" in condition:
                    assert any(condition["hit_tag"] in h["tags"] for h in signature["hits"]), owner


@pytest.mark.parametrize(("stage", "value"), [(0, -0.008), (5, -0.016)])
def test_dark_nebula_stacks_only_on_vortex_and_expires_after_last_contact(registry, stage, value):
    team = party(500220)
    team.slots[0].kibo.starsoul_stage = stage
    result = simulate_rotation(team, config("q w(2) w(0.25) w(1.5) w(11.75)"), registry)
    statuses = [[b for b in s.enemy_state.active_debuffs if b.id == "kibo_skill_50022001_elem_dmg_down_9"]
                for s in result.steps]
    assert not statuses[1] and not statuses[-1]
    first, = statuses[2]
    last, = statuses[3]
    assert first.stacks == 1 and last.stacks == 10
    assert first.value == pytest.approx(value)
    # The 224f explosion must not prolong the vulnerability beyond the 200f vortex.
    assert last.remaining_sec == pytest.approx(200 / 60 + 12 - 3.76)
