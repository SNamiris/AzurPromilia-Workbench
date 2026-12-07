# Phase 2 小步骤实施子计划（核心战斗结算引擎 `core_calc.py` + 敌人/奇波技能注册表 + PDF 全 16 组黄金算例零误差闭环）

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> **所属课题**：[总实施方案 PLAN.md](PLAN.md) ｜ [Phase 0 & Phase 1 子计划](PLAN_PHASE0_PHASE1.md) ｜ [前端子计划](PLAN_FRONTEND.md)
> **当前状态**：✅ **全部完成**（Schema `3.0.0` 共 7 份注册表，全 16 组黄金算例整数误差为 0，全量 138 项单测通过）
> **工作目录**：工作台仓库（全部修改仅限于本目录，严禁改动仓库其余目录）
> **机制与数据基线**：
> - 上游只读表源：`tables_lua/*.tsv`（严禁读取 `tables_all/`）+ `tables_csv/*.csv`
> - 机制与算例基线：《蓝原数据机制导论.pdf》（v2.16，PART 01 §1.0~1.11、PART 02 §2.1~2.5、PART 03 §3.1~3.8、PART 07 §7.7~7.8、PART 09 附录）
> - 运行环境：系统 Python 3.10（`numpy`、`pydantic` v2、`pyyaml`、`pytest`、`fastapi`）

---

## 0. 工程纪律与范围约束（开工必读）

1. **禁止过度防御**：
   - 信任 Pydantic v2（`Model` 已全局 `extra="forbid"`）与 `build_registry.py` 编译期强校验，不写冗余的防御性 `try/except`、重复类型判断、多重 fallback 链或无意义参数兜底。
   - 逻辑保持直白紧凑，延续 Phase 0/1 的精炼风格（纯函数、扁平数据结构、无多余抽象层）。
2. **不做复杂向后兼容**：
   - `SCHEMA_VERSION` 直接从 `"2.0.0"` 升级为 `"3.0.0"`（`RegistryEnvelope.schema_version: Literal["3.0.0"]`），**不保留** `"2.0.0"` 双版本兼容或旧字段别名。
   - `REGISTRIES` 直接扩为 7 份（新增 `"enemies"`），同步更新 `tests/test_phase0_phase1.py`、`tests/test_api.py`、`README.md` 与 `docs/PLAN.md`。
3. **严格守住 Phase 2 边界**：
   - **只做**无状态纯函数式结算引擎（`engine/core_calc.py`）、`enemies.json` 与 `kibos.json` 技能扩展编译、核心数据契约补充（`engine/models.py`）与全 16 组黄金算例回归测试（`tests/test_pdf_golden.py`）。
   - **不做** Phase 3 的排轴时间轴状态机、动作 DSL 模拟、奇波并行 AI 调度或前端页面改动（确保现有 API 与 112 项单测继续全绿）。
4. **全程单精度与舍入纪律**：
   - 所有属性合成、乘区累乘一律使用 `engine/precision.py` 的 `f32 / f32_add / f32_sub / f32_mul / f32_div / f32_clamp` 链式运算，绝不在中间乘区提前取整或混入 `float64`。
   - 常规伤害、调谐超限、真实伤害、治疗、轨 A/B 削韧末端统一 `bankers_round`；第三阶实时生命上限、纯削盾、吸血、反伤、敌人基础面板缩放与多血条前 $n-1$ 段向下/向零截断。

---

## Step P2-1：编译 `registry/enemies.json` 与扩展 `registry/kibos.json`（Schema `3.0.0`）

- **修改文件**：
  - `data_loader/schemas.py`
  - `data_loader/build_registry.py`
  - 重新编译生成 `registry/*.json`（共 7 份）

### 1. Schema 与注册表清单更新（`data_loader/schemas.py`）
- `SCHEMA_VERSION = "3.0.0"`，`RegistryEnvelope.schema_version: Literal["3.0.0"]`。
- `REGISTRIES = ("core_dict", "heroes", "equips", "soulessence", "kibos", "globals", "enemies")`。
- 新增 `EnemyRecords(Model)`：
  - `enemies: dict[str, Any]`
  - `difficulty_curves: dict[str, Any]`
  - `packs: dict[str, Any]`
  - `property_skills: dict[str, Any]`
- 扩展 `KiboRecords(Model)`：
  - 新增 `skills: dict[str, Any]`（覆盖 `skillList`、`breakSkillList`、`signatureSkillList` 全部技能元数据、冷却与等级倍率）
  - 新增 `skill_unlocks: dict[str, list[dict[str, int]]]`（来自 `pet_skill.tsv`，218 只奇波的等级解锁阶梯）

