# 轴计算前端工作台接入与双引擎启用子计划

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> **所属课题**：[总实施方案 PLAN.md](PLAN.md) ｜ [Web 工作台基础子计划](PLAN_FRONTEND.md) ｜ [Phase 3 排轴引擎子计划](PLAN_PHASE3.md)  
> **当前状态**：✅ **Step R-1 ~ R-5 已完成**，`/rotation` 已启用双引擎，FastAPI 可直接托管生产构建。  
> **工作目录**：工作台仓库（后端极薄补全 `engine/rotation.py`、`api/`；前端 `web/`；测试 `tests/test_api.py`）

---

## 0. 目标与硬性工程约束

### 核心目标
打通 Web 工作台「轴计算」页（`/rotation`）与 Phase 3 后端两步式排轴引擎（`/api/rotation/{validate,preprocess,simulate,compare-factors}`），移除旧占位卡片并将双引擎状态切为真实可用：
1. **启用双引擎开关**：`validate_rotation` 默认返回 `engine_ready: True`（HTTP 接口按注册表是否就绪反映 `registry_error is None`）；
2. **敌方木桩与模拟规则真实接入**：以真实 `EnemyBuildConfig` + 实表敌人选择 + `RotationConfig` 参数替换旧占位 `DUMMIES`；
3. **Pass 1 · 合击规划闭环**：展示预处理时间轴、架势曲线、遗留/触发 Buff、9 元素印记池与 `70%` / `27.5%` 合击窗口（含断 Buff 预警），支持一键插入/撤销合击点并自动重跑 Pass 1 刷新后续窗口；
4. **Pass 2 · 伤害结算与因子对照**：支持常规结算（`/api/rotation/simulate`）与有无奇波因子双栏对照（`/api/rotation/compare-factors`），呈现整轴 KPI、四轨伤害与角色/奇波归因、逐步骤全量快照（`StepSnapshot`）以及每段 13 乘区伤害拆解；
5. **生产构建即时可用**：完成 `pnpm typecheck` 与 `pnpm build` 更新 `web/dist/`，使 `python cli.py serve` 直接托管启用后的新版前端。

### 硬性工程约束
- **不要过度防御**：严格信任前后端共享 Pydantic/TypeScript 强类型契约，不做多层防御性兜底、重复校验或无意义 fallback；
- **不做复杂向后兼容**：直接删除 `RotationPage.tsx` 中的旧占位假木桩结构（`defense`/`posture`/`broken`）与锁定态占位文案，直接将 `engine_ready` 改为 `True` 并同步更新 `test_api.py` 断言；
- **零新增前端依赖**：沿用现有 React 19 + TypeScript + Vite + Tailwind + `lucide-react` + `index.css` 深空数据工坊样式，进度条/占比条用原生 HTML/CSS 实现，不引入额外图表或状态库；
- **写入范围**限于工作台目录。

---

## Step R-1：后端薄适配与目录补全

涉及文件：
- `engine/rotation.py`
- `api/catalog.py`
- `api/server.py`

### 变更清单
1. **`engine/rotation.py`**：
   - `validate_rotation()` 返回的 `"engine_ready"` 由 `False` 改为 `True`。
2. **`api/catalog.py`**：
   - 新增 `_enemies(data)`，从 `registry["enemies"]["enemies"]` 导出所有具备 `species_ratio` 的 387 名可用实表敌人（跳过缺模板的 3 个 ID），每条仅含 UI 所需轻量字段：
     - `id: int`
     - `name: str`（经 `plain_text` 清洗）
     - `enemy_type: 1 | 2 | 3`（1 首领 / 2 精英 / 3 杂兵）
     - `elements: list[int]`
     - `has_poise: bool`
     - `stage1_combo_point_bp: int | None`
     - `critical_break_point_bp: int`
     - `diminishing_returns: bool`
     - `break_duration_sec: float`（`species.get("219", 11_000) / 1000`）
     - `def_ratio: float`（`species.get("3", 10_000) / 10_000`）
     - `poise_ratio: float`（`species.get("201", 10_000) / 10_000`）
   - 在 `make_catalog(registry)` 返回字典中新增 `"enemies": list(_enemies(registry["enemies"]))`。
