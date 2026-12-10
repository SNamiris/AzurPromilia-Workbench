"""Rotation configuration, tokens, previews, and results."""

import re
from typing import Literal

from pydantic import Field, model_validator

from .combat import CritMode, DamageBreakdown, EnemyBuildConfig, EnemyPoiseProfile, PoiseStatus
from .common import BattleStage, Float32, Model
from .stats import PanelStats, Stage1Bucket, Stage3Stats

TimingMode = Literal["timed", "step"]
KiboAutoSkillMode = Literal["AUTO_CD", "OFF"]
SlotCount = Literal[1, 2, 3]
TokenKind = Literal["swap", "attack", "heavy", "kibo", "skill", "combo", "wait", "unknown"]
ComboKind = Literal["STAGE1_70PCT", "CRITICAL_EXECUTE"]
TimeRange = tuple[float, float]
LEADING_TRIVIA = re.compile(r"(?:\s|#[^\n]*(?=\n|\Z))*")
INITIAL_SLOT_PREFIX = re.compile(r"@([1-3])(?=[\s#@\[\]]|\Z)")


class RotationConfig(Model):
    script: str = Field(max_length=16_000)
    initial_slot: int = Field(default=1, ge=1, le=3)
    slot_count: SlotCount | None = None
    enemy: EnemyBuildConfig = Field(default_factory=EnemyBuildConfig)
    timing_mode: TimingMode = "timed"
    kibo_auto_skill_mode: KiboAutoSkillMode = "AUTO_CD"
    ai_gap_sec: Float32 = 0.50
    include_kibo_damage: bool = True
    crit_mode: CritMode = "expected"
    combo_insertions: list[int] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def sync_initial_slot(cls, values):
        if isinstance(values, dict) and isinstance(script := values.get("script"), str):
            prefix = INITIAL_SLOT_PREFIX.match(script, LEADING_TRIVIA.match(script).end())
            if prefix:
                return {**values, "initial_slot": int(prefix[1])}
        return values

    @model_validator(mode="after")
    def validate_rotation_settings(self):
        if not 0 <= self.ai_gap_sec < float("inf"):
            raise ValueError("奇波行动间隔须为有限非负数")
        if any(step < 1 for step in self.combo_insertions) or len(set(self.combo_insertions)) != len(self.combo_insertions):
            raise ValueError("合击插入步位须为不重复的正整数")
        return self


class RotationToken(Model):
    step: int
    line: int
    column: int
    start: int
    end: int
    text: str
    kind: TokenKind
    active_slot: int
    target_slot: int | None = None
    cancel_intro: bool = False
    seconds: float | None = None
    valid: bool = True


class ActiveBuffView(Model):
    id: str
    name: str
    source: str
    stat_channel: str
    stage: BattleStage
    value: Float32
    stacks: int
    remaining_sec: float | None
    op: Literal["CARRIED", "APPLY", "REFRESH", "STACK", "CONSUME", "EXPIRE"]


class ParallelEventRecord(Model):
    t: float | None
    source: str
    type: str
    slot: int
    action: str
    dmg: int = 0


class PoiseView(Model):
    current: Float32
    max: Float32
    pct: float
    status: PoiseStatus
    break_count: int
    break_rem_sec: float | None


class AnnotatedStep(Model):
    step: int
    original_step: int
    time_range: TimeRange | None
    actor: str
    action: str
    duration_reason: str
    carried_buffs: list[ActiveBuffView]
    triggered_buffs: list[ActiveBuffView]
    enemy_poise_after: PoiseView
    team_marks_after: dict[str, int]
    parallel_events_settled: list[ParallelEventRecord]
    events_log: list[str]


class ComboInsertPreview(Model):
    after_step: int
    triggers_break: bool
    break_window: TimeRange | None
    broken_buffs_warning: list[str]


class ComboWindow(Model):
    window_id: int
    kind: ComboKind
    valid_insert_after_steps: list[int]
    combo_duration_sec: float
    insert_previews: list[ComboInsertPreview]


