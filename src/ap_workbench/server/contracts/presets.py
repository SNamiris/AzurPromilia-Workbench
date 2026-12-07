"""Wire models shared by the preset collections."""

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BeforeValidator, Field, SkipValidation

from ap_workbench.domain.combat import CritMode, EnemyPoiseProfile
from ap_workbench.domain.common import Model
from ap_workbench.domain.rotation import KiboAutoSkillMode, RotationConfig, SlotCount, TimingMode
from ap_workbench.domain.team import GlobalBonusConfig, HeroPresetConfig, IconographyMode, KiboBuildConfig, TeamBuildConfig

from .common import CrownAptitude

PresetKind = Literal["teams", "heroes", "kibos", "globals", "rotations"]
PresetSource = Literal["builtin", "user"]
PresetConfig = TeamBuildConfig | HeroPresetConfig | KiboBuildConfig | GlobalBonusConfig | RotationConfig
Config = TypeVar("Config", bound=Model)


class ConfigPresetInput(Model):
    # Validate with the model selected by the path's kind, so wrong fields produce that model's errors.
    config: SkipValidation[PresetConfig]
    yaml_text: None = None


class YamlPresetInput(Model):
    config: None = None
    yaml_text: str = Field(max_length=100_000)


def _require_exactly_one(value):
    if isinstance(value, dict) and (value.get("config") is None) == (value.get("yaml_text") is None):
        raise ValueError("请提供配置或 YAML 文本，两者只填一项")
    return value


PresetInput = Annotated[ConfigPresetInput | YamlPresetInput, BeforeValidator(_require_exactly_one)]


class PresetDocument(Model, Generic[Config]):
    name: str
    config: Config
    yaml_text: str


class TeamPresetDocument(PresetDocument[TeamBuildConfig]):
    pass


class HeroPresetDocument(PresetDocument[HeroPresetConfig]):
    pass


class KiboPresetDocument(PresetDocument[KiboBuildConfig]):
    pass


class GlobalPresetDocument(PresetDocument[GlobalBonusConfig]):
    pass


class PresetSummary(Model):
    name: str
    updated_at: datetime
    source: PresetSource
    protected: bool
    conflict: bool


class PresetErrorSummary(PresetSummary):
    error: str


class TeamPresetSummary(PresetSummary):
    heroes: list[str]


class HeroPresetSummary(PresetSummary):
    hero_id: int
    hero_name: str
    level: int
    grade: int
    soulessence_name: str | None
    equip_count: int


class KiboPresetSummary(PresetSummary):
    pet_id: int
    pet_name: str
    level: int
    starsoul_stage: int
    favorability: int
    factor_count: int
    crown_aptitude: CrownAptitude


class IconographySummary(Model):
    mode: IconographyMode
    default_level: int
    element_count: int
    element_total_count: int
    pet_override_count: int


class GlobalPresetSummary(PresetSummary):
    enabled: bool
    totem_count: int
    iconography_summary: IconographySummary
    abyss_count: int
    custom_count: int


class RotationPresetSummary(PresetSummary):
    slot_count: SlotCount
    initial_slot: int
    step_count: int
    combo_count: int
    has_combo: bool
    enemy_id: int | None
    enemy_name: str
    enemy_type: Literal[1, 2, 3]
    enemy_level: int
    enemy_poise_profile: EnemyPoiseProfile
    timing_mode: TimingMode
    crit_mode: CritMode
    kibo_auto_skill_mode: KiboAutoSkillMode
    include_kibo_damage: bool
    script_preview: str


class RotationPresetDocument(PresetDocument[RotationConfig]):
    summary: RotationPresetSummary


PresetResponse = TeamPresetDocument | HeroPresetDocument | KiboPresetDocument | GlobalPresetDocument | RotationPresetDocument
PresetSummaryResponse = (
    TeamPresetSummary | HeroPresetSummary | KiboPresetSummary | GlobalPresetSummary | RotationPresetSummary | PresetErrorSummary
)
