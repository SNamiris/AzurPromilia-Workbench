from pathlib import Path

import pytest

from ap_workbench import paths


def test_checkout_precedence_and_lazy_user_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "checkout_root", lambda: tmp_path)
    for key in ("APW_PRESETS_DIR", "APW_REGISTRY_DIR", "APW_RULES_DIR", "APW_WEB_DIST_DIR"):
        monkeypatch.delenv(key, raising=False)
    assert paths.registry_dir() == tmp_path / "data" / "registry"
    assert paths.rules_dir() == tmp_path / "data" / "rules"
    assert paths.builtin_presets_dir() == tmp_path / "data" / "presets"
    assert paths.web_dist_dir() == tmp_path / "web" / "dist"
    assert paths.user_presets_dir() == tmp_path / ".local" / "presets"
    assert not paths.user_presets_dir().exists()
    monkeypatch.setenv("APW_PRESETS_DIR", str(tmp_path / "env"))
    assert paths.user_presets_dir() == tmp_path / "env"
    assert paths.user_presets_dir(tmp_path / "option") == tmp_path / "option"
    assert paths.builtin_presets_dir() == tmp_path / "data" / "presets"


@pytest.mark.parametrize(("platform", "relative"), [
    ("win32", "appdata"), ("linux", "xdg"), ("darwin", "Library/Application Support"),
])
def test_installed_path_selection(tmp_path, monkeypatch, platform, relative):
    monkeypatch.setattr(paths, "checkout_root", lambda: None)
    monkeypatch.setattr(paths, "files", lambda _: tmp_path)
    monkeypatch.setattr(paths.sys, "platform", platform)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    for key in ("APW_PRESETS_DIR", "APW_REGISTRY_DIR", "APW_RULES_DIR", "APW_WEB_DIST_DIR"):
        monkeypatch.delenv(key, raising=False)
    registry = tmp_path / "_assets" / "registry"
    presets = tmp_path / "_assets" / "presets"
    registry.mkdir(parents=True)
    presets.mkdir()
    assert paths.registry_dir() == registry
    assert paths.builtin_presets_dir() == presets
    assert paths.user_presets_dir() == tmp_path / relative / paths.APP_DATA_NAME / "presets"
    assert paths.web_dist_dir() is None
    with pytest.raises(ValueError, match="--rules-dir"):
        paths.rules_dir()


def test_missing_installed_assets_and_runtime_override(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "checkout_root", lambda: None)
    monkeypatch.setattr(paths, "files", lambda _: tmp_path)
    monkeypatch.delenv("APW_REGISTRY_DIR", raising=False)
    with pytest.raises(FileNotFoundError, match="内置资源"):
        paths.registry_dir()
    with pytest.raises(FileNotFoundError, match="内置资源"):
        paths.builtin_presets_dir()
    monkeypatch.setenv("APW_REGISTRY_DIR", str(tmp_path / "env"))
    assert paths.registry_dir() == tmp_path / "env"
    assert paths.registry_dir(tmp_path / "explicit") == tmp_path / "explicit"