class RotationLoop(Model):
    start_step: int
    end_step: int


class LegalityWarning(Model):
    code: str
    original_step: int
    round: int | None = None
    action: str
    actor: str
    message: str
    remaining_cd_sec: float | None = None
    energy: float | None = None
    energy_cost: float | None = None


class LoopLegality(Model):
    status: Literal["closed", "failed", "undetermined"]
    rounds_checked: int
    period_start_round: int | None = None
    period_rounds: int | None = None


class RotationLegality(Model):
    warnings: list[LegalityWarning] = Field(default_factory=list)
    loop: LoopLegality | None = None


class PreprocessReport(Model):
    expanded_script: str
    annotated_steps: list[AnnotatedStep]
    combo_windows: list[ComboWindow]
    warnings: list[str]
    legality: RotationLegality | None = None


class HeroStepView(Model):
    name: str
    stage1_base: Stage1Bucket
    stage2_panel: PanelStats
    stage3_live: Stage3Stats
    carried_buffs: list[ActiveBuffView]
    triggered_buffs: list[ActiveBuffView]
    states: dict[str, float]


class KiboStepView(Model):
    active_kibo: str
    stage3_live: Stage3Stats
    active_factors_and_skills: list[str]
    auto_skill_mode: KiboAutoSkillMode
    auto_skill_cds: dict[str, float]
    pending_parallel_hits: int
    passive_stacks: dict[str, int]


class EnemyStepView(Model):
    name: str
    hp_damage_taken_total: int
    poise: PoiseView
    effective_def: Float32
    active_debuffs: list[ActiveBuffView]
    pursuit_stacks: int
    freeze_remaining_sec: float | None
    pending_burn_ticks: int


class StepSettlement(Model):
    normal_dmg: int = 0
    overlimit_dmg: int = 0
    true_dmg: int = 0
    kibo_dmg: int = 0
    step_total_dmg: int = 0
    poise_damage: int = 0
    breakdown: list[DamageBreakdown] = Field(default_factory=list)


class StepSnapshot(Model):
    step_index: int
    original_step: int
    time_range: TimeRange | None
    duration_reason: str
    active_slot: int
    action: str
    combo_step_after: int
    parallel_events_settled: list[ParallelEventRecord]
    events_log: list[str]
    active_hero_state: HeroStepView
    kibo_state: KiboStepView | None
    enemy_state: EnemyStepView
    team_marks_after: dict[str, int]
    step_settlement: StepSettlement


class SkippedCombo(Model):
    step_index: int
    original_step: int
    reason: Literal["f.skipped_no_poise", "f.skipped_broken", "f.skipped_normal", "f.skipped_spent"]
    message: str


class BreakSummary(Model):
    first_break_sec: float | None
    break_count: int
    combo_insertions: list[int]
    break_damage: int
    break_damage_ratio: float
    windows: list[TimeRange]
    skipped_combos: list[SkippedCombo] = Field(default_factory=list)


class UnitDamageShare(Model):
    slot: int
    kind: Literal["hero", "kibo"]
    name: str
    damage: int
    ratio: float


class SegmentDps(Model):
    damage: int
    duration_sec: float
    dps: float | None


class RotationSegmentDps(Model):
    opening: SegmentDps | None = None
    loop: SegmentDps | None = None
    single_loop: SegmentDps | None = None


class RotationSummary(Model):
    total_damage: int
    normal_dmg: int
    overlimit_dmg: int
    true_dmg: int
    kibo_dmg: int
    duration_sec: float | None
    dps: float | None
    damage_shares: list[UnitDamageShare]
    break_summary: BreakSummary
    enemy_poise_profile: EnemyPoiseProfile
    segment_dps: RotationSegmentDps | None = None


class RotationResult(Model):
    expanded_script: str
    steps: list[StepSnapshot]
    summary: RotationSummary
    warnings: list[str]
    legality: RotationLegality | None = None


class RotationFactorComparison(Model):
    enabled: RotationResult
    disabled: RotationResult
    total_damage_delta: int
    dps_delta: float | None
