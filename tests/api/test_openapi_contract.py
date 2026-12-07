"""OpenAPI describes the executable HTTP contract without reading local assets."""

from dataclasses import replace

from fastapi.testclient import TestClient

from ap_workbench.registry.loader import load_registry_snapshot
from ap_workbench.server import app as app_module
from ap_workbench.server import state as state_module


def test_offline_openapi_describes_every_json_response(monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise AssertionError("offline mode must not resolve or read assets")

    monkeypatch.setattr(app_module.paths, "web_dist_dir", unavailable)
    monkeypatch.setattr(app_module.paths, "builtin_presets_dir", unavailable)
    monkeypatch.setattr(app_module.paths, "user_presets_dir", unavailable)
    monkeypatch.setattr(app_module, "load_state", unavailable)
    schema = app_module.create_app(offline=True).openapi()
    operations = [
        (verb, endpoint)
        for routes in schema["paths"].values()
        for verb, endpoint in routes.items()
    ]
    assert len(operations) == 14
    for verb, operation in operations:
        selected = "204" if verb == "delete" else "200"
        assert selected in operation["responses"]
        for status, response in operation["responses"].items():
            if status == "204":
                assert "content" not in response
                continue
            response_schema = response["content"]["application/json"]["schema"]
            assert response_schema
            if not status.startswith("2"):
                assert response_schema["$ref"] == "#/components/schemas/ErrorResponse"
    models = schema["components"]["schemas"]
    assert set(models["ErrorResponse"]["properties"]) == {"detail"}
    assert models["ErrorResponse"]["properties"]["detail"]["type"] == "string"
    assert {"sub_skill_id", "parameters", "element_code"} <= models["SkillResponse"]["properties"].keys()
    assert "attribute" in models["SoulRecord"]["properties"]
    assert "slot_extras" in models["PanelResponse"]["properties"]
    assert {"enabled", "disabled", "slot_extras"} <= models["ComparisonResponse"]["properties"].keys()
    assert {"valid", "initial_slot", "errors", "engine_ready"} <= models["RotationValidationResponse"]["properties"].keys()
    assert "enemy_poise_profile" in models["RotationPresetSummary"]["properties"]
    assert "enemy_poise_profile" in models["RotationSummary"]["properties"]
    assert "skipped_combos" in models["BreakSummary"]["properties"]
    assert models["RotationConfig-Input"]["properties"]["kibo_auto_skill_mode"]["enum"] == ["AUTO_CD", "OFF"]
    assert "kibo_passive_overrides" not in models["RotationConfig-Input"]["properties"]
    evaluate = schema["paths"]["/api/panel/evaluate"]["post"]
    assert any(parameter["name"] == "include_offline" for parameter in evaluate["parameters"])


def test_health_and_catalog_use_same_registry_snapshot(tmp_path, monkeypatch):
    snapshot = replace(load_registry_snapshot(), data_version="test-version")
    calls = []

    def get_snapshot(directory):
        calls.append(directory)
        return snapshot

    monkeypatch.setattr(state_module, "load_registry_snapshot", get_snapshot)
    client = TestClient(app_module.create_app(registry_dir=tmp_path))
    assert client.get("/api/health").json()["data_version"] == "test-version"
    assert client.get("/api/catalog").status_code == 200
    assert client.get("/api/catalog").status_code == 200
    assert calls == [tmp_path]

    broken = replace(snapshot, records={})
    monkeypatch.setattr(state_module, "load_registry_snapshot", lambda _directory: broken)
    client = TestClient(app_module.create_app(registry_dir=tmp_path))
    assert not client.get("/api/health").json()["registry_ready"]
    response = client.get("/api/catalog")
    assert response.status_code == 503
    assert isinstance(response.json()["detail"], str)
