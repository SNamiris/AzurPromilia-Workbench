# Phase 0 & Phase 1 小步骤实施子计划（公共底座 + 四大养成配置器与面板汇总闭环）

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> **所属课题**：[总实施方案 PLAN.md](PLAN.md) ｜ [前端设计与实施子计划](PLAN_FRONTEND.md)  
> **当前状态**：✅ **全部完成**（含后续接入的全局增益系统、实机源脉二阶绿字与奇波白字生命取整勘误、以及旧兼容字段清理；当前注册表 Schema `2.0.0`，共 6 张 JSON，112 项单测全通过）  
> **工作目录**：工作台仓库（全部新建代码、源码配置、编译产物与测试均严格落在本子目录内）  
> **上游权威数据基线（只读）**：
> - `tables_lua/*.tsv`（635 张按 Lua `indexMap` 精确配对的权威数值表，**严禁读取 `tables_all/`**）
> - `tables_csv/*.csv`（358 张中文语言表，UTF-8/UTF-8-BOM）
> - 机制与黄金算例核对基线：《蓝原数据机制导论.pdf》（v2.16，PART 01 §1.1/§1.11、PART 07 §7.2~§7.8；奇波源脉位阶与奇波白字生命取整已按 `GameAssembly.dll` 与 `petState.lua` 实机核正）
> **运行环境**：Python 3.10（已预装 `numpy`、`pydantic` v2、`pyyaml`、`pytest`、`jsonschema`）

---

## 0. 执行硬性边界与实测踩坑提示（开工必读）

1. **目录写边界**仅在工作台目录内创建和修改文件。
2. **TSV 与 CSV 解析规范**：
   - `tables_lua/*.tsv` 前 2 行为 `# ` 注释（第 1 行为表元信息，第 2 行为列中文说明），**第 3 行为制表符分隔列名**，第 4 行起为数据行。
   - `tables_csv/*.csv` 须以 `utf-8-sig` 打开，列固定为 `id,vstring_key,text`；TSV 中的大整数文本句柄（如 `433804581798144`）按字符串查对应表名 `.csv` 的 `id` 列还原中文。
   - **有符号 int32 还原坑点**：部分表中的负数以无符号 32 位整数落盘（例如 `battle_info.tsv` 的 `minimumValue = 4294957296` 实为 `-10000`；`pet_dna.tsv` 负面因子 `gradeScore = 4294967254 / 4294967270` 实为 `-42 / -26`；`4294967295` 实为 `-1`）。解析有符号整型字段时统一执行 `x - 2**32 if x >= 2**31 else x`。
3. **关键表关联实测确认（避免走弯路）**：
   - **`battle_info.tsv` 的 `attrGroup` 明确划分位阶**：`1|1 -> 1(ATK)`、`1|2 -> 1001(PER_ATK)`、`1|3 -> 2001(EXTRA_ATK)`；防御为 `3 / 1003 / 2003`；生命为 `5 / 1005 / 2005`；超限强度为 `229 / 1229 / 2229`；其余直出：`7(CRI)`、`8(CRI_DMG)`、`21(SHOOT_DMGUP)`、`22(SUFFER_DMGDOWN)`、`23(SHOOT_HEALUP)`、`51..60(无/火/风/地/木/冰/水/雷/光/暗属伤)`、`61..70(对应属抗)`、`105(SPGETUP)`、`222(架势破坏效率)`、`230(BREAK_VALUE)`、`231(MASTERY_INC)`。万分比口径字段按 `isRatio == 1` 识别（除以 `10000`）。
   - **角色成长表关联**：`template_hero.tsv`（`level=1..100`）的 `baseAttribute` 列指向 `template_value.tsv` 的 ID（注意：Lv 100 为 `1006095`，而非 `1001100`）；单角色物种系数直接查 `template_value.tsv[str(hero_id)]`（万分比 `/10000`）。
   - **23 名可操作角色 ID 清单**：以 `hero_grade.tsv` 全部 23 个 `heroId` 为权威集合（含 `199001` / `199002` 星临者无好感条目；排除 `104001` 源千代等未进 `hero_grade` 的预留角色）。
   - **奇波成长表关联**：常规伴战 Lv 1~100 曲线位于 `template_value.tsv` 的 **`5001001..5001100`**（Lv 100 `5001100`：`1#550|3#194|5#9039|229#412|230#160`），奇波对决曲线位于 `5002001..5002100`；单奇波物种比率查 `template_value.tsv[str(pet_id)]`（如迅狼 `500001`：`1#13040|3#4536|5#5496|7#3919|8#15000|229#5578|230#10000`）。
   - **奇波源脉 `pet_starsoul.tsv` 关联**：按 `pet.starsoulId == templateId` 查询，`group` 为 `1..6` 阶，每个节点的 `attrSumParam` 与 `skillSumParam` 已预累计至当前节点；其中攻/防/血使用 `2001/2003/2005`，破韧/超限使用 `230/229`，暴率/超限会心使用 `7/231`。
   - **奇波因子 `pet_dna.tsv` 分轨**：`talentDnaType == 1` 为先天因子（共 96 条，仅允许 1 号槽），`talentDnaType == 2` 为自由因子（共 138 条，仅允许 2~8 号槽）；通过 `evoDnaId` 与中文基名归并 `family_root_id` 供规则表复用；装配防重仅针对完全相同的因子（`dna_id`），不同稀有度/后缀的同类因子可同时存在。
   - **灵子 `soulessence_grade.tsv` 阶数索引坑点**：表中 `grade` 为 **`0..4`**（分别对应 `skillLv = 1..5`，即业务上的 1~5 阶），配置器外部入参用 `1..5` 阶时内部须映射 `table_grade = grade - 1`；`soulessence_value.tsv` 的键为 `attribute * 1000 + level`，每行包含 `1(ATK)、3(DEF)、5(MAXHP)` 三项第一阶主属性外加第 4 项第二阶副词条（`7/8/230/1001/1003/1005/2229` 之一）。
   - **装备 `accessory.tsv` 与 `accessory_main.tsv`**：`mainAttr` 指向主属性 `groupId`，`elementAttr`（非 0 时）指向自带元素增伤 `groupId`，二者均按 `(groupId, level)` 在 `accessory_main.tsv` 查基准值并统一乘五阶品级倍率后**向零截断**。
