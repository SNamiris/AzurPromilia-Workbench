"""Combine static builds using each direction of the bond once."""

from collections import defaultdict

from ...domain.effects import BuffSpec, ConversionSpec
from ...domain.stats import BASE_ATTRS, PanelStats, Stage2Modifiers, add_table_attrs
from ...domain.team import FactorComparisonReport, TeamBuildConfig, TeamStaticSnapshot, UnitBuildSnapshot
from ...precision import f32_add, f32_mul, f32_sub, trunc_zero
from ...registry.loader import load_registry
from .equip import build_equip
from .global_bonuses import GlobalBonuses
from .hero import build_hero
from .kibo import build_kibo
from .soulessence import build_soulessence
from .stage2 import combine_panel_stats, display_panel, live_stats

BOND_FIELDS = ("atk", "def_", "max_hp")

def _with_bond(base, inherited, decay):
    result = base.model_copy()
    for stat in BOND_FIELDS:
        setattr(result, stat, f32_mul(f32_add(getattr(base, stat), inherited.get(stat, 0)), decay))
    return result


def _scope_trigger(trigger, slot, owner):
    prefix = f"slot:{slot}:{owner}:"
    effects = [effect.model_copy(update={"id": prefix + effect.id, "source": prefix + effect.source})
               for effect in trigger.effects]
    return trigger.model_copy(update={"id": prefix + trigger.id, "source": prefix + trigger.source,
                                      "effects": effects})


