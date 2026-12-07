"""Validate and publish a compiled batch of eight registries."""

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ...paths import checkout_root, rules_dir
from ..schema import DATA_VERSION, RECORD_MODELS, SCHEMA_VERSION, RegistryEnvelope
from .actions import actions
from .core import CompilationContext, core_dict
from .enemies import enemies
from .equipment import equips, soulessence
from .globals import global_bonus_records
from .heroes import heroes
from .inputs import Inputs, require
from .kibos import kibos


def build_registry(tables_dir=None, text_dir=None, sources_dir=None, out_dir=None, data_version=DATA_VERSION):
    tables_dir = tables_dir or os.environ.get("APW_TABLES_DIR")
    text_dir = text_dir or os.environ.get("APW_TEXT_DIR")
    missing = []
    if not tables_dir:
        missing.append("数值 TSV 目录（--tables-dir 或 APW_TABLES_DIR）")
    if not text_dir:
        missing.append("中文 CSV 目录（--text-dir 或 APW_TEXT_DIR）")
    require(not missing, "请指定" + "和".join(missing))

    tables = Path(tables_dir)
    text = Path(text_dir)
    require(tables.is_dir(), f"数值 TSV 目录不存在或不是目录：{tables}")
    require(text.is_dir(), f"中文 CSV 目录不存在或不是目录：{text}")
    sources = rules_dir(sources_dir)
    require(sources.is_dir(), f"规则目录不存在或不是目录：{sources}")
    out_dir = out_dir or os.environ.get("APW_REGISTRY_OUT_DIR")
    if out_dir is None:
        checkout = checkout_root()
        require(checkout is not None, "安装版编译注册表须指定 --out-dir 或 APW_REGISTRY_OUT_DIR")
        out_dir = checkout / "data" / "registry"

    inputs = Inputs(tables, text, sources)
    context = CompilationContext(inputs)
    generated_at = datetime.now(timezone.utc)
    envelopes: dict[str, RegistryEnvelope] = {}

    def compile_records(name, builder, *args):
        inputs.used.clear()
        records = RECORD_MODELS[name].model_validate(builder(context, *args)).model_dump(mode="json")
        if name != "core_dict":
            inputs.used.add("tsv/battle_info.tsv")
        if name == "actions":
            inputs.used.update(envelopes["heroes"].source_hashes)
            inputs.used.update(envelopes["kibos"].source_hashes)
        hashes = {key: inputs.hashes[key] for key in sorted(inputs.used)}
        envelopes[name] = RegistryEnvelope(
            data_version=str(data_version), schema_version=SCHEMA_VERSION, generated_at=generated_at,
            source_hashes=hashes, records=records,
        )

    compile_records("core_dict", core_dict)
    for name, builder in (
        ("heroes", heroes), ("equips", equips), ("soulessence", soulessence),
        ("kibos", kibos), ("globals", global_bonus_records), ("enemies", enemies),
    ):
        compile_records(name, builder)
    compile_records("actions", actions, envelopes["heroes"].records, envelopes["kibos"].records)
    _publish(Path(out_dir).resolve(), envelopes)
    return envelopes


def _publish(out: Path, envelopes: dict[str, RegistryEnvelope]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    lock = out / ".registry-build.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError(f"该目录已有注册表编译任务：{out}") from exc
    try:
        with tempfile.TemporaryDirectory(dir=out, prefix=".build-") as scratch:
            staging = Path(scratch)
            backup = staging / "previous"
            backup.mkdir()
            for name, envelope in envelopes.items():
                filename = f"{name}.json"
                (staging / filename).write_text(envelope.model_dump_json() + "\n", encoding="utf-8")
                if (out / filename).exists():
                    shutil.copy2(out / filename, backup / filename)
            published = []
            try:
                for name in envelopes:
                    filename = f"{name}.json"
                    (staging / filename).replace(out / filename)
                    published.append(filename)
            except (OSError, KeyboardInterrupt):
                for filename in reversed(published):
                    previous = backup / filename
                    if previous.exists():
                        previous.replace(out / filename)
                    else:
                        (out / filename).unlink()
                raise
    finally:
        lock.unlink()


def print_build(envelopes: dict[str, RegistryEnvelope]) -> None:
    first = envelopes["core_dict"]
    hashes = {key: value for envelope in envelopes.values() for key, value in envelope.source_hashes.items()}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    print(f"数据版本 {first.data_version} | Schema {first.schema_version} | SHA-256 {fingerprint}")
    for name, envelope in envelopes.items():
        counts = " / ".join(f"{key} {len(rows)}" for key, rows in envelope.records.items())
        print(f"{name}.json  {counts}")
