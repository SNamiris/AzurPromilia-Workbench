"""Registry readiness and the catalog snapshot associated with it."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ap_workbench.paths import PathInput
from ap_workbench.registry.loader import RegistrySnapshot, load_registry_snapshot

from .catalog import make_catalog
from .contracts.catalog import CatalogResponse
from .presets_repo import PresetRepository


@dataclass(frozen=True)
class AppState:
    presets: PresetRepository
    frontend_built: bool
    registry: RegistrySnapshot | None = None
    catalog: JSONResponse | None = None
    registry_error: str | None = None

    def require_registry(self) -> dict[str, dict]:
        if self.registry is None:
            raise HTTPException(503, f"注册表不可用：{self.registry_error}")
        return self.registry.records


def load_state(directory: PathInput | None, presets: PresetRepository, frontend_built: bool) -> AppState:
    try:
        snapshot = load_registry_snapshot(directory)
        projection = CatalogResponse.model_validate(make_catalog(snapshot.records))
        catalog = JSONResponse(projection.model_dump(mode="json"))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        return AppState(presets, frontend_built, registry_error=str(exc))
    return AppState(presets, frontend_built, registry=snapshot, catalog=catalog)


def _get_state(request: Request) -> AppState:
    return request.app.state.workbench


State = Annotated[AppState, Depends(_get_state)]