### 2. `enemies.json` 编译规格（实表核对结果）
- **敌人主表**（`enemy.tsv` 390 行 + `enemy.csv` 390/390 全覆盖）：
  - **关键关联实测**：`propertyId` 须先查 `unit_property.tsv[propertyId]["baseAttributeId"]`（存在 `310370 -> 300071`、`400094 -> 400084` 两处重定向！），再查 `template_value.tsv`；仅 `320001/320002/320003` 3 行无模板，记 `species_template_id=None, species_ratio=None`。
  - 每条记录保留战斗必需字段：
    - `id: int`, `name: str`, `enemy_type: int`（1=首领 79 / 2=精英 94 / 3=普通 217）
    - `elements: list[int]`（`vector(element)`，支持单/双元素如暗焰兽 `[9, 1]`）
    - `hp_bar_type: int`, `hp_bar_weights: list[int]`（`vector(hpIndex)`；`len > 1` 恰好 30 只多血条首领）
    - `has_poise: bool`（`hpBarWeakness == "1"`，165 只）
    - `critical_break_point_bp: int`（`int(breakPoint or 0)`：2750=64 只首领，2500=101 只精英/首领，0=225 只）
    - `stage1_combo_point_bp: int | None`（`int(kinsAtkPoint)` 若非空：7000=161 只，6000=2 只祸津丸 `400093/400116`）
    - `stage1_stagger_ms: int`（`int(kinsHitTime or 0)`）
    - `diminishing_returns: bool`（`bool(int(diminishingReturns))`，47 只）
    - `property_id: int`, `species_template_id: int | None`, `species_ratio: dict[str, int | float] | None`
- **难度曲线**（`template_difficulty.tsv` 350 行 + `template_value.tsv`）：
  - 按 `f"{difficulty}:{type}"` 分组，内层键为 `str(level)`，值为 `baseAttribute` 解析后的数值字典（仅保留有效战斗属性键如 `1/3/4/5/7/8/201/221/224` 等非默认值或保留精简 `pairs`；确保 `1001:1` Lv 1..110+999、`1001:2` Lv 1..110、`1001:3` Lv 1..110 完整）。
  - 编译期断言校验：`1001:1` Lv 85 `201 == 17214`、Lv 100 `201 == 20000` & `3 == 1000`；`1001:2` Lv 100 `201 == 14000`；`1001:3` Lv 20 `1 == 189` & `5 == 1056`。
- **敌人包配置**（`enemy_pack.tsv` 1,271 行）：
  - 实表中有 68 个 `enemyId` 未出现在 `enemy.tsv`（预留/废弃），直接如实编译不做断链报错。
  - 每条保留：`id`, `enemy_id`, `template_id`, `level_pressure_type` (`0/1/2`), `enable_dynamic_toughness` (`bool`), `dynamic_toughness_steps`（`pairs(Nmax)`，即 `{"1": 6000, ..., "10": 60000}`）, `fix_property_skills` (`vector`).
- **敌人词缀表**（`enemy_propertyskill.tsv` 62 行）：
  - 字段 `propertySkillName` / `propertySkillDescribe` 为原生中文明文，直接编译 `id`, `name`, `description`, `element_id`。

### 3. `kibos.json` 技能扩展（实表核对结果）
- 解析每只奇波的：
  - `small_skills`: 解析 `pet.skillList`（格式固定 `slot#skillId#level`，共 180 个唯一技能 ID，其中伴战奇波 `isBattle=1` 覆及 176 个）为 `[{"slot": int, "skill_id": int, "level": int}]`；
  - `break_skills`: 解析 `pet.breakSkillList`（格式固定 `slot#skillId`，共 214 个唯一合击技能 ID）为 `[{"slot": int, "skill_id": int}]`。
- 编译 `kibos["skills"]`：对 `small_skills ∪ break_skills ∪ signature_skills` 全部技能 ID：
  - 读取 `skill.tsv` + `skill.csv` + `skillsub_logic.tsv` + `skill_level.tsv` + `skillsub_ele_value.tsv`；
  - 保留紧凑战斗字段：`name`, `element_code`, `skill_type`, `cool_down_ms`（`int(coolDown)`）, `cool_down_sec`（`float(f32_div(coolDown, 1000))`）, `cool_down_default_ms`, `sp_cost`, `skill_tag`, `pet_skill_logic_tag`, 以及 `levels`（每级保留 `display_multipliers` 与 `parameters`，不重复存大段 `detail` 文案以控制体积与加载速度）。
- 编译 `kibos["skill_unlocks"]`：按 `pet_skill.tsv`（872 行，218 只奇波）分组为 `pet_id -> [{"pet_level": int, "skill_level": int}]`。
- **性能要求**：7 份 JSON 冷启动 `load_registry()` 保持 `< 0.35s`（如 `test_cold_registry_load` 需放宽阈值则以实测为据，优先保持精简让冷加载 `< 0.25s`）。

---

