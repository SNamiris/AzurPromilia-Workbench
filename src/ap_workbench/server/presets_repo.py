"""Read merged presets and persist changes in the user library."""

import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import yaml
from fastapi import HTTPException
from pydantic import ValidationError

from ap_workbench.domain.rotation import INITIAL_SLOT_PREFIX, LEADING_TRIVIA, RotationConfig
from ap_workbench.domain.team import GlobalBonusConfig, HeroPresetConfig, KiboBuildConfig, TeamBuildConfig
from ap_workbench.engine.combat.enemy import build_enemy, poise_profile
from ap_workbench.engine.rotation.dsl import validate_rotation_config
from ap_workbench.engine.stats.equip import build_equip
from ap_workbench.engine.stats.global_bonuses import validate_global_ids
from ap_workbench.engine.stats.hero import build_hero
from ap_workbench.engine.stats.kibo import build_kibo, calc_crown_aptitude
from ap_workbench.engine.stats.soulessence import build_soulessence
from ap_workbench.engine.stats.team import build_team
from ap_workbench.registry.loader import find_record

from .contracts.presets import (
    GlobalPresetDocument,
    HeroPresetDocument,
    KiboPresetDocument,
    PresetInput,
    PresetKind,
    PresetResponse,
    RotationPresetDocument,
    TeamPresetDocument,
)
from .errors import validation_detail

