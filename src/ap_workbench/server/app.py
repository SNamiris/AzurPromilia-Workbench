"""Create the local HTTP application and optionally host the built frontend."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from ap_workbench import paths

from .errors import install_error_handlers
from .presets_repo import PresetRepository
from .routers import metadata, panel, presets, rotation
from .state import load_state


def create_app(
    registry_dir: paths.PathInput | None = None,
    presets_dir: paths.PathInput | None = None,
    web_dist_dir: paths.PathInput | None = None,
    *,
    builtin_presets_dir: paths.PathInput | None = None,
    offline: bool = False,
) -> FastAPI:
    """Use offline mode to export OpenAPI without loading filesystem assets."""
    app = FastAPI(title="蓝色星原 · 战斗与配装")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    install_error_handlers(app)
    for router in (metadata.router, panel.router, presets.router, rotation.router):
        app.include_router(router)
    if offline:
        return app

    dist = paths.web_dist_dir(web_dist_dir)
    frontend_built = dist is not None and (dist / "index.html").is_file()
    repository = PresetRepository(paths.builtin_presets_dir(builtin_presets_dir), paths.user_presets_dir(presets_dir))
    app.state.workbench = load_state(registry_dir, repository, frontend_built)
    if frontend_built:
        _mount_frontend(app, dist)
    return app


def _mount_frontend(app, dist):
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")

    @app.get("/{path:path}", include_in_schema=False)
    def serve_spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "接口不存在")
        candidate = (dist / path).resolve()
        if candidate.is_relative_to(dist) and candidate.is_file():
            return FileResponse(candidate)
        if not candidate.is_relative_to(dist) or candidate.suffix:
            raise HTTPException(404, "静态文件不存在")
        return FileResponse(dist / "index.html")