## Step P2-2：补充 Phase 2 战斗契约模型（`engine/models.py`）

在 `engine/models.py` 末尾追加干净、最小化的 Phase 2 契约（全部继承 `Model` 即 `extra="forbid"`），**不修改现有 Phase 0/1 模型字段名**：

1. **枚举与字面量**：
   - `Camp = Literal["player", "enemy"]`
   - `DamageTrack = Literal["normal", "overlimit", "true"]`
   - `CritMode = Literal["expected", "crit", "non_crit", "random"]`
   - `PoiseStatus = Literal["NORMAL", "STAGE1_COMBO", "CRITICAL_EXECUTE", "BROKEN"]`
2. **第三阶实时属性容器 `Stage3Stats(PanelStats)`**：
   - 继承 `PanelStats`（`atk, def_, max_hp, mastery, break_value, cri, cri_dmg, mastery_cr, sp_get_up, break_eff, dmg_up, dmg_down, heal_up, def_pen_pct, skill_cd_down, elem_dmg_up, elem_dmg_down, other`）
   - 补齐战斗专用通道：
     - `def_pen_flat: Float32 = 0`（attr 107）
     - `cri_def: Float32 = 0`（attr 102，抗暴率，上限 0.95）
     - `cri_dmg_down: Float32 = 0`（attr 101，受暴伤减免，上限 0.95）
     - `suffer_heal_up: Float32 = 0`（attr 24，受治疗加成，下限 -1.0）
     - `restraint_bonus: Float32 = 0`（attr 232，攻方克制伤倍率，允许负值）
     - `be_restraint_bonus: Float32 = 0`（attr 233，受击被克制伤倍率，允许负值）
     - `break_dmg_up: Float32 = 0`（attr 221，基础破韧易伤加成；敌人默认 `0.50`）
     - `break_direct_dmg_up: Float32 = 0`（attr 234，非超限破韧易伤加成；默认 `0.0`）
     - `poise_taken_mult: Float32 = 1`（attr 202，敌方通用架势吸收/被破坏效率）
     - `elem_poise_taken_mult: dict[Element, Float32]`（attr 205..214，敌方属性架势吸收，缺省 `1.0`）
     - `shield_strength: Float32 = 0`（attr 124）
     - `lifesteal: Float32 = 0`（attr 31）
     - `reflect: Float32 = 0`（attr 32）
3. **战斗单位/敌人与命中输入模型**：
   - `EnemyBuildConfig(Model)`：`enemy_id: IdOrName | None = None`, `level: int = Field(default=100, ge=1, le=110)`, `difficulty_group: int = 1001`, `enemy_type: Literal[1, 2, 3] = 1`, `pack_id: int | None = None`, `stage_atk_mult: Float32 = 1`, `stage_hp_mult: Float32 = 1`, `stage_poise_mult: Float32 = 1`, `coop_players: Literal[1, 2, 3] = 1`, `coop_tier: Literal["main", "sub1", "sub2"] = "main"`, `def_ratio_override: Float32 | None = None`, `elements_override: list[Element] | None = None`, `cancel_level_pressure: bool = False`, `enable_dynamic_toughness: bool | None = None`。
   - `EnemyState(Model)`：编译后的静态+运行时基准（`enemy_id`, `name`, `enemy_type`, `level`, `elements`, `stats: Stage3Stats`, `max_hp: int`, `hp_bars: list[int]`, `has_poise: bool`, `base_max_poise: Float32`, `max_poise: Float32`, `current_poise: Float32`, `break_count: int = 0`, `is_broken: bool = False`, `break_duration_sec: Float32`, `recovery_delay_sec: Float32`, `recovery_rate: Float32`, `stage1_combo_ratio: Float32 | None`, `critical_break_ratio: Float32`, `wdm_min: Float32 = -1`, `wdm_max: Float32 = -1`, `level_pressure_enabled: bool = True`, `enable_dynamic_toughness: bool = False`, `dynamic_toughness_steps: dict[int, Float32]`）。
   - `CombatantState(Model)`：通用战斗参与者视图（`level: int`, `camp: Camp`, `elements: list[Element]`, `stats: Stage3Stats`, `is_broken: bool = False`, `level_pressure_enabled: bool = True`, `wdm_min: Float32 = -1`, `wdm_max: Float32 = -1`），并可从 `EnemyState` 一键转换。
   - `DamageSpec(Model)`：单次命中规格（`track: DamageTrack = "normal"`, `element: Element = Element.NONE`, `scaling_stat: Literal["atk", "def_", "max_hp", "mastery"] = "atk"`, `skill_mult: Float32 = 1`, `base_mult_scale: Float32 = 1`（用于如夏儿 2 阶定弦对基础倍率乘算）, `base_override: Float32 | None = None`（用于直接给定基础伤害/真伤当量或联机基数）, `elem_weight: Float32 = 1`, `part_mult: Float32 = 1`, `conflict_mult: Float32 = 1`, `special_mult: Float32 = 1`, `skip_special_mult: bool = False`, `crit_mode: CritMode = "expected"`, `rng_int: int | None = None`, `cancel_level_pressure: bool = False`, `tags: tuple[str, ...] = ()`）。
