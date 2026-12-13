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
HeroGrade = Annotated[int, Field(ge=1, le=6)]


class SkillRef(Model):
    skill_id: int = Field(gt=0)
    display_index: int = Field(default=0, ge=0)
    share: Nonnegative = 1.0
    level_shares: dict[Annotated[int, Field(ge=1)], Nonnegative] = Field(default_factory=dict)
    element_id: int | None = Field(default=None, gt=0, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_ratio_source(self):
        if self.element_id is not None and (self.display_index or self.share != 1 or self.level_shares):
            raise ValueError("实表元素倍率不能同时配置显示倍率分配")
        return self


class SkillRole(Model):
    slot: Literal[0, 1, 2, 3]
    display_index: int = Field(default=0, ge=0)
    share: Nonnegative = 1.0


class BranchOverride(Model):
    condition: dict[str, Any]
    skill_ref: SkillRef | None = None
    mult: Nonnegative | None = None
    poise_mult: Nonnegative | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_multiplier(self):
        if self.skill_ref is not None and self.mult is not None:
            raise ValueError("条件分支只能指定一种倍率来源")
        if self.skill_ref is None and self.mult is None and self.poise_mult is None:
            raise ValueError("条件分支须覆盖伤害或削韧倍率")
        return self


class MarkConsumeOp(Model):
    elements: list[ActionElement] = Field(min_length=1)
    max_count: int = Field(ge=1)
    min_element_count: int | None = Field(default=None, ge=1, exclude_if=lambda value: value is None)
    trigger_overlimit: bool = True
    apply_pursuit: bool = False
    condition: Condition = None

    @model_validator(mode="after")
    def validate_min_element_count(self):
        if self.min_element_count is not None and self.min_element_count > self.max_count:
            raise ValueError("消耗的同属性印记下限不能超过上限")
        return self


class ActionBuffOp(Model):
    at: Literal["cast", "hit_start", "hit_last", "end"]
    condition: Condition = None
    buff: BuffSpec | None = None
    buff_amount: int = Field(default=1, ge=1, exclude_if=lambda value: value == 1)
    buff_value_ref: SkillRef | None = Field(default=None, exclude_if=lambda ref: ref is None)
    defer_until: Literal["break"] | None = Field(default=None, exclude_if=lambda value: value is None)
    window_sec: Positive | None = Field(default=None, exclude_if=lambda value: value is None)
    buff_clear: str | None = Field(default=None, min_length=1, exclude_if=lambda value: value is None)
    hero_grade_stack_caps: dict[HeroGrade, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda caps: not caps,
    )
    conversion: ConversionSpec | None = None
    state_set: str | None = None
    state_add: str | None = None
    state_clear: str | None = None
    summon_action: ActionName | None = Field(default=None, exclude_if=lambda v: v is None)
    value: int = 1
    duration_sec: Positive | None = None
    max_stacks: int = Field(default=1, ge=1)
    cap: int | None = None

    @model_validator(mode="after")
    def validate_effect(self):
        if sum(effect is not None for effect in (
            self.buff, self.buff_clear, self.conversion, self.state_set, self.state_add, self.state_clear,
            self.summon_action,
        )) != 1:
            raise ValueError("Buff 操作须指定一个增益、转化或状态动作")
        if self.buff is None and (self.buff_value_ref is not None or self.hero_grade_stack_caps):
            raise ValueError("技能倍率及弦数叠层上限须用于增益")
        if self.buff_amount != 1 and ((self.buff is None and self.conversion is None) or self.defer_until):
            raise ValueError("批量叠层须用于即时增益或转化")
        if (self.defer_until and self.buff is None) or (self.window_sec is not None and not self.defer_until):
            raise ValueError("延迟操作须指定增益和触发事件，监听时长可选")
        return self


class HitEnergy(Model):
    hero_bp: int = Field(ge=0)
    kibo_bp: int = Field(ge=0)
    interval_ms: int = Field(ge=0)
    source: str = Field(min_length=1)
    projectile: bool = False


class ActionEnergyEvent(Model):
    t: Nonnegative
    amount: Positive
    recipient: Literal["self", "owner", "team"] = "self"
    share: Literal["none", "half", "all"] = "none"
    on_hit: bool = False
    detached: bool = False
    launch_t: Nonnegative | None = Field(default=None, exclude_if=lambda value: value is None)
    condition: Condition = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_launch(self):
        if self.launch_t is not None and (not self.detached or self.launch_t > self.t):
            raise ValueError("脱手回能的启动时点须早于或等于结算时点")
        return self


class HitBlueprint(Model):
    t: Nonnegative
    detached: bool = False
    launch_t: Nonnegative | None = None
    summon_tick: bool = Field(default=False, exclude_if=lambda v: not v)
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
    grade_multipliers: dict[HeroGrade, Positive] = Field(default_factory=dict, exclude_if=lambda value: not value)
    mark_add: dict[ActionElement, Annotated[int, Field(ge=1)]] = Field(default_factory=dict)
    copy_last_mark: int = Field(default=0, ge=0)
    copy_last_mark_fallback: bool = Field(default=False, exclude_if=lambda enabled: not enabled)
    mark_consume: list[MarkConsumeOp] = Field(default_factory=list)
    heal: bool = False
    heal_target: Literal["active_hero", "self", "team_heroes", "partner"] = Field(
        default="active_hero", exclude_if=lambda v: v == "active_hero",
    )
    buff_ops: list[ActionBuffOp] = Field(default_factory=list)
    energy: HitEnergy | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_multiplier(self):
        if self.heal_target != "active_hero" and not self.heal:
            raise ValueError("受疗目标只能用于治疗段")
        if sum(value is not None for value in (self.skill_ref, self.skill_role, self.mult)) != 1:
            raise ValueError("命中段须指定一个倍率来源")
        if self.launch_t is not None and (not self.detached or self.launch_t > self.t):
            raise ValueError("脱手启动时点须早于或等于命中时点")
        if self.summon_tick and (self.launch_t is None or self.t <= self.launch_t
                                 or any(op.summon_action for op in self.buff_ops)):
            raise ValueError("召唤物命中必须晚于召唤启动帧，且不能再次召唤")
        if self.copy_last_mark_fallback and not self.copy_last_mark:
            raise ValueError("印记复制的备选属性须用于复制印记的命中")
        if Element.NONE in self.mark_add or any(Element.NONE in op.elements for op in self.mark_consume):
            raise ValueError("无属性不能产耗印记")
        return self


class ActionGradeVariant(Model):
    full_duration: Nonnegative
    cancel_to: dict[ActionName, Nonnegative] = Field(default_factory=dict)
    extra_hits: list[HitBlueprint] = Field(default_factory=list)


class PeriodicDamage(Model):
    effect: Literal["bleed", "burn", "poison", "fog_poison"]
    applications: list[Nonnegative] = Field(min_length=1)


class ActionBlueprint(Model):
    full_duration: Nonnegative
    startup_sec: Nonnegative = Field(default=0, exclude_if=lambda value: not value)
    skill_id: int | None = Field(default=None, gt=0)
    skill_recast: bool = Field(default=False, exclude_if=lambda value: not value)
    anim_duration: Positive | None = None
    settle_detached_tail: bool = Field(default=False, exclude_if=lambda value: not value)
    cancel_to: dict[ActionName, Nonnegative] = Field(default_factory=dict)
    preserve_combo: bool = False
    repeat_unit_duration: Positive | None = None
    default_repeat_count: int = Field(default=1, ge=1)
    replace_pending: str | None = None
    hits: list[HitBlueprint] = Field(default_factory=list)
    buff_ops: list[ActionBuffOp] = Field(default_factory=list)
    grade_variants: dict[HeroGrade, ActionGradeVariant] = Field(default_factory=dict, exclude_if=lambda value: not value)
    energy_events: list[ActionEnergyEvent] = Field(default_factory=list, exclude_if=lambda value: not value)
    energy_incomplete: bool = Field(default=False, exclude_if=lambda value: not value)
    periodic_damage: PeriodicDamage | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_periodic_damage(self):
        if self.periodic_damage:
            ticks = [hit for hit in self.hits if "dot" in hit.tags]
            if self.periodic_damage.effect == "fog_poison" and ticks:
                # Check the step-mode projection against the same 500602035 clock.
                # Contacts at a pulse time are added after that pulse.
                starts = sorted(self.periodic_damage.applications)
                if len(ticks) != int(round(starts[-1] - starts[0], 9) + 30):
                    raise ValueError("雾气中毒的跳数与持续时间不一致")
                for i, hit in enumerate(ticks, 1):
                    stacks = min(9, sum(t < hit.t - 1e-7 for t in starts))
                    if (not hit.skill_ref or hit.skill_ref.share != stacks or hit.skill_ref.level_shares
                            or abs(hit.t - starts[0] - i) > 1e-6):
                        raise ValueError("雾气中毒的投影段与各跳层数不一致")
                ticks = [hit.model_copy(update={"skill_ref": hit.skill_ref.model_copy(update={"share": 1})})
                         for hit in ticks]
            if not ticks or any(not h.detached or h.heal or h.energy or h.mark_add or h.mark_consume or h.buff_ops
                                or h.condition or h.branches or h.skill_ref != ticks[0].skill_ref
                                or h.mult != ticks[0].mult or h.poise_mult != ticks[0].poise_mult
                                or h.track != ticks[0].track for h in ticks):
                raise ValueError("共享异常的投影段须为同倍率、同削韧且无独立事件的脱手跳伤")
            if abs(min(self.periodic_damage.applications) + 1 - min(h.t for h in ticks)) > 1e-6:
                raise ValueError("异常首跳与施加时点不一致")
        return self


class TransitionOverride(Model):
    prev: ActionName | None = Field(default=None, exclude_if=lambda value: value is None)
    next: ActionName
    override_action: ActionName | None = None
    prev_duration_override: Nonnegative | None = None
    next_duration_override: Nonnegative | None = None
    require_state: str | None = None
    check_after: Nonnegative = Field(default=0, exclude_if=lambda value: not value)
    hero_grade_min: HeroGrade | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_state_check(self):
        if self.check_after and not self.require_state:
            raise ValueError("延后检查须指定状态")
        return self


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


class KiboCastVariant(Model):
    every: int | None = Field(default=None, ge=2, exclude_if=lambda value: value is None)
    buff_stacks: dict[str, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda value: not value,
    )
    state_values: dict[str, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda value: not value,
    )
    additive: bool = Field(default=False, exclude_if=lambda value: not value)
    action: ActionBlueprint

    @model_validator(mode="after")
    def validate_trigger(self):
        if sum((self.every is not None, bool(self.buff_stacks), bool(self.state_values))) != 1:
            raise ValueError("奇波派生动作须指定一个触发条件")
        return self


class KiboHitFollowup(Model):
    hit_index: int = Field(ge=0)
    action: ActionBlueprint


class KiboActionBranches(Model):
    variants: list[KiboCastVariant] = Field(default_factory=list, exclude_if=lambda value: not value)
    on_hit: KiboHitFollowup | None = Field(default=None, exclude_if=lambda value: value is None)
    variant_cooldown_sec: Positive | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_variant_cooldown(self):
        if self.variant_cooldown_sec is not None and (
            not self.variants or any(variant.additive for variant in self.variants)
        ):
            raise ValueError("派生冷却须用于替换施放分支")
        return self


class KiboActions(Model):
    q: ActionBlueprint
    small_skills: list[ActionBlueprint] = Field(min_length=1, max_length=2)
    break_skill: ActionBlueprint
    branches: dict[int, KiboActionBranches] = Field(default_factory=dict, exclude_if=lambda value: not value)

class KiboFallbackActions(Model):
    q: ActionBlueprint | None
    small_skills: list[ActionBlueprint]
    break_skill: ActionBlueprint | None
