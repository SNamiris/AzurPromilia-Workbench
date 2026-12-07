"""Health, catalog and skill descriptions."""

from fastapi import APIRouter, Query

from ap_workbench.engine.stats.hero import get_skill_info

from ..catalog import plain_text, skill_text
from ..contracts.catalog import CatalogResponse, SkillResponse
from ..contracts.common import INVALID_INPUT, UNAVAILABLE, HealthResponse
from ..state import State

router = APIRouter(prefix="/api", tags=["metadata"])


@router.get("/health", response_model=HealthResponse)
def health(state: State):
    registry = state.registry
    return HealthResponse(
        status="ok",
        data_version=registry.data_version if registry else None,
        schema_version=registry.schema_version if registry else None,
        registry_ready=registry is not None,
        frontend_built=state.frontend_built,
    )


@router.get("/catalog", response_model=CatalogResponse, responses=UNAVAILABLE)
def get_catalog(state: State):
    state.require_registry()
    return state.catalog


@router.get(
    "/heroes/{hero_id}/skills/{skill_id}",
    response_model=SkillResponse,
    responses=INVALID_INPUT | UNAVAILABLE,
)
def get_skill(hero_id: str, skill_id: int, state: State, level: int = Query(11, ge=1, le=12)):
    row = get_skill_info(hero_id, skill_id, level, state.require_registry())
    return {**row, "description": skill_text(row), "detail": plain_text(row["detail"])}
