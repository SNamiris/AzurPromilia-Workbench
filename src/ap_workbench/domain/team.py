"""Build configuration, party snapshots, and factor comparison."""

from typing import Annotated, Literal

from pydantic import Field, JsonValue, model_validator
from typing_extensions import NotRequired, TypedDict

from .common import CustomTarget, Element, EquipSlot, Float32, IdOrName, Model, Profession
from .effects import ConversionSpec, TriggerSpec
from .stats import BASE_ATTRS, CUSTOM_STAT_IDS, PERCENT_FIELDS, PanelStats, Stage1Bucket, Stage2Modifiers, Stage2Panel

TOTEM_IDS = frozenset(range(140001, 140011))
ABYSS_BUFF_IDS = frozenset((
    *range(1010001, 1010008), *range(1020001, 1020008), 1030001, 1101001, 1101101,
    *range(2030001, 2030004), *range(2101001, 2101004), *range(2101101, 2101104),
))

Level = Annotated[int, Field(ge=1, le=100)]
Rank = Annotated[int, Field(ge=1, le=12)]
RankStarGiftPos = Annotated[int, Field(ge=1, le=5)]
Potential = Literal["F", "E", "D", "C", "B", "A", "S", "SS", "SSS"] | Annotated[int, Field(ge=1, le=9)]
FactorSlot = Annotated[int, Field(ge=1, le=8)]


class HeroBuildConfig(Model):
    hero_id: IdOrName
    level: Level = 100
    rank: Rank = 12
    rank_star_gifts: list[RankStarGiftPos] = Field(default_factory=lambda: [1, 2, 3, 4, 5])
    grade: int = Field(default=0, ge=0, le=6)
    favorability: int = Field(default=0, ge=0, le=10)
    skill_levels: dict[int, Rank] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_slots(self):
        if len(set(self.rank_star_gifts)) != len(self.rank_star_gifts):
            raise ValueError("星赐槽重复")
        self.rank_star_gifts.sort()
        return self


class EquipPieceConfig(Model):
    equip_id: IdOrName
    slot: EquipSlot | None = None
    quality: int = Field(default=5, ge=1, le=5)
    level: int = Field(default=0, ge=0, le=15)
    star: int = Field(default=0, ge=0, le=6)
    skill_entries: dict[int, Annotated[int, Field(ge=1)]] | None = None


class EquipLoadoutConfig(Model):
    pieces: list[EquipPieceConfig] = Field(default_factory=list, max_length=5)


class SoulessenceBuildConfig(Model):
    soulessence_id: IdOrName
    level: Level = 100
    grade: int = Field(default=1, ge=1, le=5)


class KiboBuildConfig(Model):
    pet_id: IdOrName
    level: Level = 100
    potentials: dict[int | str, Potential] = Field(default_factory=dict)
    starsoul_stage: int = Field(default=0, ge=0, le=6)
    favorability: int = Field(default=10, ge=1, le=10)
    factors: dict[FactorSlot, IdOrName] = Field(default_factory=dict)
    enable_factors: bool = True
    in_party: bool = True
    link_decay_ratio: float = Field(default=0, ge=0, le=1)


IconographyLevel = Annotated[int, Field(ge=0, le=10)]
IconographyMode = Literal["by_species", "direct_totals"]
TotemLevel = Annotated[int, Field(ge=0, le=15)]
CustomStage = Literal["stage1_white", "stage2_pct", "stage2_flat", "stage3_pct", "stage3_flat"]


class IconographyElementTotals(Model):
    atk: Annotated[int, Field(ge=0)] = 0
    def_: Annotated[int, Field(ge=0)] = 0
    max_hp: Annotated[int, Field(ge=0)] = 0

    def to_table_attrs(self) -> dict[int, int]:
        out = {}
        if self.atk:
            out[2001] = self.atk
        if self.def_:
            out[2003] = self.def_
        if self.max_hp:
            out[2005] = self.max_hp
        return out


