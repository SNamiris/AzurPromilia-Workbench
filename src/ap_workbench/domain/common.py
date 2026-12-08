"""Base validation, IDs, precision, and shared combat terminology."""

from enum import IntEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, PlainSerializer, PlainValidator

from ..precision import f32

Float32 = Annotated[
    float,
    PlainValidator(f32, json_schema_input_type=float),
    PlainSerializer(float, return_type=float, when_used="json"),
]
IdOrName = int | str
Condition = dict[str, Any] | str | None
TargetScope = Literal["self", "partner", "team", "enemy", "elem_allies", "active_hero"]
CustomTarget = Literal["team_heroes", "team_kibos", "all", "slot_hero", "slot_kibo"]
BattleStage = Literal["stage3_base", "stage3_pct", "stage3_flat", "special"]
TriggerEvent = Literal[
    "always_in_combat", "on_enter", "on_exit", "on_cast", "on_hit", "on_crit",
    "on_consume_mark", "on_gain_mark", "on_apply_mark", "on_overlimit", "on_break", "on_heal", "on_shield",
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True, json_schema_serialization_defaults_required=True)


class Element(IntEnum):
    NONE = 0
    FIRE = 1
    WIND = 2
    EARTH = 3
    WOOD = 4
    ICE = 5
    WATER = 6
    THUNDER = 7
    LIGHT = 8
    DARK = 9


class Profession(IntEnum):
    BURST = 1
    BREAKER = 2
    ASSAULT = 3
    AMPLIFIER = 4
    SUPPORT = 5


class EquipSlot(IntEnum):
    WEAPON = 1
    TOP = 2
    BOTTOM = 3
    EARRING = 4
    RING = 5