def build_team(config: TeamBuildConfig, registry=None) -> TeamStaticSnapshot:
    registry = registry if registry is not None else load_registry()
    attrs = registry["core_dict"]["battle_info"]
    global_bonuses = GlobalBonuses(config, registry)
    slots, collected, warnings = [], global_bonuses.triggers, global_bonuses.warnings
    seen = set()
    owners = defaultdict(set)
    for slot, cfg in enumerate(config.slots, start=1):
        hero = build_hero(cfg.hero, registry)
        if hero.hero_id in seen:
            raise ValueError(f"队伍中角色 {hero.name} 重复")
        seen.add(hero.hero_id)
        equips = build_equip(cfg.equips, registry)
        soulessence = build_soulessence(cfg.soulessence, hero.profession_id, registry) if cfg.soulessence else None
        stage1 = hero.stage1.model_copy(deep=True)
        if soulessence:
            for key in (1, 3, 5):
                stage1.add_attr(key, getattr(soulessence.stage1, BASE_ATTRS[key]))

        hero_mods = Stage2Modifiers()
        hero_modules = [m for m in (hero, equips, soulessence) if m is not None]
        for module in hero_modules:
            hero_mods.extend(module.out_modifiers, attrs)
        global_bonuses.apply_hero(slot, stage1, hero_mods)
        pre_live = live_stats(stage1, hero_mods)
        pre_panel = display_panel(stage1, pre_live, attrs)

        kibo, kibo_panel = None, None
        inherited_live, inherited_ui = {}, {}
        final_live = pre_live
        if cfg.kibo:
            kibo_cfg = cfg.kibo
            if config.enable_factors is not None:
                kibo_cfg = kibo_cfg.model_copy(update={"enable_factors": config.enable_factors})
            kibo = build_kibo(kibo_cfg, registry)
            decay = f32_sub(1, kibo_cfg.link_decay_ratio)
            global_bonuses.apply_kibo(slot, kibo, decay)
            if kibo.in_party:
                inherited_live = {name: f32_mul(getattr(pre_live, name), kibo.inheritance_ratio)
                                  for name in BOND_FIELDS}
                inherited_ui = {name: trunc_zero(value) for name, value in inherited_live.items()}
                # Apply the reverse bond to the existing live values. Do not
                # rebuild pre_live from these updated modifiers.
                add_table_attrs(hero_mods, kibo.hero_bonus, f"kibo:{kibo.pet_id}:bond", attrs)
                final_live = pre_live.model_copy(deep=True)
                for attr, value in kibo.hero_bonus.items():
                    base_attr = attrs[str(attr)]["attrGroup"][0]
                    final_live.add_attr(base_attr, value)
            kibo_base = live_stats(kibo.stage1, kibo.out_modifiers)
            display_input = _with_bond(kibo_base, inherited_ui, decay)
            kibo_live = _with_bond(kibo_base, inherited_live, decay)
            # Game UI splits Kibo stats via petState.lua:getPetAttSplitValue:
            # ui_white uses Lua math.round(localAttrDict.baseValue) even for MAXHP (e.g. 7882.6177 -> 7883),
            # while in-party ui_total comes from server aliveProperty (MAXHP truncated) and ui_green = total - white.
            kibo_panel = display_panel(kibo.stage1, kibo_live, attrs, display_input, round_white_hp=True)
            warnings.extend(kibo.warnings)
            if kibo.in_party:
                collected.extend(_scope_trigger(t, slot, "kibo") for t in kibo.triggers)
        for module in hero_modules:
            collected.extend(_scope_trigger(t, slot, "hero") for t in module.triggers)
            warnings.extend(module.warnings)
        final_panel = display_panel(stage1, final_live, attrs)
        slots.append(UnitBuildSnapshot(
            hero=hero, stage1=stage1, hero_modifiers=hero_mods, hero_pre_kibo=pre_panel,
            hero_panel=final_panel, equips=equips, soulessence=soulessence, kibo=kibo,
            kibo_panel=kibo_panel, inherited_live=inherited_live, inherited_ui=inherited_ui,
        ))

    conversions = []
    conflict_names = {}
    conflict_kinds = defaultdict(set)
    for trigger in collected:
        if not trigger.active:
            continue
        for effect in trigger.effects:
            if isinstance(effect, ConversionSpec):
                conversions.append(effect)
            elif isinstance(effect, BuffSpec) and effect.team_unique_key and effect.source.startswith("slot:"):
                parts = effect.source.split(":")
                owners[effect.team_unique_key].add(int(parts[1]))
                conflict_names.setdefault(effect.team_unique_key, effect.name)
                conflict_kinds[effect.team_unique_key].add(parts[2])
    conflicts = {key: sorted(indices) for key, indices in owners.items() if len(indices) > 1}
    # Repeated kibo factors and skills can refresh shared effects and keep covering the team after a swap.
    warnings.extend(f"{conflict_names[key]} 在位置 {indices} 重复，战斗中沿用同源唯一规则"
                    for key, indices in conflicts.items() if conflict_kinds[key] != {"kibo"})
    return TeamStaticSnapshot(slots=slots, triggers=collected, conversions=conversions,
                              warnings=warnings, team_unique_conflicts=conflicts, global_summary=global_bonuses.summary)


def compare_factors(team_config: TeamBuildConfig, registry=None) -> FactorComparisonReport:
    registry = registry if registry is not None else load_registry()
    enabled = build_team(team_config.model_copy(update={"enable_factors": True}), registry)
    disabled = build_team(team_config.model_copy(update={"enable_factors": False}), registry)
    differences = []
    for with_slot, without_slot in zip(enabled.slots, disabled.slots):
        diff = {"hero": combine_panel_stats(with_slot.hero_panel.live, without_slot.hero_panel.live, f32_sub, PanelStats)}
        if with_slot.kibo_panel:
            diff["kibo"] = combine_panel_stats(with_slot.kibo_panel.live, without_slot.kibo_panel.live, f32_sub, PanelStats)
        differences.append(diff)
    on = {trigger.id: trigger for trigger in enabled.triggers}
    off = {trigger.id: trigger for trigger in disabled.triggers}
    return FactorComparisonReport(
        enabled=enabled, disabled=disabled, panel_differences=differences,
        added_triggers=[trigger for key, trigger in on.items() if key not in off],
        removed_triggers=[trigger for key, trigger in off.items() if key not in on],
    )
