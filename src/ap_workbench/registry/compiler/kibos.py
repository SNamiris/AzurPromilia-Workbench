"""Compile Kibo progression, skill, inheritance, and factor records."""

from collections import Counter, defaultdict

from ...precision import to_i32
from .inputs import group, index, pairs, require, vector
from .rules import compile_rule
from .skills import kibo_skill_book, skill_book
from .source_models import KiboRules


def kibos(context):
    io = context.inputs
    rules = KiboRules.model_validate(io.rules("kibo_rules"))
    dna = index(io.table("pet_dna"))
    dna_names = {k: io.text("pet_dna")[r["name"]] for k, r in dna.items()}
    # Free-factor quality variants often have no evolution edge. The text name
    # and the slot class identify those families without merging unrelated names.
    parents = {k: k for k in dna}

    def root(k):
        while parents[k] != k:
            k = parents[k]
        return k

    def union(a, b):
        left, right = sorted((root(a), root(b)), key=int)
        parents[right] = left

    variants = {}
    for k, r in dna.items():
        target = r["evoDnaId"]
        if target != "0":
            require(target in dna and r["talentDnaType"] == dna[target]["talentDnaType"],
                    f"因子 {k}: 进化断链或跨轨")
            union(k, target)
        variant_key = (r["talentDnaType"], dna_names[k].split("·", 1)[0])
        union(k, variants.setdefault(variant_key, k))
        seen = {k}
        while target != "0":
            require(target not in seen and target in dna, f"因子 {k}: 进化链循环或断链")
            seen.add(target)
            target = dna[target]["evoDnaId"]
    skill_ids = set(dna) | {str(i) for i in rules.intrinsic_skills}
    skills = skill_book(context, skill_ids)
    require(set(skills) == skill_ids, "奇波技能或因子技能断链")
    require(all(str(i) in dna and root(str(i)) == str(i) for i in rules.factor_families),
            "因子 YAML 必须引用真实因子族根")
    require(all(str(i) in dna for i in rules.factors), "因子 YAML 必须引用真实因子 ID")
    attrup = index(io.table("skillsub_attrup"))
    factors = {}
    for key, r in dna.items():
        name = dna_names[key]
        family = int(root(key))
        data = skills[key]["levels"]["1"]
        static = context.attrs(attrup[key]["attributeList"]) if key in attrup else {}
        rule = rules.factors.get(int(key)) or rules.factor_families.get(family)
        program = compile_rule(context, rule, f"dna:{key}", name, data) if rule else None
        factors[key] = {"name": name, "talentDnaType": int(r["talentDnaType"]), "type": int(r["type"]),
                        "evoDnaId": int(r["evoDnaId"]), "family_root_id": family,
                        "rarity": int(r["rarity"]), "isRarity": int(r["isRarity"]),
                        "gradeScore": to_i32(int(r["gradeScore"])), "static": static,
                        "description": data["description"], "parameters": data.get("parameters", []),
                        "classification": ("hybrid" if static and program else "static" if static else
                                           program["kind"] if program else "descriptive"),
                        "rule": program}
    require(Counter(r["talentDnaType"] for r in factors.values()) == {1: 96, 2: 138}, "奇波因子分轨数量不符")
    require(all(r["classification"] != "descriptive" for r in factors.values()), "奇波因子须全部结构化")
    intrinsic = {}
    for i, rule in rules.intrinsic_skills.items():
        skill = skills[str(i)]
        intrinsic[str(i)] = {
            level: compile_rule(context, rule, f"kibo_skill:{i}:{level}", skill["name"], data)
            for level, data in skill["levels"].items() if "description" in data
        }
    templates = context.templates()
    starsoul = {}
    for key, rows in group(io.table("pet_starsoul"), "templateId").items():
        ordered = sorted(rows, key=lambda r: (int(r["group"]), int(r["node"])))
        starsoul[key] = [{
            "id": int(r["id"]), "group": int(r["group"]), "node": int(r["node"]),
            "attrs": context.attrs(r["attrSumParam"]), "skill": int(r["skillSumParam"]),
            "attr_increment": context.attrs(r["attrParam"]), "skill_increment": int(r["skillParam"]),
        } for r in ordered]
    require(sum(map(len, starsoul.values())) == 126, "奇波源脉应有 126 个节点")
    kibos = {}
    referenced_intrinsic = set()
    for r in io.table("pet"):
        key = r["id"]
        template_id = key if key in templates else r["propertyId"]
        innate = vector(r["petTalentDna"])
        require(all(str(i) in factors and factors[str(i)]["talentDnaType"] == 1 for i in innate),
                f"奇波 {key}: 先天因子断链或跨轨")
        template = r["starsoulId"]
        require(template == "0" or template in starsoul, f"奇波 {key}: 源脉断链")
        signature = [int(x.split("#")[1]) for x in r["signatureSkillList"].split("|") if x]
        fixed = [int(x.split("#")[1]) for x in r["fPropertyskillList"].split("|") if x]
        small = [dict(slot=slot, skill_id=skill_id, level=level)
                 for slot, skill_id, level in (map(int, term.split("#"))
                                               for term in filter(None, r["skillList"].split("|")))]
        breaks = [dict(slot=slot, skill_id=skill_id)
                  for slot, skill_id in (map(int, term.split("#"))
                                         for term in filter(None, r["breakSkillList"].split("|")))]
        referenced_intrinsic.update(signature + fixed)
        kibos[key] = {
            **io.localized("pet", r, "name"), "elements": vector(r["element"]), "petStage": int(r["petStage"]),
            "petrare": int(r["petrare"]), "isBattle": bool(int(r["isBattle"])), "starsoulId": int(template),
            "petTalentDna": innate, "attrRecommend": vector(r["attrRecommend"]),
            "species_template_id": int(template_id) if template_id in templates else None,
            "species_ratio": pairs(templates[template_id]) if template_id in templates else None,
            "signature_skills": signature, "property_skills": fixed,
            "small_skills": small, "break_skills": breaks,
        }
    require(len(kibos) == 258, "奇波主表应有 258 只")
    require(set(rules.intrinsic_skills) <= referenced_intrinsic, "奇波固有技能无物种引用")
    unlocks = {
        key: [{"pet_level": int(r["petLevel"]), "skill_level": int(r["skillLevel"])}
              for r in sorted(rows, key=lambda r: int(r["petLevel"]))]
        for key, rows in group(io.table("pet_skill"), "petId").items()
    }
    require(len(unlocks) == 218 and
            all([(row["pet_level"], row["skill_level"]) for row in rows] == [(21, 2), (41, 3), (61, 4), (81, 5)]
                for rows in unlocks.values()),
            "奇波技能等级解锁阶梯不完整")
    potentials = defaultdict(dict)
    for r in io.table("pet_talent_upgrade"):
        context.check_attrs({r["attrId"]: 0})
        potentials[r["attrId"]][r["level"]] = {
            field: int(r[field]) for field in ("InterA", "InterB", "kiboDuelInterA", "kiboDuelInterB",
                                               "nextExpVal", "nextAttrVal")
        }
    require(len(potentials) == 6 and all(len(r) == 9 for r in potentials.values()), "奇波潜能矩阵不完整")
    aptitude = [
        {**r, "id": int(r["id"]), "grade": vector(r["grade"]), "filterContentId": int(r["filterContentId"])}
        for r in io.table("pet_talent")
    ]
    factor_types = {}
    for r in io.table("pet_dna_type"):
        # This text export uses type 1..5 where the numeric table uses 501..505.
        type_id = int(r["id"]) - 500
        handle = str((type_id << 32) + (int(r["name"]) & 0xffffffff))
        factor_types[str(type_id)] = io.text("pet_dna_type")[handle]
    return {
        "kibos": kibos, "factors": factors, "intrinsic_skills": intrinsic,
        "skills": kibo_skill_book(context, kibos), "skill_unlocks": unlocks,
        "battle_templates": {str(i): pairs(templates[str(5001000 + i)]) for i in range(1, 101)},
        "duel_templates": {str(i): pairs(templates[str(5002000 + i)]) for i in range(1, 101)},
        "starsoul": starsoul, "potentials": dict(potentials), "aptitude": aptitude,
        "favorability": {r["level"]: {"rate": int(r["levelEffect"]), "hero_attrs": context.attrs(r["levelEffectHero"]),
                                      **io.localized("pet_favorability", r, "desc")}
                         for r in io.table("pet_favorability")},
        "inheritance": [
            {**io.localized("pet_attributeinheritance", r, "name"), "source_attr": int(r["attrVal"]),
             "target_attr": int(r["petAttrVal"]), "adjustment": to_i32(int(r["adjustment"]))}
            for r in io.table("pet_attributeinheritance")
        ],
        "grade": io.table("pet_grade"), "factor_types": factor_types,
    }