4. **范围控制**：本子计划**不实现** `core_calc.py`（Phase 2）与 `rotation.py`（Phase 3），但 `engine/models.py` 必须把 Phase 2/3 消费的三阶属性桶与 `BuffSpec / ConversionSpec / TriggerSpec` 契约一次性设计稳妥，确保后续零重构。

---

## Phase 0：公共底座与双源编译框架（Step P0-1 ~ P0-5）

### Step P0-1：建立包结构与单精度数值算子 `engine/precision.py`
- **交付文件**：
  - `__init__.py`
  - `engine/__init__.py`
  - `data_loader/__init__.py`
  - `engine/precision.py`
- **功能细则**：
  1. `f32(x) -> np.float32`：统一单精度转换；提供链式算子 `f32_add / f32_sub / f32_mul / f32_div / f32_clamp`。
  2. `bankers_round(x) -> int`：严格执行 IEEE-754 单精度**四舍六入五成双**（先转 `np.float32`，再用精确十进制或 `np.rint` 保证 `.5` 向最近偶数舍入：`2.5 -> 2`、`3.5 -> 4`、`-2.5 -> -2`、`-3.5 -> -4`）。
  3. `trunc_zero(x) -> int`：严格执行单精度**向零截断**（`int(np.trunc(np.float32(x)))`）。
  4. `lua_round(x) -> int`：精确复现客户端 `src/core/mathExr.lua` 的 `math.round(v) = math.floor(v + 0.5)`，用于奇波 UI 白字生命上限拆解。
  5. `bp_to_f32(bp: int | float) -> np.float32`：万分比转单精度比例 `f32(bp) / f32(10000.0)`。
  6. `to_i32(raw: int) -> int`：将表内可能以 `uint32` 存储的负整数还原为有符号 `int32`。
- **验收**：对 `2.5 / 3.5 / 635.0322 / 2904.84 / 2436.824 / 15966.094727 / 7882.6177` 等边界点单测 100% 通过。

### Step P0-2：定义三阶属性与战内触发统一契约 `engine/models.py`
- **交付文件**：`engine/models.py`
- **功能细则（基于 Pydantic v2）**：
  1. **属性通道与元素/职业枚举**：`Element`（0 无 ~ 9 暗）、`Profession`（1 爆发 / 2 破坏 / 3 猛攻 / 4 增幅 / 5 赋予）、`EquipSlot`（1 武器 / 2 上衣 / 3 下装 / 4 耳环 / 5 戒指）。
  2. **三阶属性容器**：
     - `Stage1Bucket`：保留精确 `float32` 数值的 `atk / def_ / max_hp / mastery / break_value` 及原生面板项 `cri / cri_dmg / mastery_cr / sp_get_up / break_eff / dmg_up / dmg_down / heal_up / elem_dmg_up / elem_dmg_down`；同时支持追踪**「底层算第一阶、UI 归绿字」的定弦 3/5 阶白字明细**（`grade_stage1_flat`），保证 UI 拆分精准复现 PDF §7.2.3。
     - `Stage2Modifiers`：显式区分 `out_pct`（`per_atk / per_def / per_max_hp / per_mastery`，万分比或比例）与 `out_flat`（`extra_atk / extra_def / extra_max_hp / extra_mastery` + 直接面板加算项 `cri / cri_dmg / mastery_cr / break_value / elem_dmg_up / dmg_up / ...`），支持来源审计列表（`ContributionItem`）。
     - `PanelDisplay` 与 `Stage2Panel`：同时保存：
       - `live`（完整 `float32` 尾数，含 `max_hp` 尾数供二阶属性转化读取）；
       - `ui_total` / `ui_white` / `ui_green`（生命向下/向零截断，其余银行家舍入；定弦 3/5 阶固值计入 `ui_green`）。
     - `Stage3ModifierPool`（为 Phase 2 预留的完整结构）：`battle_base_delta`、`battle_pct`、`battle_flat`、`tagged_modifiers`、`overrides`。
  3. **跨阶段零返工战内触发契约**（Phase 1 生成、Phase 2/3 直接消费）：
     - `BuffSpec`：`id / name / source / target_scope ("self"|"partner"|"team"|"enemy"|"elem_allies") / stat_channel / stage ("stage3_base"|"stage3_pct"|"stage3_flat"|"special") / value / tags / duration_sec / max_stacks / stack_rule ("refresh"|"stack"|"unique_team_source") / team_unique_key / notes`
     - `ConversionSpec`：`id / name / source / source_owner ("self"|"kibo"|"target_ally") / source_stat / source_stage ("stage2_live") / base_offset / slope / cap / target_owner / target_stat / target_stage / condition / notes`
     - `TriggerSpec`：`id / name / source / event ("always_in_combat"|"on_enter"|"on_exit"|"on_cast"|"on_hit"|"on_crit"|"on_consume_mark"|"on_overlimit"|"on_break"|"on_heal") / condition / effects (list[BuffSpec | ConversionSpec]) / active / notes`
  4. **配置输入与聚合输出模型**：
     - 输入：`HeroBuildConfig`、`EquipPieceConfig`、`EquipLoadoutConfig`、`SoulessenceBuildConfig`、`KiboBuildConfig`、`PartySlotConfig`、`TeamBuildConfig`。
     - 输出：`HeroStaticResult`、`EquipStaticResult`、`SoulessenceStaticResult`、`KiboStaticResult`、`UnitBuildSnapshot`、`TeamStaticSnapshot`、`FactorComparisonReport`。

