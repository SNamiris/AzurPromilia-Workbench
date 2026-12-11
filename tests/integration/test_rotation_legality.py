"""Exercise legality checks and loop metrics through the rotation service."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation


def party(hero_id=109002, *, pet_id=None):
    slot = {"hero": {"hero_id": hero_id}}
    if pet_id is not None:
        slot["kibo"] = {"pet_id": pet_id}
    return TeamBuildConfig.model_validate({"slots": [slot]})


def rotation(script):
    return RotationConfig(script=script, kibo_auto_skill_mode="OFF", enemy={"enemy_type": 3})


def with_xiaer_actions(registry, **override):
    catalog = registry["actions"]
    heroes = catalog["heroes"]
    xiaer = heroes["109002"]
    updated = xiaer | {"actions": xiaer["actions"] | override, "transitions": []}
    return registry | {"actions": catalog | {"heroes": heroes | {"109002": updated}}}


def test_full_initial_energy_and_two_charges_produce_no_first_cast_warning(registry):
    build = party(109001, pet_id=500137)
    config = rotation("e e e r r q q w(4)")
    preview = preprocess_rotation(build, config, registry)
    result = simulate_rotation(build, config, registry)
    assert preview.legality == result.legality
    assert result.legality.loop is None

    warnings = result.legality.warnings
    assert [(item.original_step, item.action, item.code) for item in warnings] == [
        (3, "e", "cooldown"), (5, "r", "energy"), (7, "q", "cooldown"), (7, "q", "energy"),
    ]
    assert all(item.round is None for item in warnings)
    for item in warnings:
        if item.code == "cooldown":
            assert item.remaining_cd_sec > 0
        else:
            assert 0 <= item.energy < item.energy_cost == 100
    assert [step.action for step in result.steps[:7]] == ["e", "e", "e", "r", "r", "q", "q"]
    assert result.steps[4].step_settlement.step_total_dmg == 0


def test_unavailable_kibo_ultimate_contributes_no_timed_damage(registry):
    build = party(pet_id=500042)
    config = rotation("q w(1) q w(5)")
    result = simulate_rotation(build, config, registry)
    first_cast = simulate_rotation(build, rotation("q w(6.01)"), registry)
    preview = preprocess_rotation(build, config, registry)

    assert [(item.original_step, item.code) for item in result.legality.warnings] == [
        (3, "cooldown"), (3, "energy"),
    ]
    assert result.legality == preview.legality
    assert result.summary.duration_sec == first_cast.summary.duration_sec
    assert result.summary.total_damage == first_cast.summary.total_damage > 0
    assert len([event for step in result.steps for event in step.parallel_events_settled
                if event.type == "kibo_hit"]) == 3


def test_hit_recovery_refills_both_energy_pools(registry):
    build = party(pet_id=500137)
    config = rotation("q r a1 r w(24) q")
    ordinary = preprocess_rotation(build, config, registry)
    assert [(item.original_step, item.action, item.code) for item in ordinary.legality.warnings] == [
        (4, "r", "energy"), (6, "q", "energy"),
    ]

    recharge = {"hero_bp": 1_000_000, "kibo_bp": 1_000_000, "source": 1, "interval_ms": 0}
    charged = with_xiaer_actions(registry, a1={"full_duration": 0.5, "hits": [
        {"t": 0.25, "mult": 1, "energy": recharge},
    ]})
    assert preprocess_rotation(build, config, charged).legality.warnings == []


def test_ruby_ultimate_shot_chain_restores_energy_before_the_next_cast(registry):
    result = preprocess_rotation(party(103002), rotation("r a*12 r"), registry)
    warning, = result.legality.warnings
    assert (warning.original_step, warning.action, warning.code) == (3, "r", "energy")
    assert warning.energy == pytest.approx(13.805708)


def test_luluka_direct_heavy_defaults_to_late_wave_recovery(registry):
    build = TeamBuildConfig.model_validate({"slots": [
        {"hero": {"hero_id": 108002, "grade": 4}, "kibo": {"pet_id": 500137}},
    ]})
    result = preprocess_rotation(build, rotation("q r z w(24) q"), registry)
    warning, = result.legality.warnings
    assert (warning.original_step, warning.action, warning.code) == (5, "q", "energy")
    assert warning.energy == pytest.approx(9 * 2.96)


def test_legal_loop_closes_and_energy_deficit_is_located_on_second_round(registry):
    build = party()
    closed = preprocess_rotation(build, rotation("[e w(20)]"), registry)
    assert closed.legality.warnings == []
    assert closed.legality.loop.status == "closed"
    assert closed.legality.loop.period_rounds == 1

    failed = simulate_rotation(build, rotation("[r w(16)]"), registry)
    assert failed.legality.loop.status == "failed"
    assert failed.legality.loop.rounds_checked == 2
    warning, = failed.legality.warnings
    assert (warning.original_step, warning.round, warning.action, warning.code) == (1, 2, "r", "energy")
    assert failed.summary.segment_dps.loop is None


@pytest.mark.parametrize(("factors", "cooldown"), [
    ((533042,), 19.968),
    ((533042, 533041), 16.944),
    ((533042, 533041, 533040), 14.928),
])
def test_kibo_ultimate_loop_uses_summed_client_cooldown_modifiers(registry, factors, cooldown):
    build = party(pet_id=500042)
    build.slots[0].kibo.factors = dict(enumerate(factors, start=2))
    kibos = registry["kibos"]
    skills = kibos["skills"]
    skill = skills["50004202"]
    assert skill["cool_down_sec"] == 24
    # Isolate the cooldown in a repeating Q-only axis by removing the energy cost.
    custom = registry | {"kibos": kibos | {"skills": skills | {"50004202": skill | {"sp_cost": 0}}}}

    early = rotation(f"[q w({cooldown - 0.02:.3f})]")
    preview = preprocess_rotation(build, early, custom)
    failed = simulate_rotation(build, early, custom)
    assert preview.legality == failed.legality
    warning, = failed.legality.warnings
    assert (warning.round, warning.action, warning.code) == (2, "q", "cooldown")
    assert warning.remaining_cd_sec == pytest.approx(0.01, abs=2e-6)
    assert failed.summary.segment_dps.loop is None

    ready = simulate_rotation(build, rotation(f"[q w({cooldown - 0.01:.3f})]"), custom)
    assert ready.legality.warnings == []
    assert ready.summary.segment_dps.loop.dps > 0


def test_hero_skill_sums_equipment_reduction_and_action_specific_reduction(registry):
    build = TeamBuildConfig.model_validate({"slots": [{
        "hero": {"hero_id": 112002, "grade": 1},
        "equips": {"pieces": [{"equip_id": 1461411, "level": 15}]},
    }]})
    preview = preprocess_rotation(build, rotation("e e"), registry)
    warning, = preview.legality.warnings
    assert (warning.original_step, warning.action, warning.code) == (2, "e", "cooldown")
    second_cast = preview.annotated_steps[1].time_range[0]
    # The quality-5 accessory gives 10% and the first star bond gives another 16% on E.
    assert second_cast + warning.remaining_cd_sec == pytest.approx(17.760)


def test_moyin_ultimate_refreshes_skill_charges(registry):
    build = party(109001)
    passed = preprocess_rotation(build, rotation("e e r e"), registry)
    assert passed.legality.warnings == []


def test_energy_data_gap_does_not_prove_a_later_cast_conflict(registry):
    build = party()
    custom = with_xiaer_actions(registry, a1={
        "full_duration": 0.5, "energy_incomplete": True, "hits": [{"t": 0.25, "mult": 1}],
    })
    result = simulate_rotation(build, rotation("[r a1 r]"), custom)
    assert result.legality.loop.status == "undetermined"
    assert [(warning.original_step, warning.code) for warning in result.legality.warnings] == [
        (2, "incomplete_energy_data"), (3, "energy"),
    ]
    assert result.summary.segment_dps.loop is None


def test_five_round_metric_excludes_opening_and_settles_tails_at_each_boundary(registry):
    build = party()
    custom = with_xiaer_actions(
        registry,
        z={"full_duration": 0.5, "hits": [{"t": 0.25, "mult": 0.5}]},
        a1={"full_duration": 0.17, "hits": [
            {"t": 0.1, "mult": 1}, {"t": 0.2, "mult": 0.25, "detached": True, "launch_t": 0.1},
        ]},
        a2={"full_duration": 0.4, "hits": [{"t": 0.2, "mult": 3}]},
    )

    def simulate(script):
        return simulate_rotation(build, rotation(script), custom)

    result = simulate("z [a1] a2")
    opening = simulate("z a1").summary.total_damage
    with_tail = simulate("z a1 w(1)").summary.total_damage
    one_loop = simulate("a1 w(1)").summary.total_damage
    suffix = simulate("a2").summary.total_damage
    assert with_tail > opening
    assert result.summary.total_damage == with_tail + suffix
    assert result.legality.warnings == []
    assert result.legality.loop.status == "undetermined"
    assert result.legality.loop.rounds_checked == 5

    segments = result.summary.segment_dps
    for segment, damage, duration in (
        (segments.opening, opening, 0.67),
        (segments.single_loop, with_tail, 0.7),
        (segments.loop, one_loop * 4, 0.68),
    ):
        assert segment.damage == damage
        assert segment.duration_sec == pytest.approx(duration)
        assert segment.dps == pytest.approx(damage / duration)
