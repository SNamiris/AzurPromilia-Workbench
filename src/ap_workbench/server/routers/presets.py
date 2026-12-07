"""Lists and documents for the builtin and user preset libraries."""

from fastapi import APIRouter, Response

from ap_workbench.engine.stats.global_bonuses import validate_global_ids

from ..contracts.common import BAD_REQUEST, INVALID_INPUT, NOT_FOUND, UNAVAILABLE
from ..contracts.presets import PresetInput, PresetKind, PresetResponse, PresetSummaryResponse
from ..state import State

router = APIRouter(
    prefix="/api/presets", tags=["presets"], responses=BAD_REQUEST | INVALID_INPUT | UNAVAILABLE,
)


@router.get("/{kind}", response_model=list[PresetSummaryResponse])
def list_presets(kind: PresetKind, state: State):
    return state.presets.list(kind, state.require_registry())


@router.get("/{kind}/{name:path}", response_model=PresetResponse, responses=NOT_FOUND)
def get_preset(kind: PresetKind, name: str, state: State):
    document = state.presets.read(kind, name, state.require_registry)
    if kind == "globals":
        validate_global_ids(document.config, state.require_registry()["globals"])
    return document


@router.put("/{kind}/{name:path}", response_model=PresetResponse)
def put_preset(kind: PresetKind, name: str, body: PresetInput, state: State, create_only: bool = False):
    return state.presets.save(kind, name, body, state.require_registry, create_only=create_only)


@router.delete("/{kind}/{name:path}", status_code=204, response_class=Response, responses=NOT_FOUND)
def delete_preset(kind: PresetKind, name: str, state: State):
    state.presets.delete(kind, name)
    return Response(status_code=204)