### Step P0-3：编写人工维护 YAML 源码层 `sources/*.yaml`
- **交付文件**：
  - `sources/heroes_meta.yaml`
  - `sources/equips_rules.yaml`
  - `sources/soulessence_rules.yaml`
  - `sources/kibo_rules.yaml`
  - `sources/global_rules.yaml`（家园 10 图腾、215 奇波图鉴与 26 深渊词条规则）
- **功能细则**：
  1. **`heroes_meta.yaml`（补齐缺失 `hero.tsv`，全 23 名可操作角色）**：
     - 完整列出 `hero_grade.tsv` 中的全 23 名角色，每条含 `hero_id / name / rarity / profession_id / elements / break_base / parry_ratio / star_gift_template / has_favorability`。
     - 严格核对来源：
       - `hero_id ↔ name` 从 `hero_favorability_info.tsv + hero_favorability_info.csv` 及 `hero.csv` / `hero_grade.csv` 交叉校验（`199001` / `199002` 为星临者女/男，`has_favorability: false`）；
       - `break_base` 直接对齐 `template_value.tsv[hero_id]` 中 `230` 字段（`77000->770`、`56000->560`、`37500->375`）；
       - `parry_ratio`：法兰塔(`111001`) / 姬瑟贝露(`112001`) / 诺诺(`199003`) = `0.10`，其余含阿比(`107003`) = `0.07`；
       - `star_gift_template`：精确对齐 PDF §7.2.2 七套模板与 `talent_rank.tsv + talent_rune.tsv` 实算总和；
       - `profession_id`：对照角色定位与专属灵子/PDF/技能表核对（破坏 4 人：阿比、法兰塔、姬瑟贝露、诺诺 = `2`；其余角色按真实职业 `1 爆发 / 3 猛攻 / 4 增幅 / 5 赋予` 核实，可结合 `soulessence.tsv` 专属灵子图标中的 `hero_id` 与 `validProfession` 交叉验算！提示：`soulessence.tsv` 的 `icon` 路径如 `tex_icon_soulessences_101007_011.png` 就内嵌了角色 ID 和对应 `validProfession`！）。
  2. **`equips_rules.yaml`**：
     - 覆盖全部 **23 条装备技能词条**（按 `skillEntryId` 索引，区分 4 条 Lv10+ 质变、14 条纯数值含 `贯击·增伤` / `强袭·增伤` 标签、5 条低门槛触发词条），提供 `TriggerSpec` 结构化定义；
     - 覆盖全部 **10 套装备套装**（`setId = 7..16`），编码 2pc 静态属性映射（对接 `skill_level.csv` / `skillsub_attrup.tsv`）与 4pc 精确 `TriggerSpec`（含团队唯一 Buff 去重键 `team_unique_key`）。
  3. **`soulessence_rules.yaml`**：
     - 覆盖核心 5★ 灵子（含 `夜栖鸮语 10241`、`热火朝天 10196`、`林间舞会 10240`、`猛攻对决 10239`、`羽夜的思念 10071`、`一梦千约 10083`、`碧水激浪 10237`、`破坏大王 10238` 及其他 5★ 灵子）的 1~5 阶被动结构化 `TriggerSpec` / 静态词条映射，引用 `skillsub_ele_value.tsv` 自动取各阶数值。
  4. **`kibo_rules.yaml`**：
     - 梳理 234 条奇波因子的分类规则（程序先从 `pet_dna.tsv + skill_level.csv + skillsub_attrup.tsv + skillsub_ele_value.tsv` 自动抽取基础属性与描述），并在 `kibo_rules.yaml` 中显式编码高频战斗因子（含自身二阶 `%`/固值因子如攻%/超限固值、以及团队/搭档三阶辅助因子如【开朗】【协调】【啦啦队】【愉快】等）与 PDF 指明的特殊例外（【驮驮龙·折光表皮】、【愉快】→ 第三阶%超限强度；【盘甲兽·磐岩护甲】→ 受增益地属性友方二阶防 30% 转三阶固攻；【浮蝶·浮蝶磷粉】→ 浮蝶入队二阶超限转三阶%超限强度）。

### Step P0-4：编写注册表校验模型 `data_loader/schemas.py` 与编译器 `data_loader/build_registry.py`
- **交付文件**：
  - `data_loader/schemas.py`
  - `data_loader/build_registry.py`
