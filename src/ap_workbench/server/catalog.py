"""Project the compiled registry into searchable UI records."""

from decimal import Decimal
import re

from ap_workbench.domain.stats import BASE_ATTRS, CUSTOM_STAT_IDS, PERCENT_FIELDS
from ap_workbench.precision import bp_to_f32, f32_add

ELEMENT_COLORS = (
    "#a3c3d0", "#ff6364", "#ff9537", "#ce8556", "#9ed948",
    "#59d7d4", "#60bbff", "#708bff", "#e2ca2a", "#8e65da",
)
QUALITATIVE_ENTRIES = {1001, 1003, 1005, 1007}
MARKUP = re.compile(r"</?(?:color|link|img|size|b|i)(?:[\s=][^<>]*)?>", re.I)
DECIMAL_RATIO = re.compile(r"0\.\d+")


def plain_text(text, values=()):
    text = MARKUP.sub("", text or "").replace(r"\n", "\n")
    return re.sub(r"\{(\d+)\}", lambda m: str(values[int(m[1])])
                  if int(m[1]) < len(values) and values[int(m[1])] != "" else f"〔参数 {int(m[1]) + 1}〕", text)


def _entry_params(raw):
    if not raw:
        return ()
    return [f"{(Decimal(part) * 100).normalize():f}%" if DECIMAL_RATIO.fullmatch(part) else part
            for part in raw.split("|")]


def skill_text(row):
    return plain_text(row.get("description"), row.get("display_multipliers", []))


def _heroes(data):
    for hero in data["heroes"].values():
        core_skills = []
        for skill_id in hero["forms"][0]["skillSystem"][:4]:
            skill = data["skills"].get(str(skill_id), {})
            core_skills.append({
                "id": skill_id, "name": skill.get("name", ""), "element_code": skill.get("element_code"),
                "levels": {level: skill_text(row) for level, row in skill.get("levels", {}).items()
                           if 1 <= int(level) <= 12},
            })
        yield {
            **hero["meta"], "skills": core_skills, "star_gifts": hero["star_gifts"],
            "grades": {level: {"title": plain_text(row["title"]), "text": plain_text(row["text"]),
                                "mainAttr": row["mainAttr"]}
                       for level, row in hero["grades"].items()},
        }


def _equipment(data):
    equips = []
    for key, row in data["equips"].items():
        main = data["main"].get(str(row["mainAttr"]), {})
        element = data["main"].get(str(row["elementAttr"]), {})
        level = str(row["max_level"])
        equips.append({"id": int(key), **row, "main_preview": main.get(level),
                       "element_preview": element.get(level)})
    return {
        "equips": equips,
        "quality": {key: {**row, "multiplier": float(f32_add(1, bp_to_f32(row["value"])))}
                    for key, row in data["quality"].items()},
        "skillentry": data["skillentry"],
        "entries": [{"id": int(key), "name": row["name"], "max_level": len(row["levels"]),
                     "kind": row["kind"], "qualitative_level": 10 if int(key) in QUALITATIVE_ENTRIES else None,
                     "levels": {level: {"attrs": effect["mainAttr"],
                                        "description": plain_text(effect["skillDesc"], _entry_params(effect["skillParam"]))}
                                for level, effect in row["levels"].items()}}
                    for key, row in data["entries"].items()],
        "sets": [{"id": int(key), "name": row["name"], "static": row["static"],
                  "descriptions": {level: plain_text(desc) for level, desc in row["descriptions"].items()}}
                 for key, row in data["sets"].items()],
    }


def _soulessence(data):
    for key, row in data["soulessence"].items():
        yield {"id": int(key), **row, "level100": data["values"][str(row["attribute"])]["100"],
               "passives": {
                   int(grade) + 1: {
                       "description": skill_text(effect) or plain_text(
                           effect["skillDesc"], _entry_params(effect["skillParam"])),
                       "display_names": effect["display_names"],
                       "display_multipliers": effect["display_multipliers"],
                   }
                   for grade, effect in data["grades"][key].items()
               }}


