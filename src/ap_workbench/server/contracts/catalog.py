"""Typed projections of registry data returned to the workbench UI."""

from typing import Literal

from ap_workbench.domain.common import Element, Model, Profession
from ap_workbench.domain.team import CustomStage, SkillParameter

Values = dict[str, int]


class NamedRecord(Model):
    id: int
    name: str


class AttributeValue(Model):
    attr_id: int
    value: int


class ElementRecord(NamedRecord):
    abbrName: str
    color: str
    restraint: Values
    kiboRestraint: Values


class ProfessionRecord(NamedRecord):
    desc: str


class AttributeRecord(Model):
    name: str
    attrID: str
    isRatio: bool
    attrGroup: list[int]


class HeroSkill(NamedRecord):
    element_code: int | None
    levels: dict[str, str]


class SkillText(Model):
    description: str
    display_names: list[str]
    display_multipliers: list[str]


class SkillResponse(SkillText):
    skill_id: int
    sub_skill_id: int
    name: str
    level: int
    element: Element
    damage_elements: list[Element]
    element_code: int | None
    detail: str
    parameters: list[SkillParameter]


class HeroGrade(Model):
    title: str
    text: str
    mainAttr: Values


class StarGift(Model):
    rank: int
    rune_id: int
    attrs: Values
    skills: Values


class HeroRecord(Model):
    hero_id: int
    name: str
    rarity: Literal[4, 5]
    profession_id: Profession
    elements: list[Element]
    break_base: Literal[375, 560, 770]
    parry_ratio: float
    star_gift_template: Literal["A1", "A2", "A3", "A4", "B1", "B2", "B3"]
    has_favorability: bool
    skills: list[HeroSkill]
    star_gifts: list[StarGift]
    grades: dict[str, HeroGrade]


class EquipRecord(NamedRecord):
    rarity: int
    type: int
    setId: int
    mainAttr: int
    elementAttr: int
    subAttr: int
    max_level: int
    max_star: int
    main_preview: AttributeValue | None
    element_preview: AttributeValue | None


class QualityRecord(Model):
    name: str
    value: int
    multiplier: float


class EntryLevel(Model):
    attrs: Values
    description: str


class EntryRecord(NamedRecord):
    max_level: int
    kind: Literal["static", "trigger", "hybrid", "noncombat"]
    qualitative_level: int | None
    levels: dict[str, EntryLevel]


class SetRecord(NamedRecord):
    static: Values
    descriptions: dict[str, str]


class SoulRecord(NamedRecord):
    rarity: int
    validProfession: int
    attribute: int
    level100: Values
    passives: dict[int, SkillText]


class KiboRecord(NamedRecord):
    elements: list[Element]
    petStage: int
    petrare: int
    isBattle: bool
    attrRecommend: list[int]
    starsoulId: int
    playable: bool
    has_species_template: bool
    starsoul_max_stage: int
    starsoul_node_count: int
    starsoul_style: Literal["", "超限特化", "暴击破韧"]


class FactorRecord(NamedRecord):
    talentDnaType: Literal[1, 2]
    family_root_id: int
    rarity: int
    type: int
    gradeScore: int
    classification: Literal["static", "trigger", "hybrid", "descriptive"]
    description: str
    type_name: str


class PotentialRecord(Model):
    InterA: int
    InterB: int
    kiboDuelInterA: int
    kiboDuelInterB: int
    nextExpVal: int
    nextAttrVal: int


class BondLevel(Model):
    rate: int
    hero_attrs: Values
    desc: str


class EnemyRecord(NamedRecord):
    enemy_type: Literal[1, 2, 3]
    elements: list[Element]
    has_poise: bool
    stage1_combo_point_bp: int | None
    critical_break_point_bp: int
    diminishing_returns: bool
    break_duration_sec: float
    def_ratio: float
    poise_ratio: float


class TotemRecord(Model):
    build_id: int
    name: str
    element_id: Element
    color: str
    desc: str
    max_level: int
    levels: dict[str, AttributeValue]


class IconographyElement(Model):
    element_id: Element
    pet_ids: list[int]
    pet_count: int
    max_element_attrs: Values


class IconographySpecies(Model):
    pet_id: int
    name: str
    first_element: Element
    max_level: int
    single_by_level: dict[str, Values]
    element_by_level: dict[str, Values]


class IconographyCatalog(Model):
    level_labels: list[str]
    elements: dict[str, IconographyElement]
    species: list[IconographySpecies]


class AbyssBuffRecord(NamedRecord):
    description: str
    buff_id: int
    monster_buff_id: int
    group: Literal["map", "optional"]
    kind: Literal["permanent", "triggered", "enemy"]


class CustomStatRecord(Model):
    stat: str
    attr_id: int
    name: str
    is_ratio: bool
    stages: list[CustomStage]


class GlobalCatalog(Model):
    totems: list[TotemRecord]
    iconography: IconographyCatalog
    abyss_buffs: list[AbyssBuffRecord]
    custom_stats: list[CustomStatRecord]


class CatalogResponse(Model):
    elements: dict[str, ElementRecord]
    professions: dict[str, ProfessionRecord]
    battle_info: dict[str, AttributeRecord]
    heroes: list[HeroRecord]
    star_gift_templates: dict[str, tuple[int, int, int, int]]
    equips: list[EquipRecord]
    quality: dict[str, QualityRecord]
    skillentry: dict[str, dict[str, Values]]
    entries: list[EntryRecord]
    sets: list[SetRecord]
    soulessence: list[SoulRecord]
    kibos: list[KiboRecord]
    enemies: list[EnemyRecord]
    factors: list[FactorRecord]
    factor_types: dict[str, str]
    potentials: dict[str, dict[str, PotentialRecord]]
    bond_levels: dict[str, BondLevel]
    globals: GlobalCatalog
