"""Panel attributes, contribution records, and combat channels."""

from typing import Literal

from pydantic import Field

from ..precision import bp_to_f32, f32, f32_add
from .common import Element, Float32, Model

BASE_ATTRS = {1: "atk", 3: "def_", 5: "max_hp", 229: "mastery", 230: "break_value"}
CD_SKILL = 115
RATIO_ATTRS = {7: "cri", 8: "cri_dmg", 21: "dmg_up", 22: "dmg_down",
               23: "heal_up", 29: "def_pen_pct", 105: "sp_get_up", 118: "skill_cd_down",
               222: "break_eff", 231: "mastery_cr"}
PERCENT_FIELDS = {1: "per_atk", 3: "per_def", 5: "per_max_hp", 229: "per_mastery"}
EXTRA_FIELDS = {1: "extra_atk", 3: "extra_def", 5: "extra_max_hp", 229: "extra_mastery"}
STAT_ATTRS = BASE_ATTRS | RATIO_ATTRS
CUSTOM_STAT_IDS = {name: attr for attr, name in STAT_ATTRS.items()} | {
    f"{channel}:{element}": start + element
    for channel, start in (("elem_dmg_up", 51), ("elem_dmg_down", 61))
    for element in range(1, 10)
}

ELEM_TAG_MAP = {element.name.lower(): element for element in Element}
STAGE3_ATTRS = STAT_ATTRS | {
    24: "suffer_heal_up", 31: "lifesteal", 32: "reflect", 101: "cri_dmg_down",
    102: "cri_def", 107: "def_pen_flat", 124: "shield_strength", 202: "poise_taken_mult",
    221: "break_dmg_up", 232: "restraint_bonus", 233: "be_restraint_bonus", 234: "break_direct_dmg_up",
}
ELEM_CHANNELS = {"elem_dmg_up": 51, "elem_dmg_down": 61, "elem_poise_taken_mult": 205}
STAGE2_TAG_GROUPS = {"a": "a/z", "z": "a/z", "e": "e/r", "r": "e/r"}

class DirectStats(Model):
    break_value: Float32 = 0
    cri: Float32 = 0
    cri_dmg: Float32 = 0
    mastery_cr: Float32 = 0
    sp_get_up: Float32 = 0
    break_eff: Float32 = 0
    dmg_up: Float32 = 0
    dmg_down: Float32 = 0
    heal_up: Float32 = 0
    def_pen_pct: Float32 = 0
    skill_cd_down: Float32 = 0
    elem_dmg_up: dict[Element, Float32] = Field(default_factory=dict)
    elem_dmg_down: dict[Element, Float32] = Field(default_factory=dict)
    other: dict[int, Float32] = Field(default_factory=dict)

    def add_direct(self, attr_id: int, value: Float32) -> None:
        if attr_id in (RATIO_ATTRS | {230: "break_value"}):
            field = STAT_ATTRS[attr_id]
            setattr(self, field, f32_add(getattr(self, field), value))
        elif 51 <= attr_id <= 70:
            element = Element((attr_id - 51) % 10)
            bucket = self.elem_dmg_up if attr_id <= 60 else self.elem_dmg_down
            bucket[element] = f32_add(bucket.get(element, 0), value)
        else:
            self.other[attr_id] = f32_add(self.other.get(attr_id, 0), value)


class PanelStats(DirectStats):
    atk: Float32 = 0
    def_: Float32 = 0
    max_hp: Float32 = 0
    mastery: Float32 = 0

    def add_attr(self, attr_id: int, value: Float32) -> None:
        if attr_id in BASE_ATTRS:
            field = BASE_ATTRS[attr_id]
            setattr(self, field, f32_add(getattr(self, field), value))
        else:
            self.add_direct(attr_id, value)


class Stage1Bucket(PanelStats):
    display_green_flat: dict[str, Float32] = Field(default_factory=dict)
    display_green_contributions: list["ContributionItem"] = Field(default_factory=list)

    def record_display_green(self, attr_id: int, value: Float32, source: str) -> None:
        stat = BASE_ATTRS[attr_id]
        self.display_green_flat[stat] = f32_add(self.display_green_flat.get(stat, 0), value)
        self.display_green_contributions.append(ContributionItem(
            source=source, attr_id=attr_id, value=value, bucket="stage1_green",
        ))

    def add_display_green(self, attr_id: int, value: Float32, source: str) -> None:
        self.add_attr(attr_id, value)
        self.record_display_green(attr_id, value, source)