4. **结算结果模型**：
   - `DamageBreakdown(Model)`：保存 `track`, `base_damage`, `conflict_mult`, `k_lv`, `effective_def`, `def_mult`, `elem_mult`, `general_mult`, `mastery_mult`, `part_mult`, `eff_crit_rate`, `eff_crit_dmg`, `crit_mult`, `is_crit`, `level_pressure`, `restraint_raw`, `restraint_mult`, `mid_floored`, `special_mult`, `break_base_mult`, `break_direct_mult`, `raw_float: Float32`, `damage: int`。
   - `ShieldHpResult(Model)`：`incoming_damage`, `shield_absorbed`, `hp_loss`, `shield_after`, `hp_after`, `output_damage`（非致死/木桩免死截断前输出伤，供吸血/反伤使用）, `non_lethal_triggered: bool`。
   - `HealResult(Model)`：`base_heal`, `heal_mult`, `raw_float: Float32`, `heal_amount: int`, `effective_heal: int | None`, `overflow_heal: int | None`。
   - `PoiseResult(Model)`：`track: Literal["skill", "counter"]`, `skipped: bool`, `skip_reason: str | None`, `raw_float: Float32`, `poise_damage: int`, `level_pressure: Float32`。
   - `CoopLinkStrikeResult(Model)`：`mode: Literal["2p", "3p"]`, `light_hit_damage: int`, `light_hit_count: int`, `finisher_damage: int`, `total_damage: int`, `hero_energy_gain: Float32`, `kibo_energy_gain: Float32`, `hits: list[DamageBreakdown]`。

---

## Step P2-3：实现第三阶实时属性求值与属性转化（`engine/core_calc.py` §1）

### 1. 标签匹配与通道路由规则（直接对齐 Phase 1 全部 `sources/*.yaml`）
- 元素标签集合：`ELEM_TAG_MAP = {"none": 0, "fire": 1, "wind": 2, "earth": 3, "wood": 4, "ice": 5, "water": 6, "thunder": 7, "light": 8, "dark": 9}`。
- 两轴匹配函数 `tags_match(buff_tags, active_tags)`：
  - `buff_tags` 为空 → 恒匹配；
  - 将 `buff_tags` 分为「元素标签组」与「动作/分类标签组」：
    - 同组内 **OR**（如 `tags=[a, z]` 匹配 `a` 或 `z`；`tags=[e, r]` 匹配 `e` 或 `r`）；
    - 跨组 **AND**（如 `global_rules.yaml` 的 `tags=[a, wind]` 须同时匹配动作 `a` 与元素 `wind`）。
- 通道规范化（对接 `BuffSpec.stat_channel` + `Stage2Modifiers.tagged_modifiers`）：
  - 基础/比例通道直映 `Stage3Stats` 字段（`atk`, `def_`, `max_hp`, `mastery`, `break_value`, `cri`, `cri_dmg`, `mastery_cr`, `dmg_up`, `dmg_down`, `heal_up`, `suffer_heal_up`, `def_pen_flat`, `def_pen_pct`, `break_eff`, `restraint_bonus`, `be_restraint_bonus`, `break_dmg_up`, `break_direct_dmg_up`, `poise_taken_mult` / `poise_damage_taken`, `sp_get_up`, `skill_cd_down`）；
  - `elem_dmg_up:N` / `elem_dmg_down:N`（来自 `CustomModifier`）路由到对应 `Element(N)`；
  - `elem_dmg_up` / `elem_dmg_down` 带元素标签时路由到标签对应元素，不带元素标签或 `all_elem_dmg_up` / `all_elem_dmg_down` 时写入全部 10 通道（`Element(0..9)`）；
  - `Stage2Modifiers.tagged_modifiers`（如装备 1014 贯击 `a/z`、1015 强袭 `e/r` 的 `attr_id=21`）在求值第三阶时按 `tags_match` 并入对应第三阶加算槽（同标签只取命中一次，不重复按标签个数叠加！例如 `tags=[a, z]` 且 `active_tags={"a", "z"}` 只计一次）。

### 2. 属性转化纯函数 `eval_conversion(spec: ConversionSpec, source_stage2_live: PanelStats) -> BuffSpec`
- **绝对锁定二阶**：只读取 `source_stage2_live`（绝不读 `Stage3Stats`，且不截断 `max_hp` 小数尾数）：
  ```python
  src = getattr(source_stage2_live, spec.source_stat)
  val = f32_add(spec.base_offset, f32_mul(src, spec.slope))
  if spec.cap is not None:
      val = min(val, f32(spec.cap))
  ```
