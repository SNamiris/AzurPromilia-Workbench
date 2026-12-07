"""The local preset library can be edited independently of bundled examples."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from ap_workbench.server.app import create_app


@pytest.mark.parametrize(("kind", "builtin", "user"), [
    ("teams", {"slots": [{"hero": {"hero_id": 101003}}]}, {"slots": [{"hero": {"hero_id": 101003, "level": 40}}]}),
    ("heroes", {"hero": {"hero_id": 101003}}, {"hero": {"hero_id": 101003, "level": 40}}),
    ("kibos", {"pet_id": 500001}, {"pet_id": 500001, "level": 40}),
    ("globals", {"enabled": True}, {"enabled": False}),
    ("rotations", {"script": "@1 a", "slot_count": 1}, {"script": "@2 e", "slot_count": 2}),
])
def test_preset_layers_merge_and_protect_all_kinds(tmp_path, kind, builtin, user):
    builtin_root, user_root = tmp_path / "builtin", tmp_path / "custom"
    for root in builtin_root, user_root:
        (root / kind).mkdir(parents=True)
    packaged_file = builtin_root / kind / "Sample.yaml"
    hidden_file = user_root / kind / "sample.yaml"
    packaged = yaml.safe_dump(builtin).encode("utf-8")
    hidden = yaml.safe_dump(user).encode("utf-8")
    packaged_file.write_bytes(packaged)
    hidden_file.write_bytes(hidden)

    client = TestClient(create_app(presets_dir=user_root, builtin_presets_dir=builtin_root))
    collection = f"/api/presets/{kind}"
    summary, = client.get(collection).json()
    assert summary["name"] == "Sample"
    assert (summary["source"], summary["protected"], summary["conflict"]) == ("builtin", True, True)
    response = client.get(f"{collection}/SAMPLE")
    assert response.status_code == 200
    assert yaml.safe_load(response.json()["yaml_text"]) == builtin
    assert client.put(f"{collection}/sample", json={"config": user}).status_code == 400
    assert client.delete(f"{collection}/SAMPLE").status_code == 400
    assert packaged_file.read_bytes() == packaged
    assert hidden_file.read_bytes() == hidden

    created = client.put(f"{collection}/User?create_only=true", json={"config": builtin})
    assert created.status_code == 200
    blocked = client.put(f"{collection}/uSER?create_only=true", json={"yaml_text": hidden.decode("utf-8")})
    assert blocked.status_code == 400 and "确认覆盖" in blocked.json()["detail"]
    assert client.get(f"{collection}/User").json() == created.json()
    user_item = next(item for item in client.get(collection).json() if item["name"] == "User")
    assert (user_item["source"], user_item["protected"], user_item["conflict"]) == ("user", False, False)
    imported = client.put(f"{collection}/uSER", json={"yaml_text": hidden.decode("utf-8")})
    assert imported.status_code == 200
    assert imported.json()["name"] == "User"
    assert client.get(f"{collection}/user").json() == imported.json()
    assert {file.name for file in (user_root / kind).iterdir()} == {"sample.yaml", "User.yaml"}
    assert client.delete(f"{collection}/USER").status_code == 204
    assert not (user_root / kind / "User.yaml").exists()


def test_user_preset_override_keeps_default_examples_visible(tmp_path):
    root = tmp_path / "custom"
    client = TestClient(create_app(presets_dir=root))
    examples = client.get("/api/presets/teams").json()
    assert {item["name"] for item in examples} == {
        "han_youyou_pdf_case4", "swift_wolf_bond_case", "xiaer_break_6gold", "xiaer_direct_6gold",
    }
    assert all(item["source"] == "builtin" and item["protected"] and not item["conflict"] for item in examples)
    assert not root.exists()
    response = client.put("/api/presets/globals/custom", json={"config": {}})
    assert response.status_code == 200
    assert (root / "globals" / "custom.yaml").is_file()


def test_failed_preset_replacement_keeps_old_file(tmp_path, monkeypatch):
    client = TestClient(create_app(presets_dir=tmp_path))
    path = "/api/presets/globals/Settings"
    first = client.put(path, json={"config": {"enabled": True}})
    assert first.status_code == 200
    saved = tmp_path / "globals" / "Settings.yaml"
    original = saved.read_bytes()

    def replace_fails(_file, _target):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(Path, "replace", replace_fails)
    failed = client.put(path, json={"config": {"enabled": False}})
    assert failed.status_code == 503
    assert saved.read_bytes() == original
    assert list(saved.parent.iterdir()) == [saved]
    assert client.get(path).json() == first.json()


def test_custom_user_root_cannot_write_into_builtin_root(tmp_path):
    client = TestClient(create_app(presets_dir=tmp_path, builtin_presets_dir=tmp_path))
    response = client.put("/api/presets/globals/Settings", json={"config": {}})
    assert response.status_code == 400
    assert list(tmp_path.iterdir()) == []
