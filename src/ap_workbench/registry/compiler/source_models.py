"""YAML rule sources and entity-specific action data."""

from typing import Any, Literal

from pydantic import Field, model_validator

from ...domain.common import CustomTarget, Element, Model, Profession, TargetScope, TriggerEvent
from ..action_schema import ActionBlueprint, ActionName, HeroActions, KiboActionBranches, KiboActions


class HeroMeta(Model):
    hero_id: int
    name: str
    rarity: Literal[4, 5]
    profession_id: Profession
    elements: list[Element] = Field(min_length=1, max_length=2)
    break_base: Literal[375, 560, 770]
    parry_ratio: Literal[0.07, 0.10]
    star_gift_template: Literal["A1", "A2", "A3", "A4", "B1", "B2", "B3"]
    has_favorability: bool


class ValueRef(Model):
    element_id: int | None = None
    element_suffix: int | None = Field(default=None, ge=0, le=999)
    key: int = 1
    unit: Literal["bp", "flat", "bp_per_bp"] = "bp"

    @model_validator(mode="after")
    def validate_selector(self):
        if (self.element_id is None) == (self.element_suffix is None):
            raise ValueError("Specify one element ID or suffix")
        return self


class StaticRule(Model):
    attr_id: int
    value: int | ValueRef
    tags: tuple[str, ...] = ()


class DisplayPercent(Model):
    display_percent_index: int = Field(ge=0)
    negate: bool = False


class EffectRule(Model):
    channel: str
    stage: Literal["stage3_base", "stage3_pct", "stage3_flat", "special"] = "stage3_flat"
    value: float | ValueRef | DisplayPercent
    target: TargetScope | CustomTarget = "self"
    duration: float | None = Field(default=None, gt=0)
    stacks: int = Field(default=1, ge=1)
    independent_duration: bool = False
    unique: str | None = None
    tags: tuple[str, ...] = ()
    notes: str = ""


class TriggerRule(Model):
    event: TriggerEvent
    condition: dict[str, Any] | str | None = None
    effects: list[EffectRule] = Field(default_factory=list)
    conversions: list[dict[str, Any]] = Field(default_factory=list)
    active: bool = True
    notes: str = ""


class Rule(Model):
    kind: Literal["static", "trigger", "hybrid", "noncombat"] = "trigger"
    static: list[StaticRule] = Field(default_factory=list)
    triggers: list[TriggerRule] = Field(default_factory=list)


class EquipRules(Model):
    entries: dict[int, Rule]
    sets: dict[int, Rule]


class HeroRules(Model):
    heroes: list[HeroMeta]
    star_gift_templates: dict[str, tuple[int, int, int, int]]
    skill_rules: dict[int, dict[int, Rule]] = Field(default_factory=dict)
    grade_rules: dict[int, dict[int, Rule]] = Field(default_factory=dict)


class KiboRules(Model):
    factor_families: dict[int, Rule]
    intrinsic_skills: dict[int, Rule]
    factors: dict[int, Rule] = Field(default_factory=dict)


class GlobalRules(Model):
    abyss_buffs: dict[int, Rule]

class HeroActionSource(HeroActions):
    hero_ids: list[int] = Field(min_length=1, max_length=2)
    hero_overrides: dict[int, dict[ActionName, ActionBlueprint]] = Field(default_factory=dict)

class KiboActionSource(KiboActions):
    pet_id: int


class KiboBranchSource(KiboActionBranches):
    pet_ids: list[int] = Field(min_length=1)
    base: ActionBlueprint | None = None
