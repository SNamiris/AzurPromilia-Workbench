"""Triggers, attribute conversions, and battle modifiers."""

from typing import Literal

from pydantic import Field, model_validator

from .common import BattleStage, Condition, CustomTarget, Float32, Model, TargetScope, TriggerEvent


class BuffSpec(Model):
    id: str
    name: str
    source: str
    target_scope: TargetScope | CustomTarget = "self"
    slot_index: int | None = Field(default=None, ge=1, le=3, exclude_if=lambda value: value is None)
    stat_channel: str
    stage: BattleStage
    value: Float32
    tags: tuple[str, ...] = ()
    duration_sec: Float32 | None = None
    max_stacks: int = Field(default=1, ge=1)
    stack_rule: Literal["refresh", "stack", "unique_team_source"] = "refresh"
    independent_duration: bool = Field(default=False, exclude_if=lambda enabled: not enabled)
    team_unique_key: str | None = None
    notes: str = ""

    @model_validator(mode="after")
    def validate_team_key(self):
        if self.stack_rule == "unique_team_source" and not self.team_unique_key:
            raise ValueError("unique_team_source requires a team_unique_key")
        if self.independent_duration and (self.stack_rule != "stack" or not self.duration_sec or self.duration_sec <= 0):
            raise ValueError("独立计时须用于具有正持续时间的可叠层增益")
        return self


class ConversionSpec(Model):
    id: str
    name: str
    source: str
    source_owner: Literal["self", "kibo", "partner", "target_ally"]
    source_stat: str
    source_stage: Literal["stage1_base", "stage2_live"] = "stage2_live"
    base_offset: Float32 = 0
    slope: Float32
    cap: Float32 | None = None
    target_owner: Literal["self", "kibo", "partner", "target_ally", "team", "team_heroes", "enemy", "active_hero"]
    target_stat: str
    target_stage: BattleStage
    team_unique_key: str | None = Field(default=None, min_length=1, exclude_if=lambda value: value is None)
    max_stacks: int = Field(default=1, ge=1, exclude_if=lambda value: value == 1)
    duration_sec: Float32 | None = Field(default=None, exclude_if=lambda value: value is None)
    condition: Condition = None
    notes: str = ""


class TriggerSpec(Model):
    id: str
    name: str
    source: str
    event: TriggerEvent
    condition: Condition = None
    effects: list[BuffSpec | ConversionSpec] = Field(default_factory=list)
    active: bool = True
    notes: str = ""


class Stage3ModifierPool(Model):
    battle_base_delta: dict[str, Float32] = Field(default_factory=dict)
    battle_pct: dict[str, Float32] = Field(default_factory=dict)
    battle_flat: dict[str, Float32] = Field(default_factory=dict)
    tagged_modifiers: list[BuffSpec] = Field(default_factory=list)
    overrides: dict[str, Float32] = Field(default_factory=dict)
