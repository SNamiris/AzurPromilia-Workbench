"""Read and cache a consistent batch of runtime registry records."""

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..paths import registry_dir
from .schema import REGISTRIES, RegistryEnvelope


@dataclass(frozen=True)
class RegistrySnapshot:
    records: dict[str, dict]
    data_version: str
    schema_version: str
    generated_at: datetime


FileStamp = tuple[int, int, int]


class _RegistryChanged(ValueError):
    pass


def _registry_stamp(directory: Path) -> tuple[FileStamp, ...]:
    try:
        states = [(directory / f"{name}.json").stat() for name in REGISTRIES]
    except FileNotFoundError as exc:
        raise ValueError(f"注册表缺失，请运行 build-registry：{exc.filename}") from exc
    return tuple((state.st_mtime_ns, state.st_size, state.st_ino) for state in states)


@lru_cache(maxsize=4)
def _load(directory: Path, stamp: tuple[FileStamp, ...]) -> RegistrySnapshot:
    envelopes = {
        name: RegistryEnvelope.model_validate_json((directory / f"{name}.json").read_bytes())
        for name in REGISTRIES
    }
    if _registry_stamp(directory) != stamp:
        raise _RegistryChanged("读取期间注册表已更新，请重试")
    versions = {(item.data_version, item.schema_version, item.generated_at) for item in envelopes.values()}
    if len(versions) != 1:
        raise ValueError("注册表来自不同编译批次，请重新运行 build-registry")
    data_version, schema_version, generated_at = versions.pop()
    records = {name: envelope.records for name, envelope in envelopes.items()}
    return RegistrySnapshot(records, data_version, schema_version, generated_at)


def load_registry_snapshot(directory: Path | None = None) -> RegistrySnapshot:
    folder = registry_dir(directory)
    stamp = _registry_stamp(folder)
    try:
        try:
            return _load(folder, stamp)
        except _RegistryChanged:
            return _load(folder, _registry_stamp(folder))
    except FileNotFoundError as exc:
        raise ValueError(f"注册表缺失，请运行 build-registry：{exc.filename}") from exc


def load_registry(directory: Path | None = None) -> dict[str, dict]:
    return load_registry_snapshot(directory).records


def find_record(records: dict[str, Any], key: int | str, kind: str) -> tuple[int, dict]:
    if str(key) in records:
        return int(key), records[str(key)]
    matches = [(int(record_id), row) for record_id, row in records.items() if row["name"] == key]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ValueError(f"{kind}名称 {key!r} 对应多个 ID，请使用 ID")
    raise ValueError(f"未知{kind} {key!r}")