class KiboIconographyConfig(Model):
    mode: IconographyMode = "by_species"
    default_level: IconographyLevel = 0
    element_levels: dict[Element, IconographyLevel] = Field(default_factory=dict)
    element_totals: dict[Element, IconographyElementTotals] = Field(default_factory=dict)
    pet_overrides: dict[int, IconographyLevel] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_elements(self):
        if Element.NONE in self.element_levels or Element.NONE in self.element_totals:
            raise ValueError("图鉴分项仅支持九种元素")
        return self

    def level_for(self, pet_id: int, element: Element) -> int:
        if self.mode == "direct_totals":
            return self.pet_overrides.get(pet_id, self.default_level)
        return self.pet_overrides.get(pet_id, self.element_levels.get(element, self.default_level))


class CustomModifier(Model):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(default="", max_length=64)
    enabled: bool = True
    target_scope: CustomTarget = "team_heroes"
    slot_index: int | None = Field(default=None, ge=1, le=3)
    stage: CustomStage = "stage2_flat"
    stat: str
    value: Annotated[Float32, Field(allow_inf_nan=False)]
    notes: str = ""

    @model_validator(mode="after")
    def validate_scope_and_stat(self):
        if self.target_scope.startswith("slot_") != (self.slot_index is not None):
            raise ValueError("仅指定槽位的作用范围需要槽位号")
        attr = CUSTOM_STAT_IDS.get(self.stat)
        if attr is None:
            raise ValueError(f"未知自定义属性 {self.stat}")
        if self.stage == "stage1_white" and attr not in BASE_ATTRS:
            raise ValueError("一阶底值仅支持基础五维")
        if self.stage in ("stage2_pct", "stage3_pct") and attr not in PERCENT_FIELDS:
            raise ValueError("百分比乘区仅支持攻击、防御、生命与超限强度")
        return self


class GlobalBonusConfig(Model):
    enabled: bool = True
    totems: dict[int, TotemLevel] = Field(default_factory=dict)
    kibo_iconography: KiboIconographyConfig = Field(default_factory=KiboIconographyConfig)
    abyss_buff_ids: list[int] = Field(default_factory=list)
    custom_modifiers: list[CustomModifier] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_ids(self):
        if invalid := self.totems.keys() - TOTEM_IDS:
            raise ValueError(f"未知图腾 ID：{sorted(invalid)}")
        if invalid := set(self.abyss_buff_ids) - ABYSS_BUFF_IDS:
            raise ValueError(f"未知深渊词条 ID：{sorted(invalid)}")
        if len(set(self.abyss_buff_ids)) != len(self.abyss_buff_ids):
            raise ValueError("深渊词条 ID 重复")
        if len({item.id for item in self.custom_modifiers}) != len(self.custom_modifiers):
            raise ValueError("自定义增益 ID 重复")
        return self


class HeroPresetConfig(Model):
    hero: HeroBuildConfig
    equips: EquipLoadoutConfig = Field(default_factory=EquipLoadoutConfig)
    soulessence: SoulessenceBuildConfig | None = None


class PartySlotConfig(HeroPresetConfig):
    kibo: KiboBuildConfig | None = None


class TeamBuildConfig(Model):
    slots: list[PartySlotConfig] = Field(min_length=1, max_length=3)
    enable_factors: bool | None = None
    global_bonuses: GlobalBonusConfig = Field(default_factory=GlobalBonusConfig)


class StaticResult(Model):
    out_modifiers: Stage2Modifiers = Field(default_factory=Stage2Modifiers)
    triggers: list[TriggerSpec] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CompiledStaticTerm(TypedDict):
    attr_id: int
    tags: list[str]
    value: int | float


class CompiledRuleResult(TypedDict):
    kind: Literal["static", "trigger", "hybrid", "noncombat"]
    static: list[CompiledStaticTerm]
    triggers: list[dict[str, JsonValue]]


class HeroGradeResult(TypedDict):
    grade: int
    active: bool
    mainAttr: dict[str, int]
    mainSkill: int
    title: str
    text: str
    picText1: str
    picText2: str
    picText3: str
    picText4: str
    rule: NotRequired[CompiledRuleResult]


