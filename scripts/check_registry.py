"""Validate the checked-in compilation batch and its byte-level rule provenance."""

import argparse
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ap_workbench.paths import registry_dir, rules_dir
from ap_workbench.registry.schema import RECORD_MODELS, REGISTRIES, RegistryEnvelope


def check_registry(registry: Path, rules: Path) -> tuple[int, int]:
    rules_by_key = {f"yaml/{path.relative_to(rules).as_posix()}": path
                    for path in sorted(rules.rglob("*.yaml")) if path.is_file()}
    if not rules_by_key:
        raise ValueError(f"没有找到 YAML 规则：{rules}")
    batch = set()
    hashes = {}
    for name in REGISTRIES:
        path = registry / f"{name}.json"
        try:
            envelope = RegistryEnvelope.model_validate_json(path.read_bytes())
            RECORD_MODELS[name].model_validate(envelope.records)
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
        batch.add((envelope.schema_version, envelope.data_version, envelope.generated_at))
        for key, digest in envelope.source_hashes.items():
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"{path.name}: {key} 的 SHA-256 格式无效")
            if hashes.setdefault(key, digest) != digest:
                raise ValueError(f"{path.name}: {key} 的 SHA-256 在同批注册表间不一致")

    if len(batch) != 1:
        raise ValueError("注册表来自不同编译批次")
    referenced_rules = {key for key in hashes if key.startswith("yaml/")}
    if missing := referenced_rules - rules_by_key.keys():
        raise ValueError(f"缺少注册表引用的规则：{', '.join(sorted(missing))}")
    if unreferenced := rules_by_key.keys() - referenced_rules:
        raise ValueError(f"规则未纳入注册表：{', '.join(sorted(unreferenced))}")
    for key, path in rules_by_key.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[key]:
            raise ValueError(f"{key} 的 SHA-256 与注册表不一致")
    return len(REGISTRIES), len(rules_by_key)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry-dir", type=Path)
    parser.add_argument("--rules-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        registries, rules = check_registry(registry_dir(args.registry_dir), rules_dir(args.rules_dir))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"错误 {exc}\n")
    print(f"已校验 {registries} 份注册表与 {rules} 份 YAML 规则")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
