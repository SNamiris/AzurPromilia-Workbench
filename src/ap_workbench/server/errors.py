"""Chinese HTTP error messages shared by all routes."""

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

FIELD_LABELS = {
    "body": "", "query": "", "slots": "编队", "hero": "角色", "hero_id": "角色",
    "level": "等级", "rank": "临阶", "grade": "阶数", "favorability": "好感或牵绊",
    "rank_star_gifts": "当前临阶星赐槽", "skill_levels": "技能等级",
    "kibo": "奇波", "pet_id": "物种", "potentials": "潜能", "starsoul_stage": "源脉阶数",
    "link_decay_ratio": "连结紊乱比例", "factors": "因子",
    "equips": "装备", "pieces": "装备槽", "slot": "部位", "equip_id": "装备 ID",
    "quality": "品级", "star": "突破星级", "skill_entries": "技能词条", "soulessence": "灵子",
    "script": "排轴脚本", "initial_slot": "初始槽位", "slot_count": "编队人数",
    "enemy": "敌方配置", "enemy_id": "实表敌人", "enemy_type": "敌人类型",
    "difficulty_group": "难度组", "pack_id": "关卡编组", "timing_mode": "时间模式",
    "kibo_auto_skill_mode": "奇波伴战小技能", "ai_gap_sec": "奇波行动间隔（秒）",
    "include_kibo_damage": "计入奇波伤害", "crit_mode": "暴击口径", "combo_insertions": "合击插入步位",
    "kibo_passive_overrides": "奇波常驻叠层覆写", "stage_atk_mult": "关卡攻击倍率",
    "stage_hp_mult": "关卡生命倍率", "stage_poise_mult": "关卡架势倍率",
    "coop_players": "联机人数", "coop_tier": "联机档位", "def_ratio_override": "防御倍率覆写",
    "elements_override": "敌方属性覆写", "cancel_level_pressure": "取消等级压制",
    "enable_dynamic_toughness": "启用动态韧性",
    "team": "队伍配置", "config": "配置", "yaml_text": "YAML 文本",
    "global_bonuses": "全局增益", "enabled": "是否开启", "totems": "家园图腾",
    "kibo_iconography": "奇波图鉴", "mode": "图鉴录入模式", "default_level": "默认调查等级",
    "element_levels": "元素调查等级", "element_totals": "元素属性总览", "atk": "攻击", "def_": "防御", "max_hp": "生命",
    "pet_overrides": "物种调查覆盖", "abyss_buff_ids": "深渊词条", "custom_modifiers": "自定义增益",
    "id": "标识", "name": "名称", "target_scope": "作用目标", "slot_index": "槽位号",
    "stage": "结算位阶", "stat": "属性", "value": "数值", "notes": "备注",
}
VALIDATION_LABELS = {
    "missing": "必填", "int_parsing": "须为整数", "int_type": "须为整数",
    "float_parsing": "须为数字", "string_type": "须为文本", "bool_parsing": "须为布尔值",
    "dict_type": "须为键值对象", "list_type": "须为列表", "extra_forbidden": "不支持该字段",
    "model_type": "须为配置对象", "model_attributes_type": "须为配置对象",
    "enum": "不在允许的选项内", "literal_error": "不在允许的选项内", "json_invalid": "JSON 格式错误",
}


def validation_detail(exc):
    messages = []
    for error in exc.errors():
        location = " / ".join(filter(None, (
            str(part + 1) if isinstance(part, int) else FIELD_LABELS.get(part, part)
            for part in error["loc"]
        )))
        kind, ctx = error["type"], error.get("ctx", {})
        limit = {"greater_than_equal": ("ge", "至少"), "less_than_equal": ("le", "至多"),
                 "too_short": ("min_length", "至少"), "too_long": ("max_length", "至多"),
                 "string_too_long": ("max_length", "至多")}.get(kind)
        if limit:
            message = f"{limit[1]}为 {ctx[limit[0]]}"
        elif kind == "value_error":
            message = str(ctx.get("error", "配置值无效"))
        else:
            message = VALIDATION_LABELS.get(kind, "配置值无效")
        messages.append(f"{location or '配置'}：{message}")
    return "；".join(dict.fromkeys(messages))


def install_error_handlers(app):
    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    async def validation_error(_request, exc):
        return JSONResponse({"detail": validation_detail(exc)}, status_code=422)

    @app.exception_handler(ValueError)
    async def engine_error(_request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)
