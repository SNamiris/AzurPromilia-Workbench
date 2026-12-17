"""HTTP integration coverage for the workbench server."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from ap_workbench.paths import builtin_presets_dir
from ap_workbench.server.app import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(presets_dir=tmp_path, web_dist_dir=tmp_path / "dist"))


def preset(name):
    return yaml.safe_load((builtin_presets_dir() / "teams" / f"{name}.yaml").read_text(encoding="utf-8"))


def test_catalog_and_health(client):
    assert client.get("/api/health").json() == {
        "status": "ok", "data_version": "35102511", "schema_version": "4.0.0",
        "registry_ready": True, "frontend_built": False,
    }
    response = client.get("/api/catalog")
    assert response.status_code == 200
    catalog = response.json()
    assert [len(catalog[key]) for key in ("heroes", "equips", "soulessence", "kibos", "factors")] == [24, 147, 80, 259, 234]
    enemies = {item["id"]: item for item in catalog["enemies"]}
    assert len(catalog["enemies"]) == len(enemies) == 387
    assert not {320001, 320002, 320003} & enemies.keys()
    assert all("<color" not in item["name"] for item in enemies.values())
    assert enemies[310054] == {
        "id": 310054, "name": "雷冠牦", "enemy_type": 1, "elements": [7, 3], "has_poise": True,
        "stage1_combo_point_bp": 7000, "critical_break_point_bp": 2750, "diminishing_returns": True,
        "break_duration_sec": 11.0, "def_ratio": 1.1, "poise_ratio": 1.0,
    }
    assert catalog["elements"]["7"]["color"] == "#708bff"
    assert len(catalog["heroes"][0]["star_gifts"]) == 60
    assert len(catalog["heroes"][0]["skills"]) == 4
    assert "<color" not in catalog["professions"]["1"]["desc"]
    assert len(catalog["entries"]) == 23
    entries = {item["id"]: item for item in catalog["entries"]}
    assert entries[1002]["levels"]["1"]["description"] == "攻击力提高3.5%"
    assert entries[1022]["levels"]["1"]["description"] == "携带者入场时，自身暴击率提高3.5%，暴击伤害提高7%，持续15秒。"
    assert all("〔参数" not in level["description"] for item in catalog["entries"] for level in item["levels"].values())
    souls = {item["id"]: item for item in catalog["soulessence"]}
    assert souls[10071]["passives"]["1"]["description"] == "拥有2枚及以上水印记或光印记时，携带者重击暴击率提高10%，重击伤害提高20%。"
    assert all("〔参数" not in passive["description"] for item in catalog["soulessence"] for passive in item["passives"].values())
    assert len(catalog["sets"]) == 10
    assert len(catalog["bond_levels"]) == 10
    bonuses = catalog["globals"]
    assert (len(bonuses["totems"]), len(bonuses["iconography"]["species"]),
            len(bonuses["iconography"]["elements"]), len(bonuses["abyss_buffs"])) == (10, 216, 9, 26)
    assert all("<color" not in item["description"] for item in bonuses["abyss_buffs"])
    stat = next(item for item in bonuses["custom_stats"] if item["stat"] == "elem_dmg_up:1")
    assert stat["is_ratio"] and stat["stages"] == ["stage2_flat", "stage3_flat"]


def test_missing_registry_retains_health_and_validator(tmp_path):
    client = TestClient(create_app(registry_dir=tmp_path))
    assert client.get("/api/health").json()["registry_ready"] is False
    assert client.get("/api/catalog").status_code == 503
    report = client.post("/api/rotation/validate", json={"script": "aa"}).json()
    assert report["valid"] is True and report["engine_ready"] is False
    body = {"team": preset("swift_wolf_bond_case"), "config": {"script": "q a"}}
    assert client.post("/api/rotation/simulate", json=body).status_code == 503


def test_panel_examples(client):
    han = client.post("/api/panel/evaluate", json=preset("han_youyou_pdf_case4"))
    assert han.status_code == 200
    panel = han.json()["slots"][0]["hero_panel"]
    assert panel["live"]["atk"] == pytest.approx(2436.824, abs=0.001)
    assert panel["ui_total"]["atk"] == 2437

    config = preset("swift_wolf_bond_case")
    config["slots"][0]["kibo"]["potentials"] = dict.fromkeys(
        ("atk", "def_", "max_hp", "mastery", "break_value", "cri"), "F",
    ) | {"atk": "SSS", "cri": "SSS"}
    kibo = client.post("/api/panel/evaluate", json=config)
    assert kibo.status_code == 200
    assert kibo.json()["slot_extras"][0]["crown_aptitude"] == {"score": 20, "label": "天赋异禀"}
    offline = kibo.json()["slot_extras"][0]["kibo_offline_stage1"]
    assert offline["break_value"] == pytest.approx(153.0, abs=0.01)
    assert kibo.json()["slots"][0]["kibo"]["stage1"]["break_value"] == pytest.approx(148.0, abs=0.01)
    skipped = client.post("/api/panel/evaluate?include_offline=false", json=config)
    assert skipped.json()["slot_extras"][0]["kibo_offline_stage1"] is None


def test_factor_comparison(client):
    response = client.post("/api/panel/compare-factors", json=preset("swift_wolf_bond_case"))
    assert response.status_code == 200
    report = response.json()
    on, off = report["enabled"]["slots"][0], report["disabled"]["slots"][0]
    assert on["kibo_panel"]["ui_total"]["atk"] == 1677
    assert (on["kibo_panel"]["ui_white"]["atk"], on["kibo_panel"]["ui_green"]["atk"]) == (717, 960)
    assert off["kibo_panel"]["ui_total"]["atk"] == 1605
    assert (off["kibo_panel"]["ui_white"]["atk"], off["kibo_panel"]["ui_green"]["atk"]) == (717, 888)
    assert on["inherited_ui"] == off["inherited_ui"] == {"atk": 438, "def_": 75, "max_hp": 1593}
    assert report["slot_extras"][0]["crown_aptitude"]


@pytest.mark.parametrize(("case", "detail"), [
    ("duplicate_hero", "角色 寒悠悠 重复"),
    ("duplicate_factor", "重复装配相同因子"),
    ("wrong_equip_slot", "不符"),
    ("wrong_grade", "至多为 6"),
    ("duplicate_gift", "星赐槽重复"),
])
def test_panel_validation(client, case, detail):
    config = preset("swift_wolf_bond_case")
    slot = config["slots"][0]
    if case == "duplicate_hero":
        config["slots"].append({"hero": {"hero_id": "寒悠悠"}})
    elif case == "duplicate_factor":
        slot["kibo"]["factors"][8] = slot["kibo"]["factors"][2]
    elif case == "wrong_equip_slot":
        slot["equips"]["pieces"][0]["slot"] = 2
    elif case == "wrong_grade":
        slot["hero"]["grade"] = 7
    else:
        slot["hero"]["rank_star_gifts"] = [1, 1]
    response = client.post("/api/panel/evaluate", json=config)
    assert response.status_code == 422
    assert detail in response.json()["detail"]


def test_panel_allows_same_family_different_rarity_factors(client):
    config = preset("swift_wolf_bond_case")
    config["slots"][0]["kibo"]["factors"] = {2: 533067, 3: 533069}
    response = client.post("/api/panel/evaluate", json=config)
    assert response.status_code == 200
    kibo = response.json()["slots"][0]["kibo"]
    assert set(kibo["factors"]) == {"2", "3"}
    assert kibo["out_modifiers"]["out_flat"]["extra_mastery"] == 400.0


@pytest.mark.parametrize(("unit", "field", "value"), [
    ("hero", "star_gift_count", 60), ("hero", "star_gift_slots", [1, 2]),
    ("kibo", "starsoul_nodes", 21), ("kibo", "use_truncated_inheritance", False),
])
def test_legacy_fields_return_422(client, unit, field, value):
    config = preset("swift_wolf_bond_case")
    config["slots"][0][unit][field] = value
    response = client.post("/api/panel/evaluate", json=config)
    assert response.status_code == 422 and field in response.json()["detail"]


def test_skill_details(client):
    response = client.get("/api/heroes/101003/skills/10100301")
    assert response.status_code == 200
    skill = response.json()
    assert skill["level"] == 11 and skill["element"] == 1
    assert "火属性伤害" in skill["description"]
    assert "{0}" not in skill["description"]
    assert client.get("/api/heroes/101003/skills/10100301?level=13").status_code == 422


def test_preset_crud(client, tmp_path):
    path = "/api/presets/teams/迅狼-1"
    assert len(client.get("/api/presets/teams").json()) == 4
    assert client.get(path).status_code == 404
    config = preset("swift_wolf_bond_case")
    response = client.put(path, json={"config": config})
    assert response.status_code == 200
    payload = response.json()
    assert payload["config"]["slots"][0]["kibo"]["factors"]["2"] == 533818
    assert yaml.safe_load(payload["yaml_text"])["slots"][0]["kibo"]["factors"][2] == 533818
    assert (tmp_path / "teams" / "迅狼-1.yaml").is_file()
    item = next(item for item in client.get("/api/presets/teams").json() if item["name"] == "迅狼-1")
    assert item["heroes"] == ["寒悠悠"]
    assert client.get(path).json() == payload
    assert client.put("/api/presets/teams/导入", json={"yaml_text": payload["yaml_text"]}).status_code == 200
    assert client.put(path, json={"yaml_text": "slots: ["}).status_code == 422
    assert client.get(path).json() == payload
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_preset_path_and_builtin_protection(client, tmp_path):
    body = {"config": preset("han_youyou_pdf_case4")}
    for name in ("%2e%2e%2fevil", "folder%2fescape", "CON", "bad.yaml"):
        assert client.put(f"/api/presets/teams/{name}", json=body).status_code == 400
    assert list(tmp_path.iterdir()) == []
    assert client.put("/api/presets/teams/HAN_YOUYOU_PDF_CASE4", json=body).status_code == 400
    assert client.delete("/api/presets/teams/han_youyou_pdf_case4").status_code == 400


def test_hero_preset_crud_and_yaml(client, tmp_path):
    collection = "/api/presets/heroes"
    name = "寒悠悠-1"
    path = f"{collection}/{name}"
    assert client.get(collection).json() == []
    assert client.get(path).status_code == 404
    config = preset("han_youyou_pdf_case4")["slots"][0]
    config["hero"].update(hero_id="寒悠悠", grade=2, skill_levels={10100301: 11})
    config["equips"]["pieces"][0]["skill_entries"] = {1001: 2}

    response = client.put(path, json={"config": config})
    assert response.status_code == 200
    payload = response.json()
    assert set(payload["config"]) == {"hero", "equips", "soulessence"}
    dumped = yaml.safe_load(payload["yaml_text"])
    assert dumped["hero"]["skill_levels"] == {10100301: 11}
    assert dumped["equips"]["pieces"][0]["skill_entries"] == {1001: 2}
    assert (tmp_path / "heroes" / f"{name}.yaml").read_text(encoding="utf-8") == payload["yaml_text"]
    assert client.get(path).json() == payload
    summary, = client.get(collection).json()
    assert summary.pop("updated_at")
    souls = client.get("/api/catalog").json()["soulessence"]
    assert summary == {"name": name, "source": "user", "protected": False, "conflict": False, "hero_id": 101003, "hero_name": "寒悠悠", "level": 100, "grade": 2,
                       "soulessence_name": next(soul["name"] for soul in souls if soul["id"] == 10241),
                       "equip_count": 1}

    dumped["hero"]["level"] = 90
    updated = client.put(path, json={"yaml_text": yaml.safe_dump(dumped, allow_unicode=True)})
    assert updated.status_code == 200
    assert updated.json()["config"]["hero"]["level"] == 90
    assert client.get(path).json() == updated.json()
    assert client.put(path, json={"yaml_text": "hero: ["}).status_code == 422
    assert client.get(path).json() == updated.json()
    assert len(client.get("/api/presets/teams").json()) == 4
    assert client.get("/api/presets/kibos").json() == []
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 404
    assert client.get(collection).json() == []


def test_kibo_preset_crud_and_yaml(client, tmp_path):
    collection = "/api/presets/kibos"
    name = "swift_wolf_bond_case"
    path = f"{collection}/{name}"
    assert client.get(collection).json() == []
    assert client.get(path).status_code == 404
    config = preset(name)["slots"][0]["kibo"]
    config["pet_id"] = "迅狼"
    config["potentials"] = {1: "SSS", "def_": "F", "max_hp": "F", "mastery": "F", "break_value": "F", 7: "SSS"}
    config["enable_factors"] = False

    response = client.put(path, json={"config": config})
    assert response.status_code == 200
    payload = response.json()
    dumped = yaml.safe_load(payload["yaml_text"])
    assert dumped["factors"] == {1: 532051, 2: 533818}
    assert dumped["potentials"][1] == dumped["potentials"][7] == "SSS"
    assert dumped["potentials"]["def_"] == "F"
    assert (tmp_path / "kibos" / f"{name}.yaml").read_text(encoding="utf-8") == payload["yaml_text"]
    assert client.get(path).json() == payload
    summary, = client.get(collection).json()
    assert summary.pop("updated_at")
    assert summary == {"name": name, "source": "user", "protected": False, "conflict": False, "pet_id": 500001, "pet_name": "迅狼", "level": 100, "starsoul_stage": 6,
                       "favorability": 10, "factor_count": 2, "crown_aptitude": {"score": 20, "label": "天赋异禀"}}

    imported_path = f"{collection}/导入"
    imported = client.put(imported_path, json={"yaml_text": payload["yaml_text"]})
    assert imported.status_code == 200
    assert imported.json() == {**payload, "name": "导入"}
    assert client.get(imported_path).json() == imported.json()
    assert client.delete(f"/api/presets/teams/{name}").status_code == 400
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.delete(imported_path).status_code == 204
    assert client.get(collection).json() == []


@pytest.mark.parametrize(("kind", "config"), [
    ("teams", {"slots": [{"hero": {"hero_id": 101003}}]}),
    ("heroes", {"hero": {"hero_id": 101003}}),
    ("kibos", {"pet_id": 500001}),
    ("globals", {}),
])
def test_preset_input_and_paths(client, tmp_path, kind, config):
    path = f"/api/presets/{kind}"
    for name in ("%2e%2e%2fevil", "folder%2fescape", "folder%5cescape", "cOn", "LPT9", "bad.yaml"):
        assert client.get(f"{path}/{name}").status_code == 400
        assert client.put(f"{path}/{name}", json={"config": config}).status_code == 400
        assert client.delete(f"{path}/{name}").status_code == 400
    for body in ({}, {"config": config, "yaml_text": yaml.safe_dump(config)}):
        response = client.put(f"{path}/invalid", json=body)
        assert response.status_code == 422
        assert "两者只填一项" in response.json()["detail"]
    assert list(tmp_path.iterdir()) == []


def test_hero_preset_engine_validation(client):
    path = "/api/presets/heroes/有效"
    config = {"hero": {"hero_id": 101003}}
    saved = client.put(path, json={"config": config})
    assert saved.status_code == 200
    assert saved.json()["config"]["equips"] == {"pieces": []}
    assert saved.json()["config"]["soulessence"] is None
    for patch, detail in (
        ({"equips": {"pieces": [{"equip_id": 1469611, "slot": 2}]}}, "实际部位"),
        ({"soulessence": {"soulessence_id": 0}}, "未知灵子"),
        ({"kibo": {"pet_id": 500001}}, "不支持该字段"),
        ({"hero": {"hero_id": 0}}, "未知角色"),
    ):
        response = client.put(path, json={"config": config | patch})
        assert response.status_code == 422
        assert detail in response.json()["detail"]
    assert client.get(path).json() == saved.json()


def test_kibo_preset_engine_validation(client):
    path = "/api/presets/kibos/无效"
    kibos = client.get("/api/catalog").json()["kibos"]
    missing_template = next(kibo["id"] for kibo in kibos if not kibo["has_species_template"])
    for patch, detail in (
        ({"factors": {2: 533818, 8: 533818}, "enable_factors": False}, "重复装配相同因子"),
        ({"factors": {2: 533818, 8: 533825}, "enable_factors": False}, "最多只能装配一个闪光因子"),
        ({"factors": {1: 533818}}, "因子类型错误"),
        ({"pet_id": missing_template, "in_party": False}, "缺少可核对的伴战物种模板"),
    ):
        config = {"pet_id": 500001} | patch
        response = client.put(path, json={"yaml_text": yaml.safe_dump(config)})
        assert response.status_code == 422
        assert detail in response.json()["detail"]
    assert client.get(path).status_code == 404


@pytest.mark.parametrize(("kind", "valid", "invalid", "detail"), [
    ("heroes", "hero: {hero_id: 101003}", "hero: {hero_id: 0}", "未知角色"),
    ("kibos", "pet_id: 500001", "pet_id: 500001\nfactors: {2: 533818, 3: 533818}", "相同因子"),
    ("globals", "totems: {140010: 15}", "kibo_iconography: {pet_overrides: {599999: 10}}", "未知图鉴物种"),
])
def test_preset_list_isolates_invalid_files(client, tmp_path, kind, valid, invalid, detail):
    presets = tmp_path / kind
    presets.mkdir()
    for name, content in {"valid": valid, "invalid": invalid, "broken": "[", "bad.name": valid}.items():
        (presets / f"{name}.yaml").write_text(content, encoding="utf-8")
    response = client.get(f"/api/presets/{kind}")
    assert response.status_code == 200
    items = {item["name"]: item for item in response.json()}
    assert set(items) == {"valid", "invalid", "broken"}
    assert "error" not in items["valid"]
    assert detail in items["invalid"]["error"]
    assert "YAML 格式错误" in items["broken"]["error"]


def global_config():
    return {
        "totems": {140001: 15, 140010: 15},
        "kibo_iconography": {"element_levels": {2: 4}, "pet_overrides": {500001: 10}},
        "abyss_buff_ids": [1010004, 1020002],
        "custom_modifiers": [
            {"id": "life", "stage": "stage2_pct", "stat": "max_hp", "value": 0.1},
            {"id": "kibo", "stage": "stage3_flat", "target_scope": "slot_kibo", "slot_index": 1,
             "stat": "cri", "value": 0.15},
        ],
    }


def test_globals_preset_crud_and_yaml(client, tmp_path):
    collection = "/api/presets/globals"
    name = "swift_wolf_bond_case"
    path = f"{collection}/{name}"
    assert client.get(collection).json() == []
    assert client.get(path).status_code == 404
    response = client.put(path, json={"config": global_config()})
    assert response.status_code == 200
    payload = response.json()
    dumped = yaml.safe_load(payload["yaml_text"])
    assert dumped["totems"] == {140001: 15, 140010: 15}
    assert dumped["kibo_iconography"]["element_levels"] == {2: 4}
    assert dumped["kibo_iconography"]["pet_overrides"] == {500001: 10}
    assert (tmp_path / "globals" / f"{name}.yaml").is_file()
    assert client.get(path).json() == payload
    summary, = client.get(collection).json()
    assert summary.pop("updated_at")
    assert summary == {"name": name, "source": "user", "protected": False, "conflict": False, "enabled": True, "totem_count": 2, "abyss_count": 2, "custom_count": 2,
                       "iconography_summary": {"mode": "by_species", "default_level": 0, "element_count": 1,
                                               "element_total_count": 0, "pet_override_count": 1}}
    assert client.put(path, json={"yaml_text": "kibo_iconography: {pet_overrides: {599999: 10}}\nenabled: false"}).status_code == 422
    assert client.get(path).json() == payload
    dumped["enabled"] = False
    assert client.put(path, json={"yaml_text": yaml.safe_dump(dumped)}).json()["config"]["enabled"] is False
    assert client.delete(f"/api/presets/teams/{name}").status_code == 400
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(collection).json() == []


def test_global_panel_and_team_preset_roundtrip(client):
    config = preset("swift_wolf_bond_case") | {"global_bonuses": global_config()}
    result = client.post("/api/panel/evaluate", json=config)
    assert result.status_code == 200
    snapshot = result.json()
    assert snapshot["slots"][0]["stage1"]["display_green_flat"] == {"max_hp": 500}
    assert snapshot["global_summary"]["kibo_iconography"]["1"]["total"] == {"2001": 184, "2003": 116, "2005": 800}
    assert snapshot["global_summary"]["abyss_buff_ids"] == [1010004, 1020002]
    assert snapshot["global_summary"]["custom_count"] == 2
    triggers = {entry["source"]: entry for entry in snapshot["triggers"]}
    assert triggers["global:abyss:1020002"]["effects"][0]["target_scope"] == "enemy"
    assert triggers["global:custom:kibo"]["effects"][0]["slot_index"] == 1
    saved = client.put("/api/presets/teams/全局队伍", json={"config": config})
    assert saved.status_code == 200
    saved_config = yaml.safe_load(saved.json()["yaml_text"])
    assert saved_config["global_bonuses"]["totems"][140001] == 15
    assert client.post("/api/panel/evaluate", json=saved_config).json() == snapshot

    direct = preset("swift_wolf_bond_case") | {"global_bonuses": {
        "kibo_iconography": {
            "mode": "direct_totals",
            "element_totals": {2: {"atk": 48, "def_": 12, "max_hp": 360}},
            "pet_overrides": {500001: 10},
        },
    }}
    saved_direct = client.put("/api/presets/globals/图鉴直填", json={"config": direct["global_bonuses"]})
    assert saved_direct.status_code == 200
    dumped_direct = yaml.safe_load(saved_direct.json()["yaml_text"])
    assert dumped_direct["kibo_iconography"]["mode"] == "direct_totals"
    assert dumped_direct["kibo_iconography"]["element_totals"] == {2: {"atk": 48, "def_": 12, "max_hp": 360}}
    direct_eval = client.post("/api/panel/evaluate", json=direct)
    assert direct_eval.status_code == 200
    assert direct_eval.json()["global_summary"]["kibo_iconography"]["1"]["total"] == {"2001": 64, "2003": 20, "2005": 440}


def test_removed_preset_routes_and_unknown_kind(client):
    for route in ("/api/presets", "/api/hero-presets", "/api/kibo-presets"):
        assert client.get(route).status_code == 404
    assert client.get("/api/presets/unknown").status_code == 422


@pytest.mark.parametrize("script", [
    "3 e q r 2 e z q r f 1 q r a a a z2",
    "3 e q r 2 e z q r F 1 q r a a a z2",
    "2!e qa*a*12 z*4 a1-6 w(0.5) # 校验\n1r",
    " # 前导注释\n@3 e q r",
])
def test_rotation_valid(client, script):
    response = client.post("/api/rotation/validate", json={"script": script})
    assert response.status_code == 200
    report = response.json()
    assert report["valid"] is True and report["engine_ready"] is True
    assert report["tokens"][0]["active_slot"] != 1
    assert report["initial_slot"] == (3 if "@3" in script else 1)
    active_skills = [token for token in report["tokens"] if token["kind"] == "kibo"]
    assert active_skills
    assert all(token["text"] == "q" and token["target_slot"] == token["active_slot"]
               and token["seconds"] == 0.01 for token in active_skills)


@pytest.mark.parametrize(("script", "count", "step", "message"), [
    ("1 1 e", 3, 2, "重复切人"), ("2e2r", 3, 3, "重复切人"),
    ("3 e", 2, 1, "超出"), ("0", 3, 1, "超出"),
    ("q1", 3, 1, "奇波主动技仅支持 q"), ("q2", 3, 1, "奇波主动技仅支持 q"),
    ("q3", 3, 1, "奇波主动技仅支持 q"),
    ("qs1", 3, 2, "不支持"), ("qs2", 3, 2, "不支持"),
    ("@4 e", 3, 0, "须为 @1～@3"), ("e @2 q", 3, 0, "仅可写在脚本开头"),
    ("@1 @2 e", 3, 0, "只能指定一个初始站场前缀"), ("@3 3 e", 3, 1, "重复切人"),
    ("# 标题\n@3 e", 2, 0, "初始槽位 3 超出编队人数 2"),
    ("a7", 3, 1, "普攻"), ("z*0", 3, 1, "正整数"),
    ("w(-0.2)", 3, 1, "非负"), ("d", 3, 1, "不支持"), ("c", 3, 1, "不支持"),
])
def test_rotation_invalid(client, script, count, step, message):
    report = client.post("/api/rotation/validate", json={"script": script, "slot_count": count}).json()
    assert not report["valid"]
    assert any(error["step"] == step and message in error["message"] for error in report["errors"])


def test_rotation_endpoints(client):
    body = {"team": preset("swift_wolf_bond_case"),
            "config": {"script": "q a e w(2)", "kibo_auto_skill_mode": "OFF"}}
    preprocessed = client.post("/api/rotation/preprocess", json=body)
    simulated = client.post("/api/rotation/simulate", json=body)
    compared = client.post("/api/rotation/compare-factors", json=body)
    assert preprocessed.status_code == simulated.status_code == compared.status_code == 200
    for report, steps in ((preprocessed.json(), "annotated_steps"), (simulated.json(), "steps")):
        assert report[steps][0]["time_range"] == pytest.approx([0, 0.01])
    summary = simulated.json()["summary"]
    comparison = compared.json()
    assert summary["kibo_dmg"] > 0
    assert comparison["enabled"]["summary"] == summary
    assert comparison["total_damage_delta"] == summary["total_damage"] - comparison["disabled"]["summary"]["total_damage"] > 0

    body["config"]["script"] = "1"
    invalid = client.post("/api/rotation/preprocess", json=body)
    assert invalid.status_code == 422 and "重复切人" in invalid.json()["detail"]


@pytest.mark.parametrize(("config", "message"), [
    ({"kibo_auto_skill_mode": "MANUAL"}, "奇波伴战小技能"),
    ({"kibo_passive_overrides": {"1": {"层浪": 10}}}, "不支持该字段"),
])
def test_rotation_rejects_removed_kibo_settings(client, config, message):
    result = client.post("/api/rotation/simulate", json={
        "team": preset("swift_wolf_bond_case"), "config": {"script": "q", **config},
    })
    assert result.status_code == 422 and message in result.json()["detail"]


def test_rotation_combo_insertions_and_real_enemy(client):
    script = "3 e q r 2 e q r 1 q r z2 e z2 a a z2"
    config = {"script": script, "enemy": {"enemy_id": 310054, "stage_poise_mult": 0.55}}
    body = {"team": preset("xiaer_break_6gold"), "config": config}
    preprocessed = client.post("/api/rotation/preprocess", json=body)
    assert preprocessed.status_code == 200
    preview = next(
        item for window in preprocessed.json()["combo_windows"] if window["kind"] == "CRITICAL_EXECUTE"
        for item in window["insert_previews"]
    )
    assert preview["triggers_break"] is True
    start, end = preview["break_window"]
    assert end - start == pytest.approx(11)

    config["combo_insertions"] = [preview["after_step"]]
    finalized = client.post("/api/rotation/preprocess", json=body)
    simulated = client.post("/api/rotation/simulate", json=body)
    assert finalized.status_code == simulated.status_code == 200
    plan, result = finalized.json(), simulated.json()
    assert plan["expanded_script"] == result["expanded_script"]
    after = preview["after_step"]
    step = plan["annotated_steps"][after]
    assert (step["original_step"], step["action"], step["enemy_poise_after"]["status"]) == (after, "f", "BROKEN")
    assert result["steps"][after]["enemy_state"]["name"] == "雷冠牦"
    breaks = result["summary"]["break_summary"]
    assert breaks["combo_insertions"] == [after + 1]
    assert breaks["windows"][0] == pytest.approx([start, end])

    body["config"] = {"script": plan["expanded_script"], "enemy": config["enemy"]}
    replay = client.post("/api/rotation/simulate", json=body)
    assert replay.status_code == 200
    assert replay.json()["summary"] == result["summary"]


@pytest.mark.parametrize(("script", "party", "resolved_action"), [
    ("2 e q r 3 e z r q 1 q r z2 e z2 a a z2 a a z2", "xiaer_direct_6gold", "z_fast"),
    ("r z", 112001, "z3"),
    ("z*2", 101008, "z*"),
])
def test_expanded_rotation_roundtrips(client, script, party, resolved_action):
    team = preset(party) if isinstance(party, str) else {"slots": [{"hero": {"hero_id": party}}]}
    body = {"team": team, "config": {"script": script}}
    preprocessed = client.post("/api/rotation/preprocess", json=body)
    simulated = client.post("/api/rotation/simulate", json=body)
    assert preprocessed.status_code == simulated.status_code == 200
    plan, result = preprocessed.json(), simulated.json()
    assert resolved_action in [step["action"] for step in plan["annotated_steps"]]
    assert plan["expanded_script"] == result["expanded_script"]

    body["config"]["script"] = plan["expanded_script"]
    validated = client.post("/api/rotation/validate", json={"script": plan["expanded_script"],
                                                            "slot_count": len(team["slots"])})
    assert validated.status_code == 200 and validated.json()["valid"] is True
    replay = client.post("/api/rotation/simulate", json=body)
    assert replay.status_code == 200
    assert replay.json()["summary"] == result["summary"]
    assert [step["time_range"] for step in replay.json()["steps"]] == [
        step["time_range"] for step in result["steps"]
    ]


@pytest.mark.parametrize(("config", "message"), [
    ({}, "slot_count"), ({"slot_count": 4}, "编队人数"),
    ({"slot_count": 2, "script": "@3 a"}, "超出编队人数"),
    ({"slot_count": 3, "script": "@3 3 a"}, "重复切人"),
    ({"slot_count": 1, "combo_insertions": [2]}, "合击插入步位超出原始轴"),
    ({"slot_count": 1, "enemy": {"enemy_id": -1}}, "敌人"),
    ({"slot_count": 1, "enemy": {"pack_id": -1}}, "未找到关卡编组"),
])
def test_rotation_save_validation_does_not_create_files(client, config, message):
    response = client.put("/api/presets/rotations/invalid", json={"config": {"script": "@1 e", **config}})
    assert response.status_code == 422 and message in response.json()["detail"]
    assert client.get("/api/presets/rotations/invalid").status_code == 404


def test_rotation_presets_group_and_require_matching_team_size(client):
    party = preset("xiaer_break_6gold")
    for size in (1, 2, 3):
        response = client.put(f"/api/presets/rotations/Rotation{size}", json={"config": {
            "script": " # 开场\n e q", "initial_slot": size, "slot_count": size,
        }})
        assert response.status_code == 200, response.json()
        saved = response.json()
        assert saved["config"]["script"] == f" # 开场\n @{size} e q"
        assert yaml.safe_load(saved["yaml_text"])["slot_count"] == size
        summary = saved["summary"]
        assert (summary["slot_count"], summary["initial_slot"], summary["step_count"]) == (size, size, 2)
        assert summary["combo_count"] == 0 and not summary["has_combo"]
        assert summary["script_preview"] == f"@{size} e q"
        config = client.get(f"/api/presets/rotations/Rotation{size}").json()["config"]
        response = client.post("/api/rotation/simulate", json={"team": {"slots": party["slots"][:size]}, "config": config})
        assert response.status_code == 200, response.json()
        assert response.json()["summary"]["enemy_poise_profile"] == summary["enemy_poise_profile"]

    assert [item["slot_count"] for item in client.get("/api/presets/rotations").json()] == [1, 2, 3]
    for rotation_size, team_size in ((2, 3), (3, 2)):
        config = client.get(f"/api/presets/rotations/Rotation{rotation_size}").json()["config"]
        body = {"team": {"slots": party["slots"][:team_size]}, "config": config}
        invalid = client.post("/api/rotation/simulate", json=body)
        assert invalid.status_code == 422
        assert invalid.json()["detail"] == f"该轴为 {rotation_size} 人轴，不能用于 {team_size} 人编队"


def test_rotation_preset_roundtrip_replays_single_combo_and_reports_target_change(client):
    team = preset("xiaer_break_6gold")
    config = {"script": "@3 e q r 2 e q r 1 q r z2 e z2 a a z2", "initial_slot": 1, "slot_count": 3,
              "enemy": {"enemy_id": 310054, "stage_poise_mult": 0.55}}
    body = {"team": team, "config": config}
    candidates = client.post("/api/rotation/preprocess", json=body).json()["combo_windows"]
    step = next(window["valid_insert_after_steps"][0] for window in candidates if window["kind"] == "CRITICAL_EXECUTE")
    config["combo_insertions"] = [step]
    plan = client.post("/api/rotation/preprocess", json=body).json()
    expanded = config | {"script": plan["expanded_script"], "combo_insertions": []}
    original_profile = None
    settled = []
    for name, saved_config in (("insertions", config), ("expanded", expanded)):
        path = f"/api/presets/rotations/{name}"
        response = client.put(path, json={"config": saved_config})
        assert response.status_code == 200, response.json()
        document = client.get(path).json()
        assert document["config"]["initial_slot"] == 3
        summary = document["summary"]
        assert summary["has_combo"] and summary["combo_count"] == 1
        assert summary["enemy_name"] == "雷冠牦" and summary["enemy_level"] == 100
        assert summary["enemy_poise_profile"]["has_poise"] and summary["enemy_poise_profile"]["diminishing_returns"]
        original_profile = summary["enemy_poise_profile"]
        result = client.post("/api/rotation/simulate", json=body | {"config": document["config"]}).json()
        assert result["expanded_script"].startswith("@3 ")
        assert result["summary"]["break_summary"]["combo_insertions"] == [step + 1]
        assert result["summary"]["break_summary"]["skipped_combos"] == []
        settled.append(result["summary"])
    assert settled[0] == settled[1]

    enemy = {"enemy_type": 3, "level": 85, "enable_dynamic_toughness": True}
    profile_response = client.post("/api/rotation/enemy-profile", json=enemy)
    assert profile_response.status_code == 200
    profile = profile_response.json()["enemy_poise_profile"]
    assert original_profile != profile
    assert not profile["has_poise"] and profile["enable_dynamic_toughness"]
    overwritten = client.post("/api/rotation/simulate", json=body | {"config": config | {"enemy": enemy}})
    assert overwritten.status_code == 200
    summary = overwritten.json()["summary"]
    assert summary["enemy_poise_profile"] == profile
    skipped, = summary["break_summary"]["skipped_combos"]
    assert (skipped["step_index"], skipped["original_step"], skipped["reason"]) == (step + 1, step, "f.skipped_no_poise")
    assert "无架势条" in skipped["message"]


def test_rotation_variants_use_saved_team_factors_and_match_direct_pass2(client, tmp_path):
    teams = {
        "WithFactors": preset("xiaer_break_6gold") | {"enable_factors": True},
        "WithoutFactors": preset("xiaer_break_6gold") | {"enable_factors": False},
    }
    rotations = {
        "Timed": {"slot_count": 3, "script": "@1 e q r", "timing_mode": "timed"},
        "Step": {"slot_count": 3, "script": "@1 e q r a", "timing_mode": "step"},
    }
    for kind, configs in (("teams", teams), ("rotations", rotations)):
        for name, config in configs.items():
            response = client.put(f"/api/presets/{kind}/{name}", json={"config": config})
            assert response.status_code == 200, response.json()
    broken = tmp_path / "rotations" / "Broken.yaml"
    broken.write_text("script: [", encoding="utf-8")
    items = client.get("/api/presets/rotations").json()
    assert "YAML 格式错误" in next(item for item in items if item["name"] == "Broken")["error"]
    assert client.get("/api/presets/rotations/Broken").status_code == 422

    for rotation_name, team_name in (("Timed", "WithFactors"), ("Timed", "WithoutFactors"), ("Step", "WithFactors")):
        direct = {"team": teams[team_name], "config": rotations[rotation_name]}
        saved = {"team": client.get(f"/api/presets/teams/{team_name}").json()["config"],
                 "config": client.get(f"/api/presets/rotations/{rotation_name}").json()["config"]}
        original = client.post("/api/rotation/simulate", json=direct)
        reloaded = client.post("/api/rotation/simulate", json=saved)
        assert original.status_code == reloaded.status_code == 200
        assert original.json() == reloaded.json()
        summary = reloaded.json()["summary"]
        assert summary["total_damage"] > 0
        assert (summary["dps"] is None) == (summary["duration_sec"] is None) == (rotation_name == "Step")


def test_static_hosting(tmp_path: Path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<main>Combat calculator</main>", encoding="utf-8")
    (assets / "index.js").write_text("export {}", encoding="utf-8")
    client = TestClient(create_app(web_dist_dir=tmp_path))
    assert client.get("/api/health").json()["frontend_built"] is True
    assert client.get("/").text == client.get("/rotation").text
    assert client.get("/").text == client.get("/compare").text
    global_page = client.get("/global")
    assert global_page.status_code == 200 and global_page.text == client.get("/").text
    assert client.get("/assets/index.js").text == "export {}"
    assert client.get("/assets/missing.js").status_code == 404
    assert client.get("/api/unknown").status_code == 404