3. **`api/server.py`**：
   - `/api/rotation/validate` 返回 `{**validate_rotation(request), "engine_ready": registry_error is None}`，保证注册表缺失时前端不会误激活运行按钮，正常加载时为 `True`；
   - 在 `FIELD_LABELS` 补齐 `RotationConfig` 与 `EnemyBuildConfig` 常用字段的中文标签（`enemy`、`enemy_id`、`enemy_type`、`difficulty_group`、`timing_mode`、`kibo_auto_skill_mode`、`ai_gap_sec`、`include_kibo_damage`、`crit_mode`、`combo_insertions`、`kibo_passive_overrides`、`stage_atk_mult`、`stage_hp_mult`、`stage_poise_mult`、`coop_players`、`coop_tier`、`def_ratio_override`、`elements_override`、`cancel_level_pressure`、`enable_dynamic_toughness`）。

---

## Step R-2：前端类型契约与 API 客户端

涉及文件：
- `web/src/types/combat.ts`
- `web/src/lib/api.ts`

### 变更清单
1. **`types/combat.ts`**：
   - 为 `Catalog` 新增 `enemies: EnemyRecord[]`；
   - 将 `RotationToken['kind']` 补全 `'kibo_small'`（对齐后端 `qs1`/`qs2` 词法类型）；
   - 按 `engine/models.py` 逐字段定义 TypeScript 接口：
     - 请求模型：`EnemyBuildConfig`、`TimingMode`、`KiboAutoSkillMode`、`CritMode`、`RotationConfig`、`RotationRequest`；
     - Pass 1 响应：`PoiseStatus`、`ComboKind`、`ActiveBuffView`、`ParallelEventRecord`、`PoiseView`、`AnnotatedStep`、`ComboInsertPreview`、`ComboWindow`、`PreprocessReport`；
     - Pass 2 响应：`DamageTrack`、`Stage3Stats`、`DamageBreakdown`、`HeroStepView`、`KiboStepView`、`EnemyStepView`、`StepSettlement`、`StepSnapshot`、`BreakSummary`、`UnitDamageShare`、`RotationSummary`、`RotationResult`、`RotationFactorComparison`。
2. **`lib/api.ts`**：
   - 新增 3 个方法（统一走既有 `request()` 与 `AbortSignal`）：
     - `preprocessRotation(body: RotationRequest, signal?: AbortSignal): Promise<PreprocessReport>` → `POST /api/rotation/preprocess`
     - `simulateRotation(body: RotationRequest, signal?: AbortSignal): Promise<RotationResult>` → `POST /api/rotation/simulate`
     - `compareRotationFactors(body: RotationRequest, signal?: AbortSignal): Promise<RotationFactorComparison>` → `POST /api/rotation/compare-factors`

---

## Step R-3：木桩与模拟参数配置组件

涉及文件：
- `web/src/components/RotationTargetCard.tsx`（新建）

### 功能设计
直接绑定真实 `RotationConfig`（除 `script` / `initial_slot` / `combo_insertions` 外的全部字段），移除旧假字段：
1. **敌方配置（`enemy: EnemyBuildConfig`）**：
   - 快捷预设下拉 / 按钮：
     - `Lv 100 标准首领`（`enemy_id: null, enemy_type: 1, level: 100`）
     - `Lv 85 标准首领`（`enemy_id: null, enemy_type: 1, level: 85`）
     - `Lv 100 标准精英`（`enemy_id: null, enemy_type: 2, level: 100`）
     - `Lv 100 杂兵（无架势）`（`enemy_id: null, enemy_type: 3, level: 100`）
   - 实表敌人 `SearchSelect`（从 `catalog.enemies` 按名称/ID/类型检索 387 个实表敌人，并支持一键切回标准木桩）；
   - 基础参数：等级（`1～110`）、标准木桩类型（首领 / 精英 / 杂兵，选实表敌人时只读展示实表类型与破韧参数）、属性覆写（无覆写 / 1～9 元素）、`enable_dynamic_toughness`（动态韧性递增）开关、`cancel_level_pressure`（取消等级压制）开关；
   - 折叠「高级倍率」：`stage_poise_mult`、`def_ratio_override`（留空为默认）、`coop_players`（1/2/3 人联机）。
2. **排轴模拟规则**：
   - 时间模式：`timed`（标准计时） / `step`（纯步进对表）
   - 暴击口径：`expected`（数学期望） / `crit`（必暴） / `non_crit`（不暴） / `random`（随机）
   - 奇波伴战小技能：`AUTO_CD`（按 CD 自动触发） / `OFF`（关闭） / `MANUAL`（手动 `qs1`/`qs2` + 常驻叠层覆写）
   - `ai_gap_sec`（`AUTO_CD` 时可调，默认 `0.5` 秒）与 `include_kibo_damage`（总伤计入奇波伤害，默认开）
   - **手动叠层覆写（`kibo_passive_overrides`）**：当 `kibo_auto_skill_mode === 'MANUAL'` 时，从当前 `teamStore.snapshot.triggers` 自动筛选各槽位 `id` 以 `slot:${slot}:kibo:` 开头且 `event === 'on_hit'` 的可叠层 Buff（如阿玛尔蒂亚【层浪】，上限 `max_stacks`），直接提供数字输入框设置常驻层数（0 或留空则不覆写）。