- 输出可直接并入目标 `Stage3ModifierPool` 的 `BuffSpec`（保留 `spec.target_stage` 与 `spec.target_stat`）。
- 覆盖 PDF 算例五 A（璐璐卡二阶生命 `15966.094727` × `0.00000625` + `0.10` = `+19.978809%` 暴率，战内 +20% 血不重算）与算例五 B（浮蝶二阶超限 `1490.8330` × `0.000126` + `0.021` = `+20.884496%` 战内超限% 注入西芙莉雅）。

### 3. 第三阶求值主函数 `eval_stage3(...) -> Stage3Stats`
- 输入：`stage2_live: PanelStats`, `pool: Stage3ModifierPool | None = None`, `buffs: Sequence[BuffSpec] = ()`, `stage2_tagged: dict[str, dict[int, Float32]] | None = None`, `active_tags: Collection[str] = ()`, `is_snapshot: bool = False`, `registry=None`。
- 精确公式（逐通道 `f32`）：
  - 若存在 `pool.overrides[stat]` → 直接取 `f32(override)`；
  - 否则：`((stage2 + battle_base_delta) * (1 + battle_pct) + battle_flat)`；
  - 对 `elem_dmg_up[e]`、`elem_dmg_down[e]` 及常规数值/比例属性，按 `core_dict["battle_info"]` 的 `useMinimumValue / minimumValue / useMaximumValue / maximumValue`（`isRatio == 1` 时除以 `10000`）执行表驱动钳位：
    - `atk(1), def_(3), mastery(229), break_value(230), cri(7), cri_dmg(8), mastery_cr(231), def_pen_pct(29), sp_get_up(105)`: `>= 0`
    - `dmg_up(21), heal_up(23), suffer_heal_up(24), elem_dmg_up(51..60)`: `>= -1.0`
    - `dmg_down(22), elem_dmg_down(61..70)`: `[-1.0, +0.95]`
    - `cri_def(102), cri_dmg_down(101)`: `<= +0.95`
    - `max_hp(5)`: 无上下限钳位；当 `not is_snapshot` 时执行 `f32(trunc_zero(val))`！
- 提供 `MARK_EFFECTS`（9 系印记每层 `BuffSpec` 工厂）与 `OVERLIMIT_SECONDARY`（9 系超限次生效果规格表，含火 6 跳灼烧、水 -0.5%/层防、冰 0.5s/层冻结、风 0.3/层回能、木 +0.6%/层超限%、地 +0.2%/层受削韧、雷 +0.3%/层百穿、光 30%/层真伤、暗 -0.4%/层全抗）。

---

## Step P2-4：实现三轨伤害分流、护盾/治疗/吸血/反伤与联机星决联击（`engine/core_calc.py` §2）

### 1. 公共乘区算子（全 `f32`）
- `calc_defense_mult(attacker_lv, defender_def, def_pen_flat, def_pen_pct)`：
  - $K_{\text{Lv}} = 500 + 5 \times \text{Lv}_{\text{攻}}$；
  - $\text{DEF}_{\text{eff}} = \max(0, (\text{DEF}_{\text{敌}} - \text{固穿}) \times (1 - \text{百穿}))$（严格**先固穿后百穿**）；
  - $M_{\text{防}} = K_{\text{Lv}} / (K_{\text{Lv}} + \text{DEF}_{\text{eff}})$。
- `calc_elem_mult(elem_up, elem_down, weight=1.0)`：$\max(0, 1 + w \cdot \text{up} - w \cdot \text{down})$。
- `calc_general_mult(dmg_up, dmg_down)`：$\max(0, 1 + \text{up} - \text{down})$。
- `calc_normal_mastery_mult(mastery)`：$1 + \text{mastery} / 4000$（无下限）。
- `calc_overlimit_mastery_mult(mastery)`：$\max(1.0, 1 + \text{mastery} / 100)$。
- `calc_crit_mult(cri, cri_dmg, cri_def, cri_dmg_down, mode, rng_int=None)`：
  - $\text{CR}_{\text{eff}} = \text{clamp}(\text{cri} - \text{cri\_def}, 0, 1)$，$\text{CD}_{\text{eff}} = \max(1.0, \text{cri\_dmg} - \text{cri\_dmg\_down})$；
  - `expected`: $1 + \text{CR}_{\text{eff}} \times (\text{CD}_{\text{eff}} - 1)$；`crit`: $\text{CD}_{\text{eff}}$；`non_crit`: $1.0$；`random`: 万分比整型判定 `bankers_round((cri - cri_def) * 10000) > rng_int`（`0 <= rng_int < 10000`）。
