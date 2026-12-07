"""Resolve team-wide selections and apply them at their declared stage."""

from collections import Counter

from ...domain.common import Element
from ...domain.effects import BuffSpec, TriggerSpec
from ...domain.stats import CUSTOM_STAT_IDS, EXTRA_FIELDS, Stage2Modifiers, add_table_attrs
from ...domain.team import GlobalBonusConfig, GlobalBonusSummary, KiboIconographyBonus, TotemBonus
from ...precision import f32_mul
from .compiled_rules import apply_rule


def validate_global_ids(config: GlobalBonusConfig, records: dict) -> None:
    for keys, valid, label in (
        (config.totems, records["totems"], "图腾"),
        (config.kibo_iconography.pet_overrides, records["iconography"]["species"], "图鉴物种"),
        (config.abyss_buff_ids, records["abyss_buffs"], "深渊词条"),
    ):
        if invalid := sorted(key for key in keys if str(key) not in valid):
            raise ValueError(f"未知{label} ID：{invalid}")


def _rewards(by_level, level):
    total = Counter()
    for unlock, attrs in by_level.items():
        if int(unlock) <= level:
            total.update({int(attr): value for attr, value in attrs.items()})
    return total


def _apply_custom(mod, stage1, stage2, attrs):
    source = f"global:custom:{mod.id}:{mod.name}"
    attr = CUSTOM_STAT_IDS[mod.stat]
    if mod.stage == "stage1_white":
        stage1.add_display_green(attr, mod.value, source)
    else:
        if mod.stage == "stage2_pct":
            attr += 1000
        elif attr in EXTRA_FIELDS:
            attr += 2000
        stage2.add(attr, mod.value, source, attrs[str(attr)]["attrGroup"])


class GlobalBonuses:
    def __init__(self, team, registry):
        config = team.global_bonuses
        records = registry["globals"]
        validate_global_ids(config, records)
        self.attrs = registry["core_dict"]["battle_info"]
        self.pets = registry["kibos"]["kibos"]
        self.species = records["iconography"]["species"]
        self.iconography = config.kibo_iconography
        self.summary = GlobalBonusSummary(
            enabled=config.enabled, iconography_elements={Element(i): {} for i in range(1, 10)},
        )
        self.triggers = []
        self.warnings = []
        self.static_custom = []
        if not config.enabled:
            return

        for bid, level in sorted(config.totems.items()):
            if level:
                row = records["totems"][str(bid)]
                self.summary.totems.append(TotemBonus(
                    build_id=bid, name=row["name"], level=level, **row["levels"][str(level)],
                ))
        if self.iconography.mode == "direct_totals":
            for element, totals in self.iconography.element_totals.items():
                attrs = totals.to_table_attrs()
                if attrs:
                    self.summary.iconography_elements[element] = attrs
        else:
            for key, row in self.species.items():
                element = Element(row["first_element"])
                level = self.iconography.level_for(int(key), element)
                for attr, value in _rewards(row["element_by_level"], level).items():
                    total = self.summary.iconography_elements[element]
                    total[attr] = total.get(attr, 0) + value
        for buff_id in config.abyss_buff_ids:
            row = records["abyss_buffs"][str(buff_id)]
            self.triggers.extend(apply_rule(row["rule"], Stage2Modifiers(), self.attrs, f"global:abyss:{buff_id}"))
        self.summary.abyss_buff_ids = list(config.abyss_buff_ids)
        for mod in config.custom_modifiers:
            if not mod.enabled:
                continue
            if mod.slot_index is not None and (
                mod.slot_index > len(team.slots)
                or (mod.target_scope == "slot_kibo" and team.slots[mod.slot_index - 1].kibo is None)
            ):
                self.warnings.append(f"自定义增益 {mod.name or mod.id}：{mod.slot_index} 号位没有对应目标")
                continue
            if mod.target_scope == "team_kibos" and not any(slot.kibo for slot in team.slots):
                continue
            self.summary.custom_count += 1
            if mod.stage.startswith("stage3_"):
                source = f"global:custom:{mod.id}"
                self.triggers.append(TriggerSpec(
                    id=source, source=source, name=mod.name or mod.id, event="always_in_combat", notes=mod.notes,
                    effects=[BuffSpec(
                        id=f"{source}:1", source=source, name=mod.name or mod.id, target_scope=mod.target_scope,
                        slot_index=mod.slot_index, stat_channel=mod.stat, stage=mod.stage, value=mod.value,
                    )],
                ))
            else:
                self.static_custom.append(mod)

    def _apply_matching(self, slot, owner, stage1, stage2):
        team_scope = "team_heroes" if owner == "hero" else "team_kibos"
        for mod in self.static_custom:
            if mod.target_scope in ("all", team_scope) or (
                mod.target_scope == f"slot_{owner}" and mod.slot_index == slot
            ):
                _apply_custom(mod, stage1, stage2, self.attrs)

    def apply_hero(self, slot, stage1, stage2):
        for totem in self.summary.totems:
            source = f"totem:{totem.build_id}:{totem.level}"
            if totem.attr_id == 5:
                stage1.add_display_green(totem.attr_id, totem.value, source)
            else:
                add_table_attrs(stage2, {totem.attr_id: totem.value}, source, self.attrs)
        self._apply_matching(slot, "hero", stage1, stage2)

    def apply_kibo(self, slot, kibo, decay):
        if not self.summary.enabled:
            return
        elements = self.pets[str(kibo.pet_id)]["elements"]
        element = Element(elements[0]) if elements else Element.NONE
        species = self.species.get(str(kibo.pet_id))
        level = self.iconography.level_for(kibo.pet_id, element) if species else 0
        single = _rewards(species["single_by_level"], level) if species else Counter()
        shared = self.summary.iconography_elements.get(element, {})
        if single:
            add_table_attrs(kibo.out_modifiers, single, f"iconography:single:{kibo.pet_id}:{level}", self.attrs)
        if shared:
            add_table_attrs(kibo.out_modifiers, shared, f"iconography:element:{int(element)}", self.attrs)
        total = Counter(single)
        total.update(shared)
        self.summary.kibo_iconography[slot] = KiboIconographyBonus(
            pet_id=kibo.pet_id, first_element=element, level=level, single=dict(single), element=shared,
            total=dict(total), effective_total={attr: f32_mul(value, decay) for attr, value in total.items()},
        )
        self._apply_matching(slot, "kibo", kibo.stage1, kibo.out_modifiers)
