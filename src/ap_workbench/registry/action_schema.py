"""Action blueprints shared by source YAML and compiled runtime records."""

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, StringConstraints, model_validator

from ..domain.combat import DamageTrack
from ..domain.common import Condition, Element, Model
from ..domain.effects import BuffSpec, ConversionSpec

ELEMENT_NAMES = {element.name.lower(): element for element in Element}
ActionElement = Annotated[Element, BeforeValidator(lambda value: ELEMENT_NAMES.get(value, value) if isinstance(value, str) else value)]
ActionName = Annotated[str, StringConstraints(pattern=r"^(a[1-6]?|a\*|z[2-3]?|z\*|z_fast|e|r|q|qs[1-2]|intro|outro|swap|f)$")]
ActionCategory = Literal["a", "z", "e", "r", "swap", "f"]
Nonnegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class SkillRef(Model):
    skill_id: int = Field(gt=0)
    display_index: int = Field(default=0, ge=0)
    share: Nonnegative = 1.0
    level_shares: dict[Annotated[int, Field(ge=1)], Nonnegative] = Field(default_factory=dict)


class SkillRole(Model):
    slot: Literal[0, 1, 2, 3]
    display_index: int = Field(default=0, ge=0)
    share: Nonnegative = 1.0


class BranchOverride(Model):
    condition: dict[str, Any]
    skill_ref: SkillRef | None = None
    mult: Nonnegative | None = None

    @model_validator(mode="after")
    def validate_multiplier(self):
        if (self.skill_ref is None) == (self.mult is None):
            raise ValueError("条件分支须指定一个 skill_ref 或 mult")
        return self


class MarkConsumeOp(Model):
    elements: list[ActionElement] = Field(min_length=1)
    max_count: int = Field(ge=1)
    trigger_overlimit: bool = True
    apply_pursuit: bool = False
    condition: Condition = None


class ActionBuffOp(Model):
    at: Literal["cast", "hit_last", "end"]
    condition: Condition = None
    buff: BuffSpec | None = None
    buff_value_ref: SkillRef | None = Field(default=None, exclude_if=lambda ref: ref is None)
    hero_grade_stack_caps: dict[Annotated[int, Field(ge=1, le=6)], Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda caps: not caps,
    )
    conversion: ConversionSpec | None = None
    state_set: str | None = None
    state_add: str | None = None
    state_clear: str | None = None
    value: int = 1
    duration_sec: Positive | None = None
    max_stacks: int = Field(default=1, ge=1)
    cap: int | None = None

    @model_validator(mode="after")
    def validate_effect(self):
        if sum(effect is not None for effect in (
            self.buff, self.conversion, self.state_set, self.state_add, self.state_clear,
        )) != 1:
            raise ValueError("Buff 操作须指定一个增益、转化或状态动作")
        if self.buff is None and (self.buff_value_ref is not None or self.hero_grade_stack_caps):
            raise ValueError("技能倍率及弦数叠层上限须用于增益")
        return self


class HitBlueprint(Model):
    t: Nonnegative
    detached: bool = False
    launch_t: Nonnegative | None = None
    element: ActionElement | None = None
    scaling_stat: Literal["atk", "def_", "max_hp", "mastery"] = "atk"
    skill_ref: SkillRef | None = None
    skill_role: SkillRole | None = None
    mult: Nonnegative | None = None
    condition: Condition = None
    branches: list[BranchOverride] = Field(default_factory=list)
    track: DamageTrack = "normal"
    tags: tuple[str, ...] = ()
    poise_mult: Nonnegative = 0.0
    mark_add: dict[ActionElement, Annotated[int, Field(ge=1)]] = Field(default_factory=dict)
    copy_last_mark: int = Field(default=0, ge=0)
    mark_consume: list[MarkConsumeOp] = Field(default_factory=list)
    heal: bool = False
    buff_ops: list[ActionBuffOp] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_multiplier(self):
        if sum(value is not None for value in (self.skill_ref, self.skill_role, self.mult)) != 1:
            raise ValueError("命中段须指定一个倍率来源")
        if self.launch_t is not None and (not self.detached or self.launch_t > self.t):
            raise ValueError("脱手启动时点须早于或等于命中时点")
        if Element.NONE in self.mark_add or any(Element.NONE in op.elements for op in self.mark_consume):
            raise ValueError("无属性不能产耗印记")
        return self


class ActionBlueprint(Model):
    full_duration: Nonnegative
    skill_id: int | None = Field(default=None, gt=0)
    anim_duration: Positive | None = None
    settle_detached_tail: bool = Field(default=False, exclude_if=lambda value: not value)
    cancel_to: dict[ActionName, Nonnegative] = Field(default_factory=dict)
    preserve_combo: bool = False
    repeat_unit_duration: Positive | None = None
    default_repeat_count: int = Field(default=1, ge=1)
    replace_pending: str | None = None
    hits: list[HitBlueprint] = Field(default_factory=list)
    buff_ops: list[ActionBuffOp] = Field(default_factory=list)


class TransitionOverride(Model):
    prev: ActionName
    next: ActionName
    override_action: ActionName | None = None
    prev_duration_override: Nonnegative | None = None
    next_duration_override: Nonnegative | None = None
    require_state: str | None = None


class CommonActions(Model):
    q_main_duration: Positive
    swap_duration: Positive
    intro_duration: Positive
    cancel_intro_duration: Positive
    combo_duration: Positive
    default_ai_gap_sec: Nonnegative
    actions: dict[ActionName, ActionBlueprint]


class HeroActions(Model):
    actions: dict[ActionName, ActionBlueprint]
    state_actions: dict[str, dict[ActionName, ActionBlueprint]] = Field(default_factory=dict)
    transitions: list[TransitionOverride] = Field(default_factory=list)

class KiboActions(Model):
    q: ActionBlueprint
    small_skills: list[ActionBlueprint] = Field(min_length=1, max_length=2)
    break_skill: ActionBlueprint

class KiboFallbackActions(Model):
    q: ActionBlueprint | None
    small_skills: list[ActionBlueprint]
    break_skill: ActionBlueprint | None
