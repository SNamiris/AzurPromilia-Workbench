"""Envelopes and record schemas for the eight compiled registries."""

from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from ..domain.common import Model
from .action_schema import CommonActions, HeroActions, KiboActions, KiboFallbackActions

SCHEMA_VERSION = "4.0.0"
DATA_VERSION = "35102511"
REGISTRIES = ("core_dict", "heroes", "equips", "soulessence", "kibos", "globals", "enemies", "actions")

class CoreRecords(Model):
    battle_info: dict[str, Any]
    elements: dict[str, Any]
    professions: dict[str, Any]
    level_pressure: dict[str, float]


class HeroRecords(Model):
    heroes: dict[str, Any]
    level_templates: dict[str, Any]
    skills: dict[str, Any]
    star_gift_templates: dict[str, Any]


class EquipRecords(Model):
    equips: dict[str, Any]
    quality: dict[str, Any]
    main: dict[str, Any]
    skillentry: dict[str, Any]
    entries: dict[str, Any]
    sets: dict[str, Any]


class SoulessenceRecords(Model):
    soulessence: dict[str, Any]
    values: dict[str, Any]
    ranks: dict[str, Any]
    grades: dict[str, Any]


class KiboRecords(Model):
    kibos: dict[str, Any]
    battle_templates: dict[str, Any]
    duel_templates: dict[str, Any]
    potentials: dict[str, Any]
    aptitude: list[dict[str, Any]]
    grade: list[dict[str, Any]]
    starsoul: dict[str, Any]
    favorability: dict[str, Any]
    inheritance: list[dict[str, Any]]
    factors: dict[str, Any]
    factor_types: dict[str, str]
    intrinsic_skills: dict[str, Any]
    skills: dict[str, Any]
    skill_unlocks: dict[str, list[dict[str, int]]]


class GlobalRecords(Model):
    totems: dict[str, Any]
    iconography: dict[str, Any]
    abyss_buffs: dict[str, Any]


class EnemyRecords(Model):
    enemies: dict[str, Any]
    difficulty_curves: dict[str, Any]
    packs: dict[str, Any]
    property_skills: dict[str, Any]

class ActionRecords(Model):
    common: CommonActions
    heroes: dict[int, HeroActions]
    kibos: dict[int, KiboActions]
    kibo_fallbacks: dict[int, KiboFallbackActions]


RECORD_MODELS = dict(zip(REGISTRIES, (
    CoreRecords, HeroRecords, EquipRecords, SoulessenceRecords, KiboRecords, GlobalRecords, EnemyRecords, ActionRecords,
)))


class RegistryEnvelope(Model):
    data_version: str = Field(min_length=1)
    schema_version: Literal["4.0.0"]
    generated_at: datetime
    source_hashes: dict[str, str] = Field(min_length=1)
    records: dict[str, Any]
