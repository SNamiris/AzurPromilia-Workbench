"""Soulessence level curves and profession-gated passives."""

from ...domain.common import Profession
from ...domain.stats import Stage1Bucket, Stage2Modifiers, add_table_attrs
from ...domain.team import SoulessenceBuildConfig, SoulessenceStaticResult
from ...precision import f32
from ...registry.loader import find_record, load_registry
from .compiled_rules import apply_rule


def build_soulessence(config: SoulessenceBuildConfig, wearer_profession_id: Profession,
                     registry=None) -> SoulessenceStaticResult:
    registry = registry if registry is not None else load_registry()
    data = registry["soulessence"]
    attrs = registry["core_dict"]["battle_info"]
    item_id, row = find_record(data["soulessence"], config.soulessence_id, "灵子")
    level_data = data["values"][str(row["attribute"])][str(config.level)]
    stage1 = Stage1Bucket(**{field: f32(level_data[str(attr)])
                             for attr, field in ((1, "atk"), (3, "def_"), (5, "max_hp"))})
    mods, warnings = Stage2Modifiers(), []
    add_table_attrs(mods, {k: v for k, v in level_data.items() if k not in ("1", "3", "5")},
                    f"soulessence:{item_id}:curve", attrs)
    passive = data["grades"][str(item_id)][str(config.grade - 1)]
    profession = row["validProfession"]
    allowed = profession in (0, int(wearer_profession_id))
    if not allowed:
        warnings.append(f"{row['name']}的被动需要职业 {profession}，当前职业为 {int(wearer_profession_id)}")
    elif passive["rule"] is None:
        warnings.append(f"{row['name']}的被动已保留实表参数，当前缺少结构化规则")
    triggers = apply_rule(passive["rule"], mods, attrs, f"soulessence:{item_id}:{config.grade}") if allowed else []
    return SoulessenceStaticResult(
        soulessence_id=item_id, name=row["name"], stage1=stage1, out_modifiers=mods, warnings=warnings,
        passive_active=allowed, passive_parameters={k: v for k, v in passive.items() if k != "rule"},
        triggers=triggers,
    )