- **功能细则**：
  1. 公共封装：TSV 读取器（自动跳过 `#` 注释行）、CSV 语言表加载器（`utf-8-sig`）、`k#v|k#v` 复合串解析器、SHA-256 文件指纹计算器。
  2. 为每份产物定义顶层元数据信封：`data_version`（默认 `3292500`，支持 `--data-version` 覆盖）、`schema_version`（`"2.0.0"`）、`generated_at`、`source_hashes`、`records`。
  3. 编出 **6 份**运行时 JSON 至 `registry/`：
     - `core_dict.json`：`battle_info`（202 项含 `attrGroup` 与有符号上下限）、`elements`（10 项含克制矩阵）、`professions`（1~5）、`level_pressure`（`ΔLv=1..110` 的 `float32(0.96**ΔLv)` 查表）。
     - `heroes.json`：23 名可操作角色完整数据（`meta` + 通用 Lv1~100 等级模板表 `template_hero -> template_value` + 角色物种系数 + 12 阶 `talent_rank` 逐阶增量与 60 槽 `talent_rune` 明细 + 0~6 阶 `hero_grade` 含 `mainAttr`/`mainSkill`/中文文案 + `hero_favorability_info` Lv1~10 + `hero_battle_info`/`skill`/`skill_level`/`skillsub_ele_value` 技能元数据与 Lv1~12 倍率）。
     - `equips.json`：147 件装备（含中文名/部位/稀有度/套装/主属性组/元素主属性组/词条组）+ 5 阶 `accessory_quality` + `accessory_main` 按 `(groupId, level)` 索引 + `accessory_skillentry` + `skill_entry` 全 23 条词条逐级表 + 10 套 `accessory_set`（含 2pc/4pc 技能描述与 `equips_rules.yaml` 融合结果）。
     - `soulessence.json`：77 枚灵子（中文名/稀有度/`validProfession`/`attribute`）+ 9,900 行 `soulessence_value`（按 `attribute -> level(1..100)` 紧凑存储）+ `soulessence_rank` 7 阶上限 + `soulessence_grade` 385 行关联 `skillsub_ele_value` 与 `skill_level.csv` + `soulessence_rules.yaml` 融合结果。
     - `kibos.json`：258 只奇波（中文名/元素/星阶/`starsoulId`/`petTalentDna`/`attrRecommend`/`isBattle`/物种系数）+ 常规 Lv1~100 模板（`5001001..5001100`）与对决模板（`5002001..5002100`）+ `pet_talent_upgrade` 54 行 + `pet_talent` + `pet_grade` + `pet_starsoul` 126 行 + `pet_favorability` 10 行 + `pet_attributeinheritance` 6 行 + `pet_dna` 234 行（含 `talentDnaType`、`evoDnaId`、推算出的 `family_root_id`、有符号 `gradeScore`、中文名/描述及从技能表抽出的数值参数）+ `kibo_rules.yaml` 融合结果。
     - `globals.json`：家园 10 座图腾（Lv 1~15）、奇波图鉴 215 种物种与 9 元素共享加成及 10 档调查段位名（`iconography_level.csv`）、26 条深渊词条。
  4. **Fail-Fast 跨引用校验**：编译时严格断言所有 YAML 引用的 `hero_id / attr_id / set_id / skill_entry_id / soulessence_id / pet_id / dna_id` 全部真实存在，且 23 名角色 `break_base` 与 `template_value.tsv` 实表 100% 吻合、7 套星赐模板实算总和与 PDF §7.2.2 完全一致。
  5. **命令行可配置**：支持 `--tables-dir`、`--text-dir`、`--sources-dir`、`--out-dir`、`--data-version` 参数，避免写死不可覆盖路径。

### Step P0-5：Phase 0 冒烟与完整性验证门禁
- 运行 `python cli.py build-registry`，确认 6 份 JSON（Schema `2.0.0`）零报错生成、总体积合理且反序列化加载耗时 `< 200ms`。

---

## Phase 1：四大养成配置器 + 局外一/二阶面板汇总闭环（Step P1-1 ~ P1-7）

### Step P1-1：模块 2 — 角色配置器（含定弦位阶与技能查表）`engine/hero.py`
- **交付文件**：`engine/hero.py`
- **功能细则**：
  1. **角色检索**：支持按 `hero_id` 或中文名（如 `"寒悠悠"`）加载，同时提供 `list_heroes()`。
  2. **等级底值计算（Lv 1~100）**：
     - 读 `template_hero[level]` 对应模板底值 × `species_ratio / 10000`（`float32`）；
     - **生命上限 `trunc_zero`**，攻击 / 防御 / 超限强度 / 破韧值 **`bankers_round`**；
     - 基础暴击率（默认 `5%` / `500 bp`）、基础暴伤（默认 `150%` / `15000 bp`）按 `template_value[hero_id]` 实表取值。
  3. **临阶（I~XII，`rank=1..12`）与星赐（`0..60` 槽）**：
     - 核实 `talent_rank.tsv` 12 阶增量（满 XII 阶严格累计 `+120攻 / +30防 / +600血`），全量计入**第一阶白字**；
     - 核实 `talent_rune.tsv` 60 槽星赐（统一通过 `rank_star_gifts` 选择当前临阶激活的 1~5 槽，低阶自动全满；旧 `star_gift_count`/`star_gift_slots` 字段已清理并拒收），全量计入**第一阶白字**，同时汇总赋予前 4 核心技能的 `+10` 级技能等级加成。
  4. **定弦（`grade=0..6`）位阶精确路由**：
     - 累加 `1..grade` 阶的 `mainAttr`：
       - 若 `attrId in {1, 3, 5, 229}`（固定攻/防/血/超限，即 3/5 阶白字底值通道）：写入 **Stage 1 数学白字桶**（吃局外百分比放大），并同步记录到 `grade_stage1_flat` 以在 UI 展示时归入**绿字**！
       - 若为其他属性（如 `7` 暴率、`22` 减伤、`51..60` 属伤、`105` 回能、`231` 超限会心、`1001/1003/1005` 局外%）：写入 **Stage 2 对应槽位**；
     - 累加 `1..grade` 阶的 `mainSkill`：输出定弦激活状态与 `TriggerSpec` 列表供后续 Phase 2/3 使用。
  5. **好感度（`favorability=0..10`）**：
     - 累加 `1..favorability` 级 `hero_favorability_info.levelUpAttribute`（满级 `+18攻 / +110血`，星临者强制为 `0`），写入 **Stage 2 固定绿字**。
  6. **技能等级查表**：提供 `get_skill_info(hero_id, skill_id, level)` 返回技能名、元素、展示倍率数组与 `skillsub_ele_value` 精确参数。

