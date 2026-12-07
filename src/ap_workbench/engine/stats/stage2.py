"""Assemble live second-stage panels and their integer display values."""

from ...domain.stats import BASE_ATTRS, EXTRA_FIELDS, PERCENT_FIELDS, RATIO_ATTRS, PanelDisplay, PanelStats, Stage2Panel
from ...precision import bankers_round, f32_add, f32_mul, f32_sub, lua_round, trunc_zero

STAGE1_DISPLAY_FIELDS = {"display_green_flat", "display_green_contributions"}


def combine_panel_stats(left, right, op, stat_type):
    out = {}
    for field in PanelStats.model_fields:
        lhs, rhs = getattr(left, field), getattr(right, field)
        if isinstance(lhs, dict):
            out[field] = {k: op(lhs.get(k, 0), rhs.get(k, 0)) for k in sorted(lhs.keys() | rhs.keys())}
        else:
            out[field] = op(lhs, rhs)
    return stat_type(**out)


def live_stats(stage1, mods):
    flat = mods.out_flat
    delta = PanelStats.model_validate({
        **flat.model_dump(exclude=set(EXTRA_FIELDS.values())),
        **{BASE_ATTRS[k]: getattr(flat, field) for k, field in EXTRA_FIELDS.items()},
    })
    scaled = PanelStats.model_validate(stage1.model_dump(exclude=STAGE1_DISPLAY_FIELDS))
    for key, field in PERCENT_FIELDS.items():
        stat = BASE_ATTRS[key]
        setattr(scaled, stat, f32_mul(getattr(scaled, stat), f32_add(1, getattr(mods.out_pct, field))))
    for attr_id, pct in mods.out_pct.other.items():
        scaled.other[attr_id] = f32_mul(scaled.other.get(attr_id, 0), f32_add(1, pct))
    return combine_panel_stats(scaled, delta, f32_add, PanelStats)


def _display(panel, attributes, *, round_hp=False):
    fields = panel.model_dump()
    for name in RATIO_ATTRS.values():
        fields[name] = bankers_round(f32_mul(fields[name], 10000))
    for name in BASE_ATTRS.values():
        if name == "max_hp":
            # Hero panels and server battle entities truncate MAXHP, whereas Kibo UI white
            # (petState.lua:getPetAttSplitValue) runs Lua math.round on localAttrDict.baseValue.
            fields[name] = lua_round(fields[name]) if round_hp else trunc_zero(fields[name])
        else:
            fields[name] = bankers_round(fields[name])
    for name in ("elem_dmg_up", "elem_dmg_down"):
        fields[name] = {k: bankers_round(f32_mul(v, 10000)) for k, v in fields[name].items()}
    fields["other"] = {
        key: bankers_round(f32_mul(value, 10000) if attributes[str(key)]["isRatio"] else value)
        for key, value in fields["other"].items()
    }
    return PanelDisplay(**fields)


def display_panel(stage1, live, attrs, ui_live=None, *, round_white_hp=False):
    white = PanelStats.model_validate(stage1.model_dump(exclude=STAGE1_DISPLAY_FIELDS))
    for name, value in stage1.display_green_flat.items():
        setattr(white, name, f32_sub(getattr(white, name), value))
    ui_white = _display(white, attrs, round_hp=round_white_hp)
    ui_total = _display(live if ui_live is None else ui_live, attrs)
    ui_green = combine_panel_stats(ui_total, ui_white, int.__sub__, PanelDisplay)
    return Stage2Panel(live=live, ui_total=ui_total, ui_white=ui_white, ui_green=ui_green)
