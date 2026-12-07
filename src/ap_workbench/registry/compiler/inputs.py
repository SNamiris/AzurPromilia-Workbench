"""Read and hash a single byte snapshot of each compiler input."""

import csv
import hashlib
from collections import defaultdict
from io import StringIO
from pathlib import Path

import yaml

from ...precision import to_i32


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_tsv(text: str, name: str) -> list[dict[str, str]]:
    stream = StringIO(text, newline="")
    lines = (line for line in stream if line.strip() and not line.startswith("#"))
    reader = csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE)
    rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows), f"{name}: 行列数不匹配")
    return rows


def read_text(text: str, name: str) -> dict[str, str]:
    reader = csv.DictReader(StringIO(text, newline=""))
    require(reader.fieldnames == ["id", "vstring_key", "text"], f"{name}: 中文表列名不匹配")
    return {row["id"]: row["text"] for row in reader}

def require(condition, message: str) -> None:
    if not condition:
        raise ValueError(message)


def vector(raw: str) -> list[int]:
    return [int(value) for value in raw.split("|") if value]


def numeric(raw: str) -> int | float:
    if "." in raw or "e" in raw.lower():
        return float(raw)
    value = int(raw)
    return to_i32(value) if -(2**31) <= value < 2**32 else value


def pairs(raw: str) -> dict[str, int | float]:
    entries = {}
    for term in raw.split("|") if raw else ():
        key, value = term.split("#")
        if value:
            entries[key] = numeric(value)
    return entries


def index(rows, key: str = "id") -> dict:
    result = {}
    for row in rows:
        value = row[key]
        require(value not in result, f"{key}={value} 重复")
        result[value] = row
    return result


def group(rows, key: str) -> dict:
    result = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return dict(result)


class Inputs:
    def __init__(self, tables: Path, text: Path, sources: Path):
        self.dirs = {"tsv": tables, "csv": text, "yaml": sources}
        self.cache = {}
        self.hashes = {}
        self.used = set()

    def read(self, name: str, kind: str):
        key = f"{kind}/{name}.{kind}"
        self.used.add(key)
        if key not in self.cache:
            path = (self.dirs[kind] / f"{name}.{kind}").resolve()
            require("tables_all" not in {part.lower() for part in path.parts}, "tables_all 不是允许的表源")
            raw = path.read_bytes()
            self.hashes[key] = hashlib.sha256(raw).hexdigest()
            text = raw.decode("utf-8-sig")
            if kind == "yaml":
                self.cache[key] = yaml.safe_load(text)
            else:
                parser = read_tsv if kind == "tsv" else read_text
                self.cache[key] = parser(text, path.name)
        return self.cache[key]

    def table(self, name):
        return self.read(name, "tsv")

    def text(self, name):
        return self.read(name, "csv")

    def rules(self, name):
        return self.read(name, "yaml")

    def localized(self, table, row, *fields):
        lookup = self.text(table)
        return {field: "|".join(lookup.get(part, "") for part in row[field].split("|"))
                if "|" in row[field] else lookup.get(row[field], "") for field in fields}