### Step P1-2：模块 3 — 装备配置器 `engine/equip.py`
- **交付文件**：`engine/equip.py`
- **功能细则**：
  1. **5 部位校验**：校验每件装备实际 `type` 与槽位匹配、同部位不重复（1 武器 / 2 上衣 / 3 下装 / 4 耳环 / 5 戒指）；校验 `quality in 1..5`、`level` 与 `star` 不超过该稀有度上限（白/绿 Lv5 1★、蓝 Lv7 2★、紫 Lv12 3★、金 Lv15 6★）。
  2. **五阶品级缩放与向零截断**：
     - 从 `accessory_quality` 取 `Q = f32(1.0) + bp_to_f32(value)`（`1.60 / 1.70 / 1.80 / 1.90 / 2.00`）；
     - 对 `mainAttr` 与非零 `elementAttr` 分别查 `accessory_main[(groupId, level)]`，逐条计算 `V_final = trunc_zero(f32(V_base) * Q)`；
     - **零共鸣偏置**：完全不接收佩戴角色元素参数，异元素佩戴全额生效；
     - 全部单件主属性与元素主属性注入 **Stage 2**（绝不进 Stage 1）。
  3. **23 条技能词条同名等级线性累加**：
     - 支持从 `accessory_skillentry` 按 `(subAttr, star)` 自动推导默认词条，也允许用户显式覆写单件词条 `{skill_entry_id: lv}`；
     - 跨全部 5 件装备将同 `skillEntryId` 的等级线性相加 $L_{\text{总}} = \sum L_i$（并按该词条在 `skill_entry.tsv` 的上限截断与告警），一次性查总等级效果：
       - `mainAttr` 注入 **Stage 2**（固定值或百分比或标签动作增伤）；
       - 若 `skillId != 0`（如 4 条 Lv 10+ 质变词条达到 Lv 10，或 5 条低门槛触发词条达 Lv 1+），从 `equips_rules.yaml` 生成对应等级的 `TriggerSpec`（如【累势】Lv 10 → `+390` 二阶固攻 + `on_hit` 叠 10 层 `1.2%` 全伤触发器）。
  4. **10 套装备套装**：
     - **仅统计部位 2/3/4/5（武器 `type=1` 强制跳过）**；
     - 同 `setId` 件数 `>= 2` 激活 2pc 静态属性注入 **Stage 2**；
     - 同 `setId` 件数 `>= 4` 生成 4pc `TriggerSpec`（携带 `team_unique_key` 供配队聚合器去重提醒）。

### Step P1-3：模块 4 — 灵子配置器 `engine/soulessence.py`
- **交付文件**：`engine/soulessence.py`
- **功能细则**：
  1. 支持按 `soulessence_id` 或中文名加载，校验 `level in 1..100`、`grade in 1..5`。
  2. 查 `soulessence_value[attribute][level]`：
     - `1(ATK)、3(DEF)、5(MAXHP)` 注入 **Stage 1 白字桶**（UI 归白字）；
     - 其余 7 项副词条（`7/8/230/1001/1003/1005/2229`）注入 **Stage 2 对应层**。
  3. **职业限定门控**：
     - `passive_active = (validProfession == 0) or (validProfession == wearer_profession_id)`；
     - 跨职业佩戴时主属性与副词条 100% 生效，仅 `passive_active = False`（不产出被动 `TriggerSpec` 与被动静态增益，并写入 `warnings` 说明）。
  4. **5 阶被动精确取数**：当 `passive_active=True` 时，查 `soulessence_grade`（`table_grade = grade - 1`）关联 `skillsub_ele_value` 读取该阶精确数值，结合 `soulessence_rules.yaml` 输出 `TriggerSpec` 或二阶静态属性，并保留原始技能参数表供核验。