PRESET_MODELS = {
    "teams": TeamBuildConfig,
    "heroes": HeroPresetConfig,
    "kibos": KiboBuildConfig,
    "globals": GlobalBonusConfig,
    "rotations": RotationConfig,
}
PRESET_DOCUMENTS = {
    "teams": TeamPresetDocument,
    "heroes": HeroPresetDocument,
    "kibos": KiboPresetDocument,
    "globals": GlobalPresetDocument,
    "rotations": RotationPresetDocument,
}
PRESET_NAME = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fa5]{1,64}")
DEVICE_NAME = re.compile(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", re.I)


def _valid_name(name: str) -> bool:
    return PRESET_NAME.fullmatch(name) is not None and DEVICE_NAME.fullmatch(name) is None


def _check_name(name: str) -> None:
    if not _valid_name(name):
        raise HTTPException(400, "预设名称须为 1～64 位的中英文、数字、下划线或连字符")


def _safe_directory(root: Path, kind: PresetKind) -> Path:
    directory = root / kind
    if directory.is_symlink() or directory.resolve() != directory:
        raise HTTPException(400, "预设路径无效")
    return directory


def _safe_file(directory: Path, name: str) -> Path:
    path = directory / f"{name}.yaml"
    if path.is_symlink() or path.resolve().parent != directory:
        raise HTTPException(400, "预设路径无效")
    return path


def _scan(directory: Path) -> dict[str, Path]:
    try:
        paths = sorted(directory.iterdir(), key=lambda path: (path.stem.casefold(), path.name))
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise HTTPException(503, f"预设目录不可用：{exc}") from exc

    presets = {}
    for path in paths:
        if path.suffix.casefold() == ".yaml" and _valid_name(path.stem) and not path.is_symlink() and path.is_file():
            presets.setdefault(path.stem.casefold(), path)
    return presets


def _parse_yaml(text, model):
    try:
        return model.model_validate(yaml.safe_load(text))
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        location = f"（第 {mark.line + 1} 行，第 {mark.column + 1} 列）" if mark else ""
        raise ValueError(f"YAML 格式错误{location}") from exc


def _read_preset(path: Path, kind: PresetKind):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise HTTPException(404, "预设不存在") from exc
    return _parse_yaml(text, PRESET_MODELS[kind]), text


def _write_preset(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as output:
            temp = Path(output.name)
            output.write(text)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _preset_metadata(path: Path, protected=False, conflict=False):
    return {
        "name": path.stem, "updated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc),
        "source": "builtin" if protected else "user", "protected": protected, "conflict": conflict,
    }


class PresetRepository:
    def __init__(self, builtin_root: Path, user_root: Path):
        self.builtin_root = builtin_root.resolve()
        self.user_root = user_root.resolve()
        self._lock = Lock()

    def list(self, kind: PresetKind, registry) -> list[dict]:
        with self._lock:
            builtin = _scan(_safe_directory(self.builtin_root, kind))
            user = {} if self.user_root == self.builtin_root else _scan(_safe_directory(self.user_root, kind))
            results = []
            for key in sorted(builtin.keys() | user.keys()):
                path = builtin.get(key) or user[key]
                protected = key in builtin
                try:
                    item = _preset_metadata(path, protected, protected and key in user)
                except FileNotFoundError:
                    continue
                try:
                    config, _ = _read_preset(path, kind)
                    item.update(PRESET_SUMMARIES[kind](config, registry))
                except HTTPException as exc:
                    if exc.status_code == 404:
                        continue
                    raise
                except ValidationError as exc:
                    item["error"] = validation_detail(exc)
                except (OSError, ValueError) as exc:
                    item["error"] = str(exc)
                results.append(item)
            return results

    def read(self, kind: PresetKind, name: str, require_registry) -> PresetResponse:
        _check_name(name)
        with self._lock:
            key = name.casefold()
            directory = _safe_directory(self.builtin_root, kind)
            path = _scan(directory).get(key)
            protected = path is not None
            if path is None:
                directory = _safe_directory(self.user_root, kind)
                path = _scan(directory).get(key) or _safe_file(directory, name)
            try:
                config, text = _read_preset(path, kind)
                if kind == "rotations":
                    conflict = protected and self.user_root != self.builtin_root and key in _scan(
                        _safe_directory(self.user_root, kind),
                    )
                    summary = _preset_metadata(path, protected, conflict) | _rotation_preset_summary(config, require_registry())
                    return RotationPresetDocument(name=path.stem, config=config, yaml_text=text, summary=summary)
                return PRESET_DOCUMENTS[kind](name=path.stem, config=config, yaml_text=text)
            except OSError as exc:
                raise HTTPException(503, f"读取预设失败：{exc}") from exc

    def save(self, kind: PresetKind, name: str, body: PresetInput, require_registry, *, create_only=False) -> PresetResponse:
        _check_name(name)
        with self._lock:
            path = self._user_path(kind, name, "内置示例受保护，请使用其他名称另存")
            if create_only and path.exists():
                raise HTTPException(400, "该预设已存在，请确认覆盖后重试")
            model = PRESET_MODELS[kind]
            config = model.model_validate(body.config) if body.config is not None else _parse_yaml(body.yaml_text, model)
            validate = build_team if kind == "teams" else PRESET_SUMMARIES[kind]
            summary = validate(config, require_registry())
            text = _dump_preset(config)
            if kind == "rotations":
                config = _parse_yaml(text, model)
            try:
                _write_preset(path, text)
                if kind == "rotations":
                    return RotationPresetDocument(name=path.stem, config=config, yaml_text=text,
                                                  summary=_preset_metadata(path) | summary)
                return PRESET_DOCUMENTS[kind](name=path.stem, config=config, yaml_text=text)
            except OSError as exc:
                raise HTTPException(503, f"写入预设失败：{exc}") from exc

    def delete(self, kind: PresetKind, name: str) -> None:
        _check_name(name)
        with self._lock:
            path = self._user_path(kind, name, "内置示例不能删除")
            try:
                path.unlink()
            except FileNotFoundError as exc:
                raise HTTPException(404, "预设不存在") from exc
            except OSError as exc:
                raise HTTPException(503, f"删除预设失败：{exc}") from exc

    def _user_path(self, kind: PresetKind, name: str, protected_message: str) -> Path:
        key = name.casefold()
        if key in _scan(_safe_directory(self.builtin_root, kind)):
            raise HTTPException(400, protected_message)
        if self.user_root == self.builtin_root:
            raise HTTPException(400, "用户预设目录不能与内置预设目录相同")
        directory = _safe_directory(self.user_root, kind)
        return _scan(directory).get(key) or _safe_file(directory, name)


def _hero_preset_summary(config, registry):
    hero = build_hero(config.hero, registry)
    equips = build_equip(config.equips, registry)
    soul = build_soulessence(config.soulessence, hero.profession_id, registry) if config.soulessence else None
    return {"hero_id": hero.hero_id, "hero_name": hero.name, "level": config.hero.level,
            "grade": config.hero.grade, "soulessence_name": soul.name if soul else None,
            "equip_count": len(equips.pieces)}


def _kibo_preset_summary(config, registry):
    kibo = build_kibo(config, registry)
    score, label = calc_crown_aptitude(kibo.pet_id, config.potentials, registry)
    return {"pet_id": kibo.pet_id, "pet_name": kibo.name, "level": config.level,
            "starsoul_stage": config.starsoul_stage, "favorability": config.favorability,
            "factor_count": len(config.factors), "crown_aptitude": {"score": score, "label": label}}


def _team_preset_summary(config, registry):
    heroes = registry["heroes"]["heroes"]
    names = []
    for slot in config.slots:
        key = str(slot.hero.hero_id).replace("(女)", "（女）").replace("(男)", "（男）")
        try:
            names.append(find_record(heroes, key, "角色")[1]["name"])
        except ValueError:
            names.append(key)
    return {"heroes": names}


def _global_preset_summary(config, registry):
    validate_global_ids(config, registry["globals"])
    icon = config.kibo_iconography
    return {
        "enabled": config.enabled,
        "totem_count": sum(level > 0 for level in config.totems.values()),
        "iconography_summary": {
            "mode": icon.mode, "default_level": icon.default_level,
            "element_count": len(icon.element_levels),
            "element_total_count": sum(bool(totals.to_table_attrs()) for totals in icon.element_totals.values()),
            "pet_override_count": len(icon.pet_overrides),
        },
        "abyss_count": len(config.abyss_buff_ids),
        "custom_count": sum(mod.enabled for mod in config.custom_modifiers),
    }


def _rotation_preset_summary(config, registry):
    if config.slot_count not in (1, 2, 3):
        raise ValueError("保存轴预设须指定 1～3 人编队人数（slot_count）")
    parsed = validate_rotation_config(config, config.slot_count)
    target = build_enemy(config.enemy, registry)
    steps = parsed["summary"]
    combo_count = steps["combo_count"] + len(config.combo_insertions)
    script = " ".join([f"@{config.initial_slot}", *(token["text"] for token in parsed["tokens"])])
    return {
        "slot_count": config.slot_count, "initial_slot": config.initial_slot, "step_count": steps["step_count"],
        "combo_count": combo_count, "has_combo": combo_count > 0, "enemy_id": target.enemy_id,
        "enemy_name": target.name, "enemy_type": target.enemy_type, "enemy_level": target.level,
        "enemy_poise_profile": poise_profile(target), "timing_mode": config.timing_mode, "crit_mode": config.crit_mode,
        "kibo_auto_skill_mode": config.kibo_auto_skill_mode, "include_kibo_damage": config.include_kibo_damage,
        "script_preview": script[:120] + ("…" if len(script) > 120 else ""),
    }


PRESET_SUMMARIES = {"teams": _team_preset_summary, "heroes": _hero_preset_summary,
                    "kibos": _kibo_preset_summary, "globals": _global_preset_summary, "rotations": _rotation_preset_summary}


def _integer_hero_keys(slot):
    slot["hero"]["skill_levels"] = {int(key): value for key, value in slot["hero"]["skill_levels"].items()}
    for piece in slot["equips"]["pieces"]:
        if "skill_entries" in piece:
            piece["skill_entries"] = {int(key): value for key, value in piece["skill_entries"].items()}


def _integer_kibo_keys(kibo):
    kibo["factors"] = {int(key): value for key, value in kibo["factors"].items()}
    kibo["potentials"] = {int(key) if key.isdecimal() else key: value for key, value in kibo["potentials"].items()}


def _integer_global_keys(data):
    data["totems"] = {int(key): value for key, value in data["totems"].items()}
    icon = data["kibo_iconography"]
    for field in ("element_levels", "element_totals", "pet_overrides"):
        icon[field] = {int(key): value for key, value in icon[field].items()}


def _dump_preset(config):
    data = config.model_dump(mode="json", exclude_none=True)
    # Persist JSON-native enum values with integer keys for IDs and slot numbers.
    if isinstance(config, TeamBuildConfig):
        _integer_global_keys(data["global_bonuses"])
        for slot in data["slots"]:
            _integer_hero_keys(slot)
            if "kibo" in slot:
                _integer_kibo_keys(slot["kibo"])
    elif isinstance(config, HeroPresetConfig):
        _integer_hero_keys(data)
    elif isinstance(config, KiboBuildConfig):
        _integer_kibo_keys(data)
    elif isinstance(config, RotationConfig):
        script = config.script
        start = LEADING_TRIVIA.match(script).end()
        if not INITIAL_SLOT_PREFIX.match(script, start):
            if start == len(script) and "#" in script.rsplit("\n", 1)[-1]:
                script += "\n"
                start += 1
            data["script"] = f"{script[:start]}@{config.initial_slot} {script[start:]}"
    else:
        _integer_global_keys(data)
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
