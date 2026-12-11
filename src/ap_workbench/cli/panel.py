"""Compute and display static team panels."""

from ap_workbench.domain.stats import BASE_ATTRS, CD_SKILL, RATIO_ATTRS
from ap_workbench.engine.stats.team import build_team, compare_factors


LABELS = {
    "atk": "攻击", "def_": "防御", "max_hp": "生命", "mastery": "超限强度", "break_value": "破韧值",
    "cri": "暴击率", "cri_dmg": "暴击伤害", "mastery_cr": "超限会心率", "sp_get_up": "能量回复",
    "break_eff": "架势破坏效率", "dmg_up": "伤害增幅", "dmg_down": "伤害减免", "heal_up": "治疗增幅",
    "def_pen_pct": "防御穿透", "skill_cd_down": "技能冷却缩减",
}
ELEMENTS = "无火风地木冰水雷光暗"


def _panel_lines(stage1, panel, attributes):
    print(f"{'属性':<14} {'一阶':>16} {'二阶实时':>16} {'UI总计':>12} {'UI白字':>12} {'UI绿字':>12}")
    for field in (*BASE_ATTRS.values(), *RATIO_ATTRS.values()):
        ratio = field in RATIO_ATTRS.values()
        base, live = (float(getattr(obj, field)) for obj in (stage1, panel.live))
        displayed = [getattr(obj, field) for obj in (panel.ui_total, panel.ui_white, panel.ui_green)]
        if ratio:
            values = [f"{v:.8%}" for v in (base, live)] + [f"{v / 100:.2f}%" for v in displayed]
        else:
            values = [f"{v:.9f}".rstrip("0").rstrip(".") for v in (base, live)] + [str(v) for v in displayed]
        print(f"{LABELS[field]:<14} {values[0]:>16} {values[1]:>16} {values[2]:>12} {values[3]:>12} {values[4]:>12}")
    for field, label in (("elem_dmg_up", "伤害"), ("elem_dmg_down", "抗性"), ("other", "")):
        for key, value in sorted(getattr(panel.live, field).items()):
            is_ratio = field != "other" or attributes[str(key)]["isRatio"]
            if field == "other":
                heading = "通用冷却时间修正" if key == CD_SKILL else attributes[str(key)]["name"] or str(key)
            else:
                heading = ELEMENTS[key] + label
            values = [getattr(stage1, field).get(key, 0), value]
            ui = [getattr(p, field).get(key, 0) for p in (panel.ui_total, panel.ui_white, panel.ui_green)]
            values = ([f"{float(v):.8%}" for v in values] + [f"{v / 100:.2f}%" for v in ui] if is_ratio
                      else [f"{float(v):.9g}" for v in values] + [str(v) for v in ui])
            print(f"{heading:<14} {values[0]:>16} {values[1]:>16} {values[2]:>12} {values[3]:>12} {values[4]:>12}")


def _print_team(team, attributes):
    bonuses = team.global_summary
    print(f"全局增益 {'开启' if bonuses.enabled else '已暂停'}")
    if bonuses.enabled:
        totems = "、".join(f"{entry.name} Lv{entry.level}" for entry in bonuses.totems)
        elements = sum(bool(values) for values in bonuses.iconography_elements.values())
        pets = sum(bool(entry.total) for entry in bonuses.kibo_iconography.values())
        print(f"  图腾 {totems or '无'} | 图鉴 {elements} 个元素、{pets} 只奇波生效"
              f" | 深渊 {len(bonuses.abyss_buff_ids)} 项 | 自定义 {bonuses.custom_count} 项")
    for i, slot in enumerate(team.slots, 1):
        print(f"\n{i}号位 {slot.hero.name}")
        _panel_lines(slot.stage1, slot.hero_panel, attributes)
        entries = "、".join(f"{row['name']} Lv{row['level']}" for row in slot.equips.entries.values())
        sets = "、".join(f"{row['name']} ×{row['count']}" for row in slot.equips.sets.values())
        print(f"装备词条 {entries or '无'} | 套装 {sets or '无'}")
        tags = slot.hero_modifiers.tagged_modifiers
        if tags:
            print("动作标签增益", ", ".join(f"{tag} {dict((attrs, float(v)) for attrs, v in vals.items())}"
                                          for tag, vals in sorted(tags.items())))
        if slot.soulessence:
            soul = slot.soulessence
            print(f"灵子 {soul.name} | 阶数 {soul.passive_parameters['skill_level']} | "
                  f"职业被动 {'生效' if soul.passive_active else '停用'}")
        if slot.kibo:
            print(f"\n奇波 {slot.kibo.name} | 牵绊 Lv{slot.kibo.favorability}")
            _panel_lines(slot.kibo.stage1, slot.kibo_panel, attributes)
            for index in range(1, 9):
                factor = slot.kibo.factors.get(index)
                print(f"  槽 {index}  {factor['name'] if factor else '空'}")
            if slot.inherited_live:
                values = " / ".join(f"{LABELS[k]} {float(v):.8g} (UI {slot.inherited_ui[k]})"
                                    for k, v in slot.inherited_live.items())
                print(f"牵绊继承 {values}")
    if team.triggers:
        print("\n战斗触发器")
        for trigger in team.triggers:
            print(f"  {trigger.name} | {trigger.event} | {trigger.source} | {'启用' if trigger.active else '停用'}")
            if trigger.condition:
                print(f"    条件 {trigger.condition}")
            for effect in trigger.effects:
                if hasattr(effect, "stat_channel"):
                    print(f"    {effect.target_scope} {effect.stage} {effect.stat_channel} {float(effect.value):.8g}")
                else:
                    print(f"    {effect.source_owner}.{effect.source_stat} → {effect.target_owner}.{effect.target_stat}")
    for warning in team.warnings:
        print(f"提示 {warning}")


def run_panel(args, config, registry):
    attributes = registry["core_dict"]["battle_info"]
    result = compare_factors(config, registry) if args.compare_factors else build_team(config, registry)
    if args.format == "json":
        print(result.model_dump_json(indent=2))
    elif args.compare_factors:
        print("启用因子")
        _print_team(result.enabled, attributes)
        print("\n停用因子")
        _print_team(result.disabled, attributes)
        print("\n启用后的实时面板变化")
        for i, diff in enumerate(result.panel_differences, 1):
            for owner, values in diff.items():
                fields = {k: ({a: b for a, b in v.items() if b} if isinstance(v, dict) else v)
                          for k, v in values.model_dump(mode="json").items()}
                nonzero = {k: v for k, v in fields.items() if v}
                print(f"  {i}号位 {('角色' if owner == 'hero' else '奇波')} {nonzero or '无'}")
        print("因子新增触发器", "、".join(t.name for t in result.added_triggers) or "无")
    else:
        _print_team(result, attributes)