### Step P1-4：模块 5 — 奇波与 8 槽因子配备器 `engine/kibo.py`
- **交付文件**：`engine/kibo.py`
- **功能细则**：
  1. 支持按 `pet_id` 或中文名加载，校验 `level in 1..100`、`starsoul_stage in 0..6`（旧 `starsoul_nodes` / `use_truncated_inheritance` 字段已清理并拒收）、`favorability in 1..10`、六维潜能 `F..SSS`（或 `1..9`）。
  2. **第一阶物种底值 + 潜能 + 源脉实机分轨（经 `GameAssembly.dll` 与 `petState.lua` 核实）**：
     - 查 `template_value[5001000 + level]` × `species_ratio[pet_id] / 10000` × `pet_talent_upgrade` 倍率（`0.80..1.65`）得 `float32` 物种底值（保留完整浮点，不做提前截断），暴击率潜能加算（`0..+18.20%`）；
     - 按 `pet.starsoulId` 查 `pet_starsoul` 得该阶累计 `attrSumParam` 与 `skillSumParam`（主动技等级增量）；
     - **攻/防/血（`2001/2003/2005`）与暴率/超限会心（`7/231`）**：统一写入**第二阶绿字 `out_flat`**（来源 `kibo:{pet_id}:starsoul:{stage}`），不进入一阶白字、不吃潜能倍率、**不受 `1001/1003/1005` 百分比因子放大**，参与连结紊乱衰减；
     - **入队态（`in_party=True`，默认）破韧/超限（`230/229`）**：按 `f32(species_base + starsoul_add) * f32(pot_mult)` 计入一阶，并通过 `record_display_green` 将源脉差额记入界面绿字（UI 白字仍只计 `species_base * pot_mult`）；
     - **未入队预览态（`in_party=False`）**：破韧/超限同样写入二阶 `out_flat`（`230/2229`），一阶保持纯 `species_base * pot_mult`。
  3. **8 槽因子严格校验与开关**：
     - 槽位 1 仅允许 `talentDnaType == 1`（先天因子）；槽位 2~8 仅允许 `talentDnaType == 2`（自由因子）；违规立即抛 `ValueError`；
     - **同因子防重校验**：校验 8 槽内无重复 `dna_id`（仅完全相同的因子互斥；不同稀有度或后缀的同类因子如普通/优良/卓越允许同时装配并叠加生效）；
     - **`enable_factors: bool = True` 开关**：设为 `False` 时保留物种底值/潜能/源脉/牵绊与物种固有特性，完整屏蔽 8 槽因子的全部面板加成与战斗触发器；
     - **位阶隔离路由**：奇波自身常驻 `%`/固值因子 → 奇波 Stage 2（绝不放大牵绊继承绿字）；团队/搭档增益与特殊例外因子 → Stage 3 `TriggerSpec` / `ConversionSpec`（不污染角色一/二阶面板）。
  4. **可选工具函数**：
     - `calc_crown_aptitude(pet_id, potentials)`：实现 PDF §7.4.7 纯整数五档皇冠资质公式（单/双/无推荐属性权重矩阵 + 五档闭区间判定）。
     - 支持 `link_decay_ratio`（连结紊乱衰减，默认 `0.0`），作用于奇波攻/防/血。

### Step P1-5：配队与一/二阶面板汇总器（双向牵绊防循环隔离）`engine/aggregator.py`
- **交付文件**：`engine/aggregator.py`
- **功能细则**：
  1. **单槽位（角色 + 装备 + 灵子 + 奇波）防循环两步解耦汇总**：
     - **Step A（角色 Stage 1）**：`hero_level_base + rank + star_gifts + soulessence_main + hero_grade_3_5_stage1_flat`。
     - **Step B（不含奇波反哺的角色 Stage 2）**：
       `hero_stage2_pre_kibo[k] = f32(stage1[k]) * (f32(1.0) + f32(out_pct[k])) + f32(out_flat_no_kibo[k])`（完整保留 `float32` 尾数，含生命上限尾数）。
     - **Step C（奇波正向继承 + 奇波完整 Stage 2）**：
       - 若槽位配置了奇波，读 `pet_favorability[fav_lv]` 得继承率 `r = f32(levelEffect) / f32(10000.0)`（`9%..18%`）；
       - 仅对 `atk / def_ / max_hp` 计算正向继承：`inherited_live[k] = f32(hero_stage2_pre_kibo[k]) * r`，同时记录 UI 截断展示值 `inherited_ui[k] = trunc_zero(f32(hero_pre_kibo_ui_or_live[k]) * r)`；
       - 奇波 Stage 2：`kibo_stage2[k] = f32(kibo_stage1[k]) * (f32(1.0) + f32(kibo_out_pct[k])) + f32(kibo_out_flat[k]) + inherited_live[k]`（验证：继承绿字绝不乘 `kibo_out_pct`；同时支持显式对照 UI 截断口径）；
       - 若 `link_decay_ratio > 0`，按 `f32(1.0) - f32(link_decay_ratio)` 缩放奇波攻/防/血。
     - **Step D（奇波反向反哺 → 角色最终 Stage 2）**：
       - 从 `pet_favorability[fav_lv].levelEffectHero` 取反哺固定绿字（Lv 10 为 `+100攻 / +20防 / +400血 / +50超限`）；
       - 写入 `hero_stage2_live`（不吃角色局外 `%`，绝不回流给奇波，完整馈入角色二阶转化技能与 Phase 2 第三阶战内 `%`）。
     - **Step E（全局增益接入与 UI 展示拆解）**：
       - `engine/global_bonuses.py` 注入家园 10 图腾（活力图腾归角色一阶/界面绿字、9 元素图腾归角色二阶属伤）、奇波图鉴（支持 `by_species` / `direct_totals` 双模式，写入奇波二阶平值并随连结紊乱衰减）、26 深渊词条（三阶触发器）与自定义增益（五类位阶）；
       - 角色 UI：生命 `ui_total = trunc_zero(live.max_hp)`，其余 `bankers_round`；白字排除定弦 3/5 阶与活力图腾，`ui_green = ui_total - ui_white`；
       - 奇波 UI：按客户端 `petState.lua:getPetAttSplitValue`，`ui_white.max_hp` 使用 `lua_round(white.max_hp)`（不截断），`ui_total.max_hp` 仍按服务端战斗实体走 `trunc_zero`，`ui_green = ui_total - ui_white`。
  2. **整队聚合（1~3 槽位）**：
     - 校验同队不可出现重复 `hero_id`；
     - 汇总全队 `TriggerSpec` / `ConversionSpec`，并标注团队唯一 4pc Buff（如双【行旅磨锋 4pc】、双【愈伤的慈悲 4pc】）的去重冲突提示；
     - 提供 `compare_factors(team_config) -> FactorComparisonReport` 一键对比 `enable_factors=True` 与 `enable_factors=False` 两套面板与触发器差异。