class OutPercent(Model):
    per_atk: Float32 = 0
    per_def: Float32 = 0
    per_max_hp: Float32 = 0
    per_mastery: Float32 = 0
    other: dict[int, Float32] = Field(default_factory=dict)


class OutFlat(DirectStats):
    extra_atk: Float32 = 0
    extra_def: Float32 = 0
    extra_max_hp: Float32 = 0
    extra_mastery: Float32 = 0


class ContributionItem(Model):
    source: str
    attr_id: int
    value: Float32
    bucket: Literal["stage1_green", "out_pct", "out_flat", "tagged"]
    tags: tuple[str, ...] = ()


class Stage2Modifiers(Model):
    out_pct: OutPercent = Field(default_factory=OutPercent)
    out_flat: OutFlat = Field(default_factory=OutFlat)
    tagged_modifiers: dict[str, dict[int, Float32]] = Field(default_factory=dict)
    contributions: list[ContributionItem] = Field(default_factory=list)

    def add(self, attr_id: int, value: Float32, source: str, attr_group=(), tags=()) -> None:
        if tags:
            bucket = "tagged"
            for tag in tags:
                values = self.tagged_modifiers.setdefault(tag, {})
                values[attr_id] = f32_add(values.get(attr_id, 0), value)
        elif len(attr_group) == 2 and attr_group[1] == 2:
            bucket = "out_pct"
            base = attr_group[0]
            if base in PERCENT_FIELDS:
                field = PERCENT_FIELDS[base]
                setattr(self.out_pct, field, f32_add(getattr(self.out_pct, field), value))
            else:
                self.out_pct.other[base] = f32_add(self.out_pct.other.get(base, 0), value)
        else:
            bucket = "out_flat"
            base = attr_group[0] if attr_group else attr_id
            if base in EXTRA_FIELDS:
                field = EXTRA_FIELDS[base]
                setattr(self.out_flat, field, f32_add(getattr(self.out_flat, field), value))
            else:
                self.out_flat.add_direct(base, value)
        self.contributions.append(ContributionItem(
            source=source, attr_id=attr_id, value=value, bucket=bucket, tags=tags,
        ))

    def extend(self, other: "Stage2Modifiers", attributes: dict) -> None:
        for item in other.contributions:
            self.add(item.attr_id, item.value, item.source,
                     attributes[str(item.attr_id)]["attrGroup"], item.tags)


def add_table_attrs(modifiers: Stage2Modifiers, values: dict, source: str, attributes: dict) -> None:
    for raw_id, raw_value in values.items():
        row = attributes[str(raw_id)]
        value = bp_to_f32(raw_value) if row["isRatio"] else f32(raw_value)
        modifiers.add(int(raw_id), value, source, row["attrGroup"])


class PanelDisplay(Model):
    """Integer UI values. Ratio fields use basis points."""

    atk: int = 0
    def_: int = 0
    max_hp: int = 0
    mastery: int = 0
    break_value: int = 0
    cri: int = 0
    cri_dmg: int = 0
    mastery_cr: int = 0
    sp_get_up: int = 0
    break_eff: int = 0
    dmg_up: int = 0
    dmg_down: int = 0
    heal_up: int = 0
    def_pen_pct: int = 0
    skill_cd_down: int = 0
    elem_dmg_up: dict[Element, int] = Field(default_factory=dict)
    elem_dmg_down: dict[Element, int] = Field(default_factory=dict)
    other: dict[int, int] = Field(default_factory=dict)


class Stage2Panel(Model):
    live: PanelStats
    ui_total: PanelDisplay
    ui_white: PanelDisplay
    ui_green: PanelDisplay

class Stage3Stats(PanelStats):
    def_pen_flat: Float32 = 0
    cri_def: Float32 = 0
    cri_dmg_down: Float32 = 0
    suffer_heal_up: Float32 = 0
    restraint_bonus: Float32 = 0
    be_restraint_bonus: Float32 = 0
    break_dmg_up: Float32 = 0
    break_direct_dmg_up: Float32 = 0
    poise_taken_mult: Float32 = 1
    elem_poise_taken_mult: dict[Element, Float32] = Field(default_factory=dict)
    shield_strength: Float32 = 0
    lifesteal: Float32 = 0
    reflect: Float32 = 0