def _kibos(data):
    for key, row in data["kibos"].items():
        nodes = data["starsoul"].get(str(row["starsoulId"]), [])
        yield {"id": int(key), **{field: row[field] for field in (
            "name", "elements", "petStage", "petrare", "isBattle", "attrRecommend", "starsoulId",
        )}, "playable": row["isBattle"] and row["species_ratio"] is not None,
               "has_species_template": row["species_ratio"] is not None,
               "starsoul_max_stage": nodes[-1]["group"] if nodes else 0,
               "starsoul_node_count": len(nodes),
               "starsoul_style": ("超限特化" if "229" in nodes[-1]["attrs"] else "暴击破韧") if nodes else ""}


def _enemies(data):
    for row in data["enemies"].values():
        species = row["species_ratio"]
        if species is None:
            continue
        yield {
            **{field: row[field] for field in (
                "id", "enemy_type", "elements", "has_poise", "stage1_combo_point_bp",
                "critical_break_point_bp", "diminishing_returns",
            )},
            "name": plain_text(row["name"]),
            "break_duration_sec": species.get("219", 11_000) / 1000,
            "def_ratio": species.get("3", 10_000) / 10_000,
            "poise_ratio": species.get("201", 10_000) / 10_000,
        }


def _globals(data, core):
    custom_stats = []
    for stat, attr in CUSTOM_STAT_IDS.items():
        row = core["battle_info"][str(attr)]
        stages = ["stage2_flat", "stage3_flat"]
        if attr in BASE_ATTRS:
            stages.append("stage1_white")
        if attr in PERCENT_FIELDS:
            stages.extend(("stage2_pct", "stage3_pct"))
        custom_stats.append({"stat": stat, "attr_id": attr, "name": plain_text(row["name"]),
                             "is_ratio": bool(row["isRatio"]), "stages": stages})
    return {
        "totems": [{**row, "desc": plain_text(row["desc"])} for row in data["totems"].values()],
        "iconography": {"level_labels": data["iconography"]["level_labels"],
                        "elements": data["iconography"]["elements"],
                        "species": list(data["iconography"]["species"].values())},
        "abyss_buffs": [{**{key: value for key, value in row.items() if key != "rule"},
                         "description": plain_text(row["description"])}
                        for row in data["abyss_buffs"].values()],
        "custom_stats": custom_stats,
    }


def make_catalog(registry):
    core, kibo = registry["core_dict"], registry["kibos"]
    return {
        "elements": {key: {"id": int(key), **row, "color": ELEMENT_COLORS[int(key)]}
                     for key, row in core["elements"].items()},
        "professions": {key: {"id": int(key), "name": row["name"], "desc": plain_text(row["desc"])}
                        for key, row in core["professions"].items()},
        "battle_info": {key: {"attrID": row["attrID"], "name": row["name"],
                              "isRatio": bool(row["isRatio"]), "attrGroup": row["attrGroup"]}
                        for key, row in core["battle_info"].items()},
        "heroes": list(_heroes(registry["heroes"])),
        "star_gift_templates": registry["heroes"]["star_gift_templates"],
        **_equipment(registry["equips"]),
        "soulessence": list(_soulessence(registry["soulessence"])),
        "kibos": list(_kibos(kibo)),
        "enemies": list(_enemies(registry["enemies"])),
        "factors": [{"id": int(key), **{field: row[field] for field in (
            "name", "talentDnaType", "family_root_id", "rarity", "type", "gradeScore", "classification",
        )}, "description": plain_text(row["description"]), "type_name": kibo["factor_types"][str(row["type"])]}
                    for key, row in kibo["factors"].items()],
        "factor_types": kibo["factor_types"], "potentials": kibo["potentials"], "bond_levels": kibo["favorability"],
        "globals": _globals(registry["globals"], core),
    }