### Step P1-6：命令行入口、四类预设库与说明文档 `cli.py` / `presets/` / `README.md`
- **交付文件**：
  - `cli.py`（`build-registry` / `panel` / `serve`）
  - `presets/teams/han_youyou_pdf_case4.yaml`
  - `presets/teams/swift_wolf_bond_case.yaml`
  - `presets/{heroes,kibos,globals}/`
  - `README.md`
- **功能细则**：
  - `cli.py` 提供子命令：
    - `build-registry`：编译 6 张注册表并打印版本指纹与各模块记录数；
    - `panel --preset <path> [--compare-factors] [--format table|json]`：加载配队/角色配置 YAML，输出完整一/二阶精确面板、UI 白绿拆解、全局增益摘要、已激活装备词条/套装/灵子职业门控/奇波 8 槽因子及收集到的三阶触发器清单；
    - `serve`：启动 Web 工作台与 FastAPI（端口占用时自动顺延递增）。
  - `README.md` 记录目录结构、编译命令、面板计算命令、实机口径说明与 pytest 验收命令。

### Step P1-7：编写全覆盖黄金验收测试集 `tests/test_phase0_phase1.py`（✅ 全部通过）
- **交付文件**：`tests/test_phase0_phase1.py`
- **已验证通过的核心断言**：
  1. **Phase 0 精度与注册表门禁**：
     - `bankers_round(2.5) == 2`, `bankers_round(3.5) == 4`, `bankers_round(-2.5) == -2`, `trunc_zero(2904.84) == 2904`, `lua_round(7882.6177) == 7883`；
     - 6 份 JSON（Schema `2.0.0`）编译产物存在、版本指纹非空、所有 YAML 引用无断链、23 角色 / 147 装备 / 77 灵子 / 258 奇波 / 234 因子 / 10 图腾 / 215 图鉴物种 / 26 深渊词条数量准确。
  2. **PDF §7.2.3 三名代表角色 Lv 100 裸装满养成面板**：
     - 寒悠悠（`101003`）：一阶白字 `979 / 267 / 5324 / 682`（破韧 `375`）；加好感 Lv 10 裸装 `997 / 267 / 5434 / 682`；
     - 末音（`109001`）：一阶白字 `1175 / 278 / 6160 / 898`；裸装 `1193 / 278 / 6270 / 898`；
     - 佩佩（`101008`）：一阶白字 `1332 / 275 / 6065 / 200`（破韧 `560`）；裸装 `1350 / 275 / 6175 / 200`。
  3. **PDF §7.2.3 定弦 3/5 阶「算白字、显绿字」验证**：
     - 寒悠悠开启 3 阶定弦（`+40` 攻、`+4%` 回能）佩戴 `+52.8%` 局外攻% 时：`+40` 被局外 `%` 放大（额外增加 `40 * 1.528 = 61.12`），但 UI 白字仍保持不含定弦的 `1583`，增量全数归入 UI 绿字。
  4. **PDF PART 01 算例四 — 寒悠悠三阶管线（一/二阶精确值 + 5 层火调谐单精度检验）**：
     - Lv 100 寒悠悠 + 12 临阶 + 60 星赐 + Lv 100 `夜栖鸮语(10241)` + Lv 15 Q5 `凌空(1469611)` + 好感 Lv 10：
       - 一阶攻 = `1583`；
       - 无奇波二阶实时攻 = `2436.824`（`abs < 1e-3`），UI = `2437`（白字 `1583` + 绿字 `854`）；
       - 加 Lv 10 牵绊奇波反哺 `+100` 后二阶实时攻 = `2536.824`，UI = `2537`；
       - `f32_mul(live_atk, f32(1.025))` 分别等于 `2497.7446` 与 `2600.2446`。
  5. **PDF PART 01 算例五 A — 璐璐卡二阶生命精确尾数保留**：
     - Lv 100 璐璐卡（`108002`）+ 12 临阶 + 60 星赐 + Lv 100 `林间舞会(10240)` + Q1 上衣（`+2520`）+ 好感 Lv 10（`+110`）+ Lv 10 奇波反哺（`+400`）：
       - 一阶生命 = `10067`；
       - 二阶实时生命 `live.max_hp ≈ 15966.094727`（`float32` 精确），UI 生命 `trunc_zero = 15966`；
       - 按连续斜率 `min(0.20, 0.10 + live.max_hp * 0.0000625)` 算得 `+19.978809%`（`abs < 1e-6`）。
  6. **PDF PART 01 算例五 B — 浮蝶入队态 vs 未入队离线预览**：
     - Lv 100 浮蝶（`500044`）+ 6 阶源脉（`+336` 超限）+ SSS（`1.65x`）+ 2 枚 `+300` 超限因子：
       - `in_party=True`：一阶超限 = `890.8330`（白字 `336` + 源脉绿字），二阶 = `1490.8330`（UI `1491`，白字 `336` + 绿字 `1155`）；
       - `in_party=False`：一阶超限 = `336.43298` + 二阶源脉 `336` + 因子 `600`，二阶 = `1272.4330`（UI `1272`，白字 `336` + 绿字 `936`）。
  7. **满源脉迅狼 × 寒悠悠双向牵绊、因子隔离与实机源脉绿字校准**：
     - D 档（`1.00x`）迅狼（`500001`）+ 6 阶源脉：总值攻 `1167.2000` / 防 `425.9984` / 血 `18467` / 暴率 `72.94%` / 破韧 `185`，UI 白字 `717 / 88 / 4968 / 39.19% / 160`（生命白字 `lua_round(4967.8345) = 4968`），UI 绿字 `450 / 338 / 13499 / 33.75% / 25`；
     - SSS 档（`1.65x`）入队：破韧 `305.25`（UI `305`，白字 `264` + 绿字 `41`；离线 `289`）、攻 `1633.3800`（UI `1633`）、防 `483.1974`（UI `483`）、血 `21696`；
     - 携带于满配寒悠悠（`2436.824 / 419 / 8854`）Lv 10 牵绊：UI 继承攻 `+438`、防 `+75`、血 `+1593`；裸装寒悠悠 Lv 1 继承 `+89/+24/+489`、Lv 10 继承 `+179/+48/+978`；
     - 防循环验证：迅狼反哺寒悠悠的 `+100/+20/+400/+50` 不会反向增大迅狼继承值；
     - 实机源脉二阶绿字验证：D 档迅狼装大力士 `+10%` 攻因子后，仅放大一阶白字 `717.2`，不放大源脉 `450` 与牵绊 `438` → `bankers_round(717.2 * 1.10 + 450 + 438) = 1677`（白字 `717` + 绿字 `960`）；64 级森彩灵蝶（源脉 1 阶 + `+6.6%` 攻 / `+2.3%` 血）校验白字 `331 / 447 / 7883`、总计 `378 / 468 / 8863`、绿字 `47 / 21 / 980`。
  8. **PDF §7.8 算例一 — 装备五阶品级截断 + 词条累加 + 武器不入套装**：
     - 5★【旷野烈阳】（`1468111`）Lv 15 在 Q1~Q5 攻% = `24.00/25.50/27.00/28.50/30.00%`、火伤 = `28.80/30.60/32.40/34.20/36.00%`；异元素角色佩戴结果完全一致；
     - 两件【累势】Lv 5 + Lv 5 = Lv 10 → 二阶固攻 `+390`（非 `280`）+ 激活 Lv 10 全伤叠层 `TriggerSpec`；
     - 武器绝不计入套装件数；4 件防具/饰品正确激活 2pc + 4pc；双队友佩戴同套团队 4pc 触发去重标记。
  9. **PDF §7.6 — 灵子曲线、阶跃副词条、5 阶线性倍率与职业门控**：
     - 校验主属性平滑、副词条每 5 级阶跃、5 阶被动 = 1 阶 × `2.0`；
     - 跨职业佩戴【破坏大王】（`validProfession=2`）给非破坏角色时，主属性与副词条 100% 生效，`passive_active == False`。
  10. **奇波 8 槽防重校验、因子开关与皇冠资质**：
      - 1 号槽放自由因子 / 2~8 号槽放先天因子 / 完全相同因子重复装配均准确抛出校验异常，同家族不同稀有度因子可同时共存叠加；
      - `enable_factors=False` 一键清空 8 槽因子加成与触发器；
      - 皇冠资质 3 组 PDF 算例（迅狼 `+20 → 天赋异禀`、水灵仔 `+5 → 充满潜力`、水灵仔 `+12 → 天资出众`）误差为 0。
  11. **全局增益与旧字段拒绝回归**：
      - 10 座家园图腾（活力图腾一阶血 + 牵绊继承联动）、奇波图鉴双模式（`by_species` 与 `direct_totals` 含连结紊乱衰减）、26 条深渊触发器、自定义五位阶修饰器、省略 `global_bonuses` 等价空配置、旧星赐/源脉节点/截断继承字段严格报错。

---

## 验收执行命令（已全部运行通过）

```powershell
# 1. 编译双源注册表（6 张 JSON，Schema 2.0.0）
python cli.py build-registry

# 2. 运行全量 Phase 0 / Phase 1 与 API 自动化测试（112 项）
pytest tests/test_phase0_phase1.py tests/test_api.py -v

# 3. 跑通样板预设面板输出与有/无因子对比
python cli.py panel --preset presets/teams/han_youyou_pdf_case4.yaml
python cli.py panel --preset presets/teams/swift_wolf_bond_case.yaml --compare-factors
```