class HeroStaticResult(StaticResult):
    hero_id: int
    name: str
    profession_id: Profession
    elements: list[Element]
    stage1: Stage1Bucket
    skill_bonuses: dict[int, int]
    skill_levels: dict[int, int]
    grades: list[HeroGradeResult]


class EquipPieceResult(TypedDict):
    equip_id: int
    name: str
    slot: Literal[1, 2, 3, 4, 5]
    level: int
    star: int
    quality: int
    main_attrs: dict[int, int]
    skill_entries: dict[int, int]
    set_id: int


class EquipEntryResult(TypedDict):
    name: str
    level: int
    requested_level: int
    description: str
    attributes: dict[str, int]


class EquipSetResult(TypedDict):
    name: str
    count: int
    two_piece: bool
    four_piece: bool


class EquipStaticResult(StaticResult):
    pieces: list[EquipPieceResult]
    entries: dict[int, EquipEntryResult]
    sets: dict[int, EquipSetResult]


class SkillParameter(TypedDict):
    id: int
    element_id: int
    values: dict[str, int | float]
    override_duration: int | float


class SoulessencePassiveResult(TypedDict):
    skill_id: int
    skill_level: int
    sub_skill_id: int
    name: str
    description: str
    detail: str
    display_multipliers: list[str]
    display_names: list[str]
    parameters: list[SkillParameter]
    skillDesc: str
    skillParam: str


class SoulessenceStaticResult(StaticResult):
    soulessence_id: int
    name: str
    stage1: Stage1Bucket
    passive_active: bool
    passive_parameters: SoulessencePassiveResult


class KiboFactorResult(TypedDict):
    dna_id: int
    name: str
    family_root_id: int
    classification: Literal["static", "trigger", "hybrid", "descriptive"]
    description: str


class KiboStaticResult(StaticResult):
    pet_id: int
    name: str
    stage1: Stage1Bucket
    in_party: bool
    favorability: int
    active_skill_bonus: int
    factors: dict[int, KiboFactorResult]
    inheritance_ratio: Float32
    hero_bonus: dict[int, int]


class UnitBuildSnapshot(Model):
    hero: HeroStaticResult
    stage1: Stage1Bucket
    hero_modifiers: Stage2Modifiers
    hero_pre_kibo: Stage2Panel
    hero_panel: Stage2Panel
    equips: EquipStaticResult
    soulessence: SoulessenceStaticResult | None = None
    kibo: KiboStaticResult | None = None
    kibo_panel: Stage2Panel | None = None
    inherited_live: dict[str, Float32] = Field(default_factory=dict)
    inherited_ui: dict[str, int] = Field(default_factory=dict)


class TotemBonus(Model):
    build_id: int
    name: str
    level: int
    attr_id: int
    value: int


class KiboIconographyBonus(Model):
    pet_id: int
    first_element: Element
    level: IconographyLevel
    single: dict[int, int] = Field(default_factory=dict)
    element: dict[int, int] = Field(default_factory=dict)
    total: dict[int, int] = Field(default_factory=dict)
    effective_total: dict[int, Float32] = Field(default_factory=dict)


class GlobalBonusSummary(Model):
    enabled: bool
    totems: list[TotemBonus] = Field(default_factory=list)
    iconography_elements: dict[Element, dict[int, int]] = Field(default_factory=dict)
    kibo_iconography: dict[int, KiboIconographyBonus] = Field(default_factory=dict)
    abyss_buff_ids: list[int] = Field(default_factory=list)
    custom_count: int = 0


class TeamStaticSnapshot(Model):
    slots: list[UnitBuildSnapshot]
    triggers: list[TriggerSpec]
    conversions: list[ConversionSpec]
    team_unique_conflicts: dict[str, list[int]]
    warnings: list[str]
    global_summary: GlobalBonusSummary


class PanelDifference(TypedDict):
    hero: PanelStats
    kibo: NotRequired[PanelStats]


class FactorComparisonReport(Model):
    enabled: TeamStaticSnapshot
    disabled: TeamStaticSnapshot
    panel_differences: list[PanelDifference]
    added_triggers: list[TriggerSpec]
    removed_triggers: list[TriggerSpec]