- `calc_overlimit_crit_mult(mastery_cr, mode, rng_int=None)`：固定 `2.0x`；`expected`: $1 + \text{clamp}(\text{mastery\_cr}, 0, 1)$；`crit`: $2.0$；`non_crit`: $1.0$；`random`: 万分比整型判定。
- `calc_level_pressure(...)`：四重门控全满足且 $1 \le \Delta\text{Lv} \le 110$ 时查 `core_dict["level_pressure"][str(delta)]`（`f32(0.96^ΔLv)`），否则 `1.0`。
- `calc_restraint_mult(...)`：
  - `enemy -> player` 或 `atk_elem == NONE` → `(0.0, 1.0)`；
  - 遍历 `defender.elements` 逐项累加 `bp_to_f32(core_dict["elements"][atk]["restraint"][defn])`；
  - $c > 0$: $1 + c + \text{atk\_restraint\_bonus} + \text{def\_be\_restraint\_bonus}$（纯加算，不提前钳位）；$c == 0$: $1.0$；$c < 0$: $1 + c$。

### 2. 三条独立伤害轨道
- **轨道一 `calc_normal_damage(attacker, defender, spec, registry=None) -> DamageBreakdown`**：
  - `base = spec.base_override`（若提供）否则 `scaling_stat * (skill_mult * base_mult_scale)`；
  - 精确链式累乘顺序：`max(1.0, base) * conflict * def_mult * elem_mult * general_mult * normal_mastery * part_mult * crit_mult * level_pressure * restraint_mult` → 中段兜底 `max(1.0, acc)` → `* special_mult * break_base_mult * break_direct_mult` → `bankers_round`。
  - 未破韧时 `break_base_mult = break_direct_mult = 1.0`；破韧时分别为 `1 + defender.stats.break_dmg_up` 与 `1 + defender.stats.break_direct_dmg_up`。
- **轨道二 `calc_overlimit_damage(attacker, defender, spec, registry=None) -> DamageBreakdown`**：
  - 精确链式累乘顺序：`max(1.0, base) * conflict * def_mult * overlimit_crit_mult * elem_mult * general_mult * overlimit_mastery * level_pressure * restraint_mult` → 中段兜底 `max(1.0, acc)` → `* special_mult * break_base_mult` → `bankers_round`。
  - 显式跳过：`part_mult = 1.0`、常规双暴、`break_direct_mult = 1.0`（保留 `break_base_mult`！）。
  - 提供便捷封装 `calc_overlimit_burst(...)`（主爆发 `marks * 0.40 * atk`，标签 `(overlimit, elem)`）、`calc_fire_overlimit_burn_tick(...)`（单跳 `marks * 0.10 * atk`，标签 `(dot, fire)` 缺 `overlimit`）、`calc_light_mark_periodic(...)`（`marks * 0.01 * atk`，标签 `(normal, light)` 缺 `overlimit`）与 `calc_light_overlimit_true_followup(...)`（`marks * 0.30 * atk` 走轨三，无 `light`/`overlimit` 标签）。
- **轨道三 `calc_true_damage(attacker, defender, spec, registry=None) -> DamageBreakdown`**：
  - 精确链式累乘顺序：`max(1.0, base) * conflict * part_mult * normal_mastery * special_mult * break_base_mult * break_direct_mult` → `bankers_round`。
  - 绕过：防御、属伤、通伤、暴击、等级压制、属性克制（全记 `1.0`）。
- 统一入口 `settle_damage(attacker, defender, spec, registry=None) -> DamageBreakdown` 按 `spec.track` 分发。

### 3. 辅助结算通道
- `apply_shield_and_hp(damage, current_hp, current_shield, *, non_lethal=False, pure_shield_break=False) -> ShieldHpResult`（常规与真伤统一先扣护盾再扣血；`non_lethal=True` 时保底留 1 血；`pure_shield_break=True` 时 `trunc_zero` 纯扣盾 0 扣血）。
- `calc_heal(...) -> HealResult`（`bankers_round(max(1.0, base_heal) * (1.0 if force_system_heal else 1 + heal_up + suffer_heal_up) * special_mult)`，支持满血锁 `math.ceil(max_hp * hp_lock_ratio)`）。
- `calc_lifesteal(output_damage, lifesteal_rate) -> int` 与 `calc_reflect(output_damage, reflect_rate, attacker_dmg_down) -> int`（末端 `trunc_zero`）。
- `calc_coop_link_strike(accumulated_damage, mode, attacker, defender, *, crit_mode="crit", cancel_level_pressure=True, registry=None) -> CoopLinkStrikeResult`：
  - `2p`「裂界轰鸣」：9 段轻击 `A=0.25, B=0.1111` + 1 段终结 `A=0.25, B=1.0`，全段火属性常规伤害，每段回能 `0.5799 / 2.2799`；
  - `3p`「星辉裁决」：8 段轻击 `A=0.3333, B=0.125` + 1 段终结 `A=0.3333, B=1.0`，全段火属性常规伤害，每段回能 `0.5799 / 2.2799`。

