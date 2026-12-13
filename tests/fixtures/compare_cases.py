"""Generate live rotation cases for the web comparison tests."""

import json
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.domain.team import TeamBuildConfig
from ap_workbench.engine.rotation.service import preprocess_rotation, simulate_rotation
from ap_workbench.registry.loader import load_registry_snapshot

WORKBENCH = Path(__file__).resolve().parents[2]


def inputs(registry, team_bytes):
    xiaoyu = TeamBuildConfig.model_validate(yaml.safe_load(team_bytes))
    for key, script in (
        ("ok", "2 r e e q 3 e r q 1 e q r"),
        ("conflict", "q q"),
        ("failed", "[r w(16)]"),
    ):
        yield key, "小玉超限", xiaoyu, RotationConfig(script=script, slot_count=3), registry

    xiaer = TeamBuildConfig.model_validate({"slots": [{"hero": {"hero_id": 109002}}]})
    options = {"slot_count": 1, "kibo_auto_skill_mode": "OFF", "enemy": {"enemy_type": 3}}
    for key, script in (("closed", "[e w(20)]"), ("open", "z [a1] a2")):
        yield key, "夏儿单人", xiaer, RotationConfig(script=script, **options), registry

    # 仅此例复用 tests/integration/test_rotation_legality.py 的回能缺项场景。
    # 用内存副本隔离合成动作，正式注册表不变。
    catalog = registry["actions"]
    heroes = catalog["heroes"]
    hero = heroes["109002"]
    a1 = {"full_duration": 0.5, "energy_incomplete": True, "hits": [{"t": 0.25, "mult": 1}]}
    updated = hero | {"actions": hero["actions"] | {"a1": a1}, "transitions": []}
    custom = registry | {"actions": catalog | {"heroes": heroes | {"109002": updated}}}
    yield "gap", "夏儿单人（模拟缺失回能）", xiaer, RotationConfig(script="[r a1 r]", **options), custom


def main():
    snapshot = load_registry_snapshot(WORKBENCH / "data/registry")
    fixture = Path("tests/fixtures/teams/小玉超限.yaml")
    team_bytes = (WORKBENCH / fixture).read_bytes()
    expected = {
        "ok": (None, []),
        "conflict": (None, [(None, 2, "cooldown"), (None, 2, "energy")]),
        "failed": ("failed", [(2, 1, "energy")]),
        "closed": ("closed", []),
        "open": ("undetermined", []),
        "gap": ("undetermined", [(1, 2, "incomplete_energy_data"), (1, 3, "energy")]),
    }
    cases = []
    for key, name, team, base, registry in inputs(snapshot.records, team_bytes):
        for mode in ("timed", "step"):
            config = base.model_copy(update={"timing_mode": mode})
            preview = preprocess_rotation(team, config, registry)
            result = simulate_rotation(team, config, registry)
            assert preview.legality == result.legality and preview.warnings == result.warnings == []
            loop = result.legality.loop
            errors = [(w.round, w.original_step, w.code) for w in result.legality.warnings]
            assert (loop and loop.status, errors) == expected[key], (key, mode, loop, errors)
            if key == "open":
                assert loop.rounds_checked == 5
            if key == "closed":
                assert loop.period_rounds == 1
            summary = result.summary
            if mode == "step":
                assert summary.duration_sec is None and summary.dps is None
                assert cases[-1]["legality"] == result.legality.model_dump(mode="json")
            cases.append({
                "id": key, "team": name, "config": config.model_dump(mode="json"),
                **result.model_dump(mode="json", exclude={"steps"}),
            })
    print(json.dumps(cases, ensure_ascii=False))


if __name__ == "__main__":
    main()