---

## Step R-4：Pass 1 合击规划与 Pass 2 伤害结算面板

涉及文件：
- `web/src/components/RotationPass1Panel.tsx`（新建）
- `web/src/components/RotationPass2Panel.tsx`（新建）
- `web/src/pages/RotationPage.tsx`（重写接入）
- `web/src/App.tsx`（更新 `/rotation` 副标题文案）
- `web/src/index.css`（补充轴计算结果表格、架势条、占比条、详情抽屉/展开区样式）

### 1. `RotationPage.tsx`（编排与双 Pass 控制流）
- 顶部保留 `BattleSummary`（入战编队与二阶核心面板概览）。
- 主编辑区（`.rotation-grid` 左栏）+ `RotationTargetCard`（右栏）：
  - 快捷指令补全 `qs1`、`qs2`；解析 Token 标签正确显示 `kibo_small`（「伴战小技」），并在已有 `combo_insertions` 对应的步位高亮「后插 c」标记；
  - 「加载示例轴」根据当前编队智能匹配内置样板轴：
    - 编队为 `[夏儿 109002, 姬瑟贝露 112001, 兰香子 101014]` → `3 e q r 2 e q r 1 q r z2 e z2 a a z2`（不预写 `c`，便于直接体验 Pass 1 第 8 步濒危斩杀合击插点闭环）；
    - 编队为 `[夏儿 109002, 兰香子 101014, 璐璐卡 108002]` → `2 e q r 3 e z r q 1 q r z2 e z2 a a z2 a a z2`；
    - 其他编队按 1/2/3 人给出清晰示例轴。
  - 当用户手动编辑 `script` 文本时自动清空已失效的 `combo_insertions`；当 `config`、`script`、`initialSlot` 或模拟/敌方配置变更时，通过请求签名比对在 Pass 1 / Pass 2 结果卡头部显示「配置已变更，需重新运行」告警徽章，不丢弃当前视图但避免误读旧结果。
- 双引擎卡片（`.pass-grid`）：
  - 启用条件：`canRun = !!report?.engine_ready && report.valid && report.summary.step_count > 0 && !teamError`；
  - **Pass 1 卡片**：点击「运行合击规划」调用 `api.preprocessRotation`（带 `AbortController` 与运行中状态），展示已选合击插点与一键清空按钮；
  - **Pass 2 卡片**：主按钮「运行伤害结算」（调用 `api.simulateRotation`）+ 次按钮「有无因子对比」（调用 `api.compareRotationFactors`），提示当前将结算原始轴或含指定 `combo_insertions` 的定稿轴；支持跳过 Pass 1 直接结算，也支持先跑 Pass 1 选定合击点后再结算。

### 2. `RotationPass1Panel.tsx`（Pass 1 预处理视图）
- 头部展示状态徽章（最新 / 配置已变更）、总步数、合击窗数、`expanded_script`（附一键复制按钮与「写回编辑器」按钮——写回后同步清空 `combo_insertions` 避免重复插 `c`），以及全局 `warnings`。
- **合击触发窗口与交互插点区（`combo_windows`）**：
  - 逐窗展示窗口类型（`CRITICAL_EXECUTE` 濒危斩杀 / `STAGE1_70PCT` 一阶段）、本次模拟敌人的实际阈值和合击耗时（`combo_duration_sec`）；
  - 逐候选点（`insert_previews`）展示原始步位 `after_step`、是否触发破韧及 `break_window` 时间段、以及 `broken_buffs_warning` 断 Buff 预警列表（无预警标绿，有预警标琥珀/红）；
  - 每个候选点提供「在此插入 c 并重算」按钮（已选插点列表提供「移除并重算」按钮），点击即更新 `combo_insertions` 并**自动触发新一轮 Pass 1 预处理**，立即刷新后续时间戳、断 Buff 状态与下一管动态韧性窗口；
  - 提供快捷 CTA「用当前定稿轴运行 Pass 2 伤害结算」。
- **预处理逐步骤时间轴表（`annotated_steps`）**：
  - 展示步序（含原始步与插入 `c` 标记）、时间窗、前台/动作与耗时来源（`duration_reason`）、剩余架势数值/百分比/视觉条与状态徽章（`NORMAL` / `STAGE1_COMBO` / `CRITICAL_EXECUTE` / `BROKEN`）、遗留 Buff 与本步触发 Buff（含层数、操作类型与剩余秒数）、9 元素印记非零胶囊（`fire..dark` 映射官方元素色 `ELEMENT_COLORS[1..9]`）、以及并行事件/机制日志。