---

## Step P2-5：实现双轨削韧、动态韧性与敌人构建模型（`engine/core_calc.py` §3）

### 1. 双轨削韧管线
- **轨 A `calc_skill_poise_damage(...) -> PoiseResult`**：
  - 跳过条件：`defender.is_broken`、`conflict_mult < 1.0` 或 `damage_track == "true"` → 返回 `skipped=True, poise_damage=0`。
  - 否则：`raw = (skill_poise_mult * attacker.stats.break_value) * (1 + skill_break_eff) * enemy_general_poise_taken * enemy_elem_poise_taken * level_pressure`；
  - 若 `wdm_min > 0` / `wdm_max > 0` 按上下限钳位，末端 `bankers_round`。
- **轨 B `calc_counter_poise_damage(...) -> PoiseResult`**：
  - `base = max(target_max_poise * parry_ratio, 1.0)`（`parry_ratio`: 法兰塔/姬瑟贝露/诺诺 `0.10`，其余含阿比 `0.07`，可直接从 `heroes.json` 元数据读取）；
  - `raw = counter_mult * base * enemy_general_poise_taken * enemy_none_elem_poise_taken`（**无条件豁免等级压制**、不读破韧值/效率/克制）；
  - 可选上下限钳位，末端 `bankers_round`。
- **动态韧性与合击阈值**：
  - `calc_dynamic_max_poise(base_max_poise, break_count, *, enable_dynamic_toughness=False, steps=None) -> Float32`（默认每破 `+60%`，上限 10 次 `+600%`）。
  - `classify_poise_status(current_poise, max_poise, *, is_broken=False, stage1_ratio=0.70, critical_ratio=0.275) -> PoiseStatus`。

### 2. 敌人构建与多段血条模型
- `split_hp_bars(total_hp: int, weights: Sequence[int]) -> list[int]`：
  - 若 `weights` 为空或长度为 1，返回 `[total_hp]`；
  - 前 $n-1$ 段：`(total_hp * w_i) // sum(weights)`；末段：`total_hp - sum(前 n-1 段)`（余量全部由末段吸纳，总和精确等于 `total_hp`）。
- `build_enemy(config: EnemyBuildConfig, registry=None) -> EnemyState`：
  - **指定敌人 ID/名称**：从 `registry["enemies"]` 读取物种比率与对应 `(difficulty_group, enemy_type, level)` 曲线，按 `math.floor(f32_mul(curve[attr], bp_to_f32(ratio[attr])))` 计算实战攻/防/血/架势上限；若有 `pack_id` 则应用 `level_pressure_type` 与 `enable_dynamic_toughness` / `dynamic_toughness_steps`；
  - **标准木桩预设**（`enemy_id is None`）：直接按 `(difficulty_group, enemy_type, level)` 曲线构建（Lv 100 首领默认 DEF `1000`、架势 `20000`、破韧 11s、破韧基础易伤 `0.50`、恢复延迟 `60s`、恢复速率 `10%/s`、一阶合击 `70%`、濒危 `27.5%`；可通过 `def_ratio_override=1.15` 切至 `1150` 防众数档）；
  - **关卡倍率与联机缩放**（PDF §7.7.2）：对 `atk / max_hp / poise` 应用 `floor(val * stage_mult)` 与联机倍率（2P 主力 `1.20/2.56/1.20`，次级 `1.10/2.40/1.10` / `1.00/2.24/1.00`；3P 主力 `1.30/3.96/1.40`，次级 `1.15/3.60/1.30` / `1.00/3.24/1.20`；防御力不随联机人数缩放）；
  - 自动调用 `split_hp_bars` 生成多血条数组。

---

## Step P2-6：全 16 组 PDF 黄金算例零误差测试与文档同步

- **新建文件**：`tests/test_pdf_golden.py`
- **更新文件**：`tests/test_phase0_phase1.py`、`tests/test_api.py`、`README.md`、`docs/PLAN.md`

### 全 16 组黄金算例硬性验收清单（整数误差必须严格 = 0）

