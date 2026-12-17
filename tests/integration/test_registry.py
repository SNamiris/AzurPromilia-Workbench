"""Loaded registry batches and the checked-in source provenance."""

import json
from collections import Counter

from ap_workbench.paths import registry_dir, rules_dir
from ap_workbench.precision import f32
from ap_workbench.registry.compiler.inputs import sha256
from ap_workbench.registry.loader import _load, load_registry
from ap_workbench.registry.schema import REGISTRIES, RegistryEnvelope


def test_registry_integrity(registry):
    primary = {"heroes": ("heroes", 24), "equips": ("equips", 147),
               "soulessence": ("soulessence", 80), "kibos": ("kibos", 259),
               "core_dict": ("battle_info", 202), "globals": ("abyss_buffs", 26),
               "enemies": ("enemies", 390), "actions": ("heroes", 24)}
    for name, (key, count) in primary.items():
        path = registry_dir() / f"{name}.json"
        envelope = RegistryEnvelope.model_validate(json.loads(path.read_text(encoding="utf-8")))
        assert envelope.data_version == "35102511"
        assert envelope.schema_version == "4.0.0"
        assert len(envelope.records[key]) == count
        assert all(len(v) == 64 for v in envelope.source_hashes.values())
        assert all("tables_all" not in source for source in envelope.source_hashes)
        for source in envelope.source_hashes:
            if source.startswith("yaml/"):
                assert envelope.source_hashes[source] == sha256(rules_dir() / source.removeprefix("yaml/"))
        if name == "actions":
            assert "yaml/common_actions.yaml" in envelope.source_hashes
            assert "yaml/kibo_action_branches.yaml" in envelope.source_hashes
            assert "yaml/kibo_fallback_actions.yaml" in envelope.source_hashes
            assert sum(source.startswith("yaml/heroes_actions/") for source in envelope.source_hashes) == 23
            assert sum(source.startswith("yaml/kibos_actions/") for source in envelope.source_hashes) == 222
    assert set(REGISTRIES) == set(registry)
    actions = registry["actions"]
    assert len(actions["kibos"]) == 222
    assert sum(len(kibo.get("branches", {})) for kibo in actions["kibos"].values()) == 22
    traveler_f, traveler_m = (actions["heroes"][key] for key in ("199001", "199002"))
    assert traveler_f["actions"].keys() == traveler_m["actions"].keys()
    assert traveler_f["transitions"] == traveler_m["transitions"]
    core = registry["core_dict"]
    assert core["battle_info"]["21"]["minimumValue"] == -10000
    assert core["battle_info"]["1001"]["attrGroup"] == [1, 2]
    assert core["battle_info"]["2001"]["attrGroup"] == [1, 3]
    assert core["elements"]["1"]["restraint"]["5"] == 2500
    assert core["level_pressure"]["10"] == float(f32(0.96**10))
    assert registry["heroes"]["level_templates"]["100"]["template_id"] == 1006095
    assert sum(1 for h in registry["heroes"]["heroes"].values()
               for g, item in h["grades"].items() if g != "0" and item.get("rule") is not None) == 96
    assert len(registry["equips"]["sets"]) == 10
    assert len(registry["equips"]["entries"]) == 23
    assert sum(map(len, registry["soulessence"]["values"].values())) == 9900
    assert sum(map(len, registry["soulessence"]["grades"].values())) == 400
    assert all(g["rule"] is not None for grades in registry["soulessence"]["grades"].values()
               for g in grades.values())
    kibo = registry["kibos"]
    assert len(kibo["factors"]) == 234
    assert all(f["classification"] != "descriptive" for f in kibo["factors"].values())
    assert len(kibo["intrinsic_skills"]) == 236
    assert sum(map(len, kibo["starsoul"].values())) == 126
    assert Counter(r["talentDnaType"] for r in kibo["factors"].values()) == {1: 96, 2: 138}
    assert kibo["factors"]["531019"]["gradeScore"] == -42
    assert {kibo["factors"][str(i)]["family_root_id"] for i in (533067, 533068, 533069)} == {533067}


def test_cold_registry_load():
    _load.cache_clear()
    assert set(load_registry()) == set(REGISTRIES)
    assert _load.cache_info().misses == 1