### 3. `RotationPass2Panel.tsx`（Pass 2 伤害结算与逐步骤全量快照）
- **整轴汇总区（`RotationSummary`）**：
  - 核心 KPI：总伤害、轴总耗时、整轴 DPS、首次破韧与破韧次数、破韧窗内伤害与占比、已生效合击步位；
  - **有无奇波因子双栏对照卡片**（调用 `compare-factors` 时展示）：并排展示启用因子 vs 停用因子的总伤害、DPS、四轨伤害与增量 `total_damage_delta`（数值与百分比）、`dps_delta`，支持切换下方明细查看「启用因子」或「停用因子」全量快照；
  - **四轨伤害构成条 + 角色/奇波伤害归因表（`damage_shares`）**：纯 CSS 语义色占比条 + `tabular-nums` 精确数值与占比；
  - 头部提供「导出结算 JSON」按钮（前端 Blob 下载，零后端改动）。
- **逐步骤伤害表 + 可展开全量 `StepSnapshot` 检视器**：
  - 紧凑主表：步序、时间窗、前台角色与动作（标出 `combo_step_after`）、常规/超限/真伤/奇波/本步合计、本步削韧与敌方架势%、印记变化；点击任意行切换选中/展开该步完整快照详情；
  - 展开详情分 4 个清晰分区（忠实对齐 `PLAN.md §6.5`）：
    1. **前台角色实时数据（`active_hero_state`）**：一阶 / 二阶 / 三阶实战属性对比表 + 角色内部状态 `states` + 遗留 Buff / 本步触发 Buff 分栏；
    2. **伴战奇波数据（`kibo_state`）**：在场奇波三阶关键属性、伴战模式、小技能剩余 CD、待落地并行段数、常驻叠层 `passive_stacks` 与生效因子/技能；
    3. **敌方实时状态（`enemy_state`）**：敌人名、累计承伤、架势与破韧剩余、实时有效防御 `effective_def`、乘胜追击层数、冻结剩余、灼烧待跳数与当前 Debuff 列表；
    4. **并行事件 / 机制日志与逐段 13 乘区伤害拆解表（`step_settlement.breakdown`）**：展示每段轨道、标签、基础伤、防御区（有效防御 & 系数）、属伤区、通伤区、超限区、暴击区（暴率/暴伤/系数）、等级压制、克制区、特殊区、破韧基础×非超限易伤、最终浮点与舍入整数伤害。

---

## Step R-5：测试更新、前端生产构建与文档同步

涉及文件：
- `tests/test_api.py`
- `web/dist/`（构建产物）
- `docs/PLAN_ROTATION_WEB.md`、`docs/PLAN_FRONTEND.md`、`docs/PLAN.md`、`README.md`

### 验收清单与命令
1. **后端与 API 回归测试（`tests/test_api.py`）**：
   - 更新 `test_rotation_valid`：`assert report["engine_ready"] is True`；
   - 更新 `test_missing_registry_retains_health_and_validator`：注册表缺失时 `/api/rotation/validate` 返回 `valid: True` 且 `engine_ready: False`；
   - 更新 `test_catalog_and_health`：验证 `catalog["enemies"]` 包含 387 条可用实表敌人且无 `<color` 富文本残留；
   - 扩充 `test_rotation_endpoints`：覆盖 `combo_insertions` 闭环（如夏儿破韧样板第 8 步插 `c` 触发 11s 破韧窗）与实表 `enemy_id`（如 `310054`）经 HTTP 接口端到端通过。
2. **前端类型检查与生产构建**：
   ```powershell
   pnpm --dir web typecheck
   pnpm --dir web build
   ```
   要求零 TS 错误、零 Vite 打包报错，更新 `web/dist/`。
3. **全量 pytest 验证**：
   ```powershell
   pytest tests/ -v
   ```
   全部既有测试（Phase 0/1、PDF 16 组黄金算例、Phase 3 排轴回归）与更新后的 API 测试 100% 通过。
4. **文档同步**：
   - 已更新 [总实施方案](PLAN.md)、[前端子计划](PLAN_FRONTEND.md) 与 [工作台使用说明](../../README.md#网页工作台)。

验收覆盖注册表缺失时保持语法校验、387 条实表敌人、雷冠牦第 8 步后插入合击触发 11 秒破韧，以及夏儿两套样板轴的展开脚本回填。回填脚本保留入场截断及重复动作的原有结算语义。