| # | PDF 章节 | 测试链路 | 精确期望值 |
| :---: | :--- | :--- | :--- |
| 1 | PART 01 算例一 | 常规直伤 + 动作标签并入通伤 + 常规精通 + ΔLv=5 | **`9969`** |
| 2 | PART 01 算例二 | 真伤 f32 累乘 + 护盾优先抵扣 + 非致死留 1 血 + 常规 4200 对照 | **`5197`**（护盾 `3000→0`，剩血 **`7803`**；常规剩血 `8800`） |
| 3 | PART 01 算例三 | 跨 10 级攻坚 + 先固穿 150 后百穿 20% + 常规精通 | **`3547`** |
| 4 | PART 01 算例四 | **实走 Phase 1 `han_youyou_pdf_case4.yaml`** → 第三阶 5 层火印记（+诺诺 / +满牵绊） | **`2497.7446`**（+诺诺 **`2863.2681`**；+满牵绊 **`2600.2446`**） |
| 5 | PART 01 算例五 A | **实走 Phase 1 璐璐卡** → `eval_conversion` 二阶生命转暴率 + 战内 +20% 血隔离 | **`+19.978809%`**（总暴率 `24.978809%`，战内血向零截断 **`19159`** 不重算） |
| 6 | PART 01 算例五 B | **实走 Phase 1 浮蝶×西芙莉雅 `build_team`** → `eval_conversion` → `calc_normal_damage` | 第三阶超限 `1437.3165` → 伤害 **`6327`** |
| 7 | PART 01 算例六 | 夏儿投枪三档分支（A `420%` / 隐藏 C `630%` / B `1050%`）× 2 阶定弦 `1.15` + 4 阶通伤 `+10%` | **`12751`** / **`19127`** / **`31878`** |
| 8 | PART 02 算例一 | 5 层火超限·烈焰主爆发（定标 100、会心 2.0×、享基础破韧 1.50×、跳过部位） | **`11449`** |
| 9 | PART 02 算例二 | 火超限 6 跳灼烧（无标签全伤 vs 超限标签隔离）+ 光超限·暴晒真伤追击（含打暗不吃克制） | 无标签 **`1431` / `2862`**；超限标签 **`1301` / `2602`**；光真伤 **`4225`** |
| 10 | PART 02 算例三 | 模板基值超限强度 200 + 5 层木印记 + 5 层木超限期望推演 | 协同前 `3.600×` → 协同后 `3.7026×`（净提升 **`+2.85%`**） |
| 11 | PART 03 算例一 | 同级削韧（Lv100 首领 20,000 槽）：诺诺星鸣技 / 夏儿重击 | **`192`** / **`784`** |
| 12 | PART 03 算例二 | 跨 5 级（ΔLv=5）与跨 20 级（ΔLv=20）削韧压制 + 关卡取消压制豁免 | ΔLv=5 **`157` / `639`**；ΔLv=20 **`85` / `347`**；取消压制恢复 `192 / 784` |
| 13 | PART 03 算例三 | 反制技百分比削韧（7% 档含阿比 vs 10% 档法兰塔/姬瑟贝露/诺诺），无条件豁免等级压制 | Lv85 **`1205` / `1721`**；Lv100 **`1400` / `2000`** |
| 14 | PART 03 算例四 | 联机星决联击 2P「裂界轰鸣」(9+1 段) & 3P「星辉裁决」(8+1 段) 常规火伤全乘区 + 回能 | 2P **`103519`**（`5751×9 + 51760`，回能 `5.7990/22.7990`）；3P **`138014`**（`8626×8 + 69006`，回能 `5.2191/20.5191`） |
| 15 | PART 07 算例一 | **实走 Phase 1 5★ 旷野烈阳五阶 + 双累势 Lv5+5=10** → 第三阶满 10 层 `+12%` 全伤生效 | `+390` 固攻 + 第三阶 `dmg_up == +0.12` |
| 16 | PART 07 算例二 & 三 | **实走 `registry/enemies.json`** 迅狼(300032) vs 水灵仔(300111) + 首领多血条切分闭环 | Lv20 迅狼 **`227 / 911`**、水灵仔 **`111 / 952`**（Lv1 `33 / 16`）；`1,000,000` 按 `2:2:1` → **`[400000, 400000, 200000]`** + 全 30 多血条首领和闭环 |

### 附加关键机制回归测试（同步放入 `test_pdf_golden.py`）
- 阵营非对称门控：怪物打玩家时属性克制强制 `1.0` 且等级压制强制 `1.0`；
- 双元素克制累加（`+0.50` / `0.00` / `-0.50`）与顺克负向克制倍率（如 `1 + 0.25 - 0.15 = 1.10`）；
- 折光表皮（光标签战内超限% `+22%`，光常规与光周期有效，光超限真伤无光标签无效）与愉快（破韧战内超限% `+100%`）；
- 破韧态双项易伤验证：常规与真伤吃 `1.50 × 1.60 = 2.40×`（满 6 层乘胜追击），超限仅吃 `1.50×`；
- 治疗量（常规 / 系统强制回血跳过加成 / 满血锁向上取整）、纯削盾、吸血、反伤、动态韧性 `+60%/次` 上限 10 次。

### 最终验收命令
```powershell
python cli.py build-registry
pytest tests/ -v
```
全部测试（含既有 112 项与新增 Phase 2 测试）须 **100% 全绿**。
