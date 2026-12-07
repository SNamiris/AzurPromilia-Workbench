"""Team panel and factor comparison HTTP routes."""

from fastapi import APIRouter

from ap_workbench.domain.team import TeamBuildConfig, TeamStaticSnapshot
from ap_workbench.engine.stats.kibo import build_kibo, calc_crown_aptitude
from ap_workbench.engine.stats.team import build_team, compare_factors

from ..contracts.common import INVALID_INPUT, UNAVAILABLE, CrownAptitude
from ..contracts.panel import ComparisonResponse, PanelResponse, SlotExtras
from ..state import State

router = APIRouter(prefix="/api/panel", tags=["panel"], responses=INVALID_INPUT | UNAVAILABLE)


def _slot_extras(
    config: TeamBuildConfig, snapshot: TeamStaticSnapshot, registry, include_offline: bool,
) -> list[SlotExtras]:
    extras = []
    for slot, result in zip(config.slots, snapshot.slots):
        crown, offline = None, None
        if slot.kibo:
            score, label = calc_crown_aptitude(slot.kibo.pet_id, slot.kibo.potentials, registry)
            crown = CrownAptitude(score=score, label=label)
            if include_offline and result.kibo.in_party:
                offline_kibo = build_kibo(slot.kibo.model_copy(update={"in_party": False, "enable_factors": False}),
                                          registry)
                offline = offline_kibo.stage1
                starsoul_prefix = f"kibo:{result.kibo.pet_id}:starsoul:"
                for item in offline_kibo.out_modifiers.contributions:
                    if item.source.startswith(starsoul_prefix) and item.attr_id in (2229, 230):
                        offline.add_display_green(229 if item.attr_id == 2229 else 230, item.value, item.source)
                for item in result.kibo.stage1.display_green_contributions:
                    if not item.source.startswith(starsoul_prefix):
                        offline.add_display_green(item.attr_id, item.value, item.source)
        extras.append(SlotExtras(crown_aptitude=crown, kibo_offline_stage1=offline))
    return extras


@router.post("/evaluate", response_model=PanelResponse)
def evaluate(config: TeamBuildConfig, state: State, include_offline: bool = True):
    data = state.require_registry()
    snapshot = build_team(config, data)
    return {**snapshot.model_dump(), "slot_extras": _slot_extras(config, snapshot, data, include_offline)}


@router.post("/compare-factors", response_model=ComparisonResponse)
def compare(config: TeamBuildConfig, state: State, include_offline: bool = True):
    data = state.require_registry()
    report = compare_factors(config, data)
    return {**report.model_dump(), "slot_extras": _slot_extras(config, report.enabled, data, include_offline)}
