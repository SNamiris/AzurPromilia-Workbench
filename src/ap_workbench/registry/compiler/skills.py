"""Build skill records and their level and logic data."""

from ...precision import f32_div
from .inputs import group, index, numeric, pairs, require, vector


def skill_book(context, ids, *, compact=False):
    io = context.inputs
    skills = index(io.table("skill"))
    levels = group(io.table("skill_level"), "skillId")
    parameters = group(io.table("skillsub_ele_value"), "skillId")
    text = {} if compact else io.text("skill_level")
    result = {}
    for skill_id in sorted(ids, key=int):
        base = skills.get(skill_id)
        if base is None and skill_id not in levels and skill_id not in parameters:
            continue
        rows = {}
        for r in levels.get(skill_id, []):
            level = {"display_multipliers": r["value"].split("|") if r["value"] else []}
            if not compact:
                level.update(
                    name=text.get(r["skillName"], ""),
                    description=text.get(r["skillDescribe"], ""),
                    detail=text.get(r["skillDescribeDetail"], ""),
                    display_names=[text.get(k, "") for k in r["name"].split("|") if k],
                    sub_skill_id=int(r["subSkillId"]),
                )
            rows[r["level"]] = level
        for r in parameters.get(skill_id, []):
            level = rows.setdefault(r["level"], {})
            level.setdefault("parameters", []).append({
                "id": int(r["id"]), "element_id": int(r["elementId"]),
                "values": pairs(r["valueParam"]), "override_duration": numeric(r["overrideDuration"]),
            })
        meta = {}
        if base is not None:
            element_code = base["skillElement"]
            meta = {
                **io.localized("skill", base, "name"),
                "element_code": vector(element_code) if "|" in element_code else int(element_code or 0),
                "skill_type": int(base["skillType"]),
            }
            if not compact:
                meta.update(display_type=int(base["skillDisplayType"]), parent_skill=int(base["parentSkill"]))
        if compact:
            for level in rows.values():
                level.setdefault("display_multipliers", [])
                level.setdefault("parameters", [])
        result[skill_id] = {**meta, "levels": rows}
    return result

def skill_logic(context, skills, *, kibo=False):
    logic = index(context.inputs.table("skillsub_logic"), "skillId")
    for key in skills.keys() & logic.keys():
        row = logic[key]
        cooldown = int(row["coolDown"])
        skills[key].update(
            cool_down_ms=cooldown, cool_down_sec=float(f32_div(cooldown, 1000)),
            cool_down_default_ms=int(row["coolDownDefault"]), sp_cost=int(row["spCost"]),
            cooldown_charges=max(1, int(row.get("coolDownCount") or 0)),
            self_cd_group=int(row.get("selfCDGroup") or 0), self_cd_ms=int(row.get("selfCD") or 0),
            public_cd_group=int(row.get("publicCDGroup") or 0), public_cd_ms=int(row.get("publicCD") or 0),
            gcd_ms=int(row.get("GCD") or 0),
        )
        if kibo:
            skills[key].update(skill_tag=int(row["skillTag"]), pet_skill_logic_tag=vector(row["petSkillLogicTag"]))

def kibo_skill_book(context, kibos):
    ids = {str(row["skill_id"]) for kibo in kibos.values()
           for key in ("small_skills", "break_skills") for row in kibo[key]}
    ids.update(str(skill) for kibo in kibos.values() for skill in kibo["signature_skills"])
    skills = skill_book(context, ids, compact=True)
    skill_logic(context, skills, kibo=True)
    require(ids == skills.keys() and all("skill_type" in s and "cool_down_sec" in s for s in skills.values()),
            "奇波战斗技能主表或逻辑断链")
    return skills
