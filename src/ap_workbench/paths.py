"""Resolve read-only assets and the writable user library in one place."""

import os
import sys
from importlib.resources import files
from pathlib import Path

PathInput = str | os.PathLike[str]
APP_DATA_NAME = "AzurPromilia-Workbench"


def checkout_root() -> Path | None:
    package = Path(__file__).resolve().parent
    source = package.parent
    root = source.parent
    if source.name == "src" and (root / "pyproject.toml").is_file():
        return root
    return None


def _override(path: PathInput | None, env: str | None = None) -> Path | None:
    value = path if path is not None else os.environ.get(env) if env else None
    return Path(value).expanduser().resolve() if value else None


def _assets(name: str) -> Path:
    root = checkout_root()
    if root is not None:
        return root / "data" / name
    asset = Path(files(__package__).joinpath("_assets", name))
    if not asset.is_dir():
        raise FileNotFoundError(f"缺少安装包内置资源：{asset}")
    return asset


def registry_dir(path: PathInput | None = None) -> Path:
    return _override(path, "APW_REGISTRY_DIR") or _assets("registry")


def builtin_presets_dir(path: PathInput | None = None) -> Path:
    return _override(path) or _assets("presets")


def user_presets_dir(path: PathInput | None = None) -> Path:
    explicit = _override(path, "APW_PRESETS_DIR")
    if explicit is not None:
        return explicit
    root = checkout_root()
    if root is not None:
        return root / ".local" / "presets"

    home = Path.home()
    if sys.platform == "win32":
        app_data = _override(None, "LOCALAPPDATA") or home / "AppData" / "Local"
    elif sys.platform == "darwin":
        app_data = home / "Library" / "Application Support"
    else:
        xdg = Path(os.environ.get("XDG_DATA_HOME", ""))
        app_data = xdg if xdg.is_absolute() else home / ".local" / "share"
    return app_data / APP_DATA_NAME / "presets"


def rules_dir(path: PathInput | None = None) -> Path:
    explicit = _override(path, "APW_RULES_DIR")
    if explicit is not None:
        return explicit
    root = checkout_root()
    if root is None:
        raise ValueError("安装版编译注册表需要指定 --rules-dir 或 APW_RULES_DIR")
    return root / "data" / "rules"


def web_dist_dir(path: PathInput | None = None) -> Path | None:
    explicit = _override(path, "APW_WEB_DIST_DIR")
    if explicit is not None:
        return explicit
    root = checkout_root()
    return root / "web" / "dist" if root is not None else None
