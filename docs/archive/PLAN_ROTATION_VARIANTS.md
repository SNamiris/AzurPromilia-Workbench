# 伤害对比页与排轴预设实施计划

> 本计划覆盖三项联动改造：① 排轴 DSL 合并初始站场（`@N` 前缀）并清理奇波 `MANUAL` 模式；② 在「轴计算」新增按编队人数分类的定稿轴预设库 `rotations`；③ 新增第五页「伤害对比」实现多方案一键结算与横向对比。当前运行步骤和注册表配置见 [README](../../README.md)。

在现有四个工作台页面后新增第五页「伤害对比」。每个对比方案独立选择一份定稿轴预设和一份整队预设，点击一次即可结算全部方案。轴预设按编队人数（1 / 2 / 3 人）严格分类，不同人数的轴与队伍禁止混用。

---

## 0. 前置改造：DSL 合并初始站场（方案 A）与移除奇波 `MANUAL` 模式

### 0.1 初始站场并入 DSL 前缀（`@N`）

保留「开局就在 3 号位（`@3 e q r`，无切人耗时/无 `outro`/无 `intro`）」与「开局在 1 号位立刻切 3 号位（`@1 3 e q r` 或 `3 e q r`，触发 1 号位退场 + 切人 + 3 号位入场技）」的机制区分，将初始站场作为可选开局前缀并入 DSL：

- **语法与词法**（[dsl.py](../../src/ap_workbench/engine/rotation/dsl.py)）：
  - 允许在脚本最开头（可跳过前导空白与 `#` 注释）写可选前缀 `@1`、`@2` 或 `@3`。
  - 省略前缀时默认 `initial_slot`（缺省为 `1`），保持对现有脚本与用例的向后兼容。
  - `@N` 属于开局声明，**不计入动作步数（`token.step` / `step_count`）**，不改变 `combo_insertions` 步位索引；返回结构补充有效 `initial_slot`（及可选 span 便于前端错误跳转）。
  - 严格报错：
    - 非 `@1`～`@3`（如 `@0`、`@4`、`@`）→ 提示初始站场前缀须为 `@1`～`@3`；
    - `@N` 出现在非开头位置（动作指令之后）→ 提示 `@N` 仅可写在脚本开头；
    - 重复出现多个 `@N` → 提示只能指定一个初始站场前缀；
    - `N > slot_count` → 提示 `初始槽位 N 超出编队人数 slot_count`；
    - 首条切人指令等于 `N`（如 `@3 3 e`）→ 沿用 `已在 3 号位，禁止重复切人`。
- **引擎、展开脚本与 CLI**（[actions.py](../../src/ap_workbench/engine/rotation/actions.py) · [timeline.py](../../src/ap_workbench/engine/rotation/timeline.py) · [cli/main.py](../../src/ap_workbench/cli/main.py)）：
  - `RotationConfig` 保留 `initial_slot` 兼容旧调用，但当 `script` 带有合法 `@N` 前缀时，**以脚本中的 `@N` 为唯一真源**并自动同步 `initial_slot = N`。
  - `_expanded(commands, initial_slot)` 输出自包含展开脚本：固定带 `@{initial_slot} ` 前缀（例如 `@1 3 e q r ...` 或 `@3 e q r ...`），保证复制、写回和 CLI 复现不丢初始站场。
  - CLI `ap-workbench rotation` 同步补齐 `--initial-slot`（当 `--script` 未带 `@N` 时生效）。
- **编辑器同步与修复**（[RotationPage.tsx](../../web/src/features/rotation/RotationPage.tsx)）：
  - 保留「初始站场」下拉框，但改为脚本头部 `@N` 的双向同步语法糖：从脚本解析当前有效初始槽位；用户切换下拉框时直接更新脚本开头的 `@N` 前缀，并**同步清空 `combo_insertions`**（修复现存切换初始站场未清空合击插点的 Bug）。
  - **移除 `Math.min(rotation.initial_slot, count)` 静默钳制**：若脚本中 `@3` 超出当前编队人数，直接走校验报错并高亮定位，不再悄悄降级导致与对比页行为不一致。

### 0.2 移除奇波伴战 `MANUAL` 模式与队强绑定字段

奇波小技能实机不可手控，后续若逆向出更精确的 AI 触发规则也应扩展为自动调度策略。移除 `MANUAL` 模式可彻底解除 `RotationConfig` 与特定奇波的强绑定：

- **域模型与契约**（[rotation.py](../../src/ap_workbench/domain/rotation.py) · [contracts/rotation.py](../../src/ap_workbench/server/contracts/rotation.py) · [errors.py](../../src/ap_workbench/server/errors.py)）：
  - `KiboAutoSkillMode` 缩减为 `Literal["AUTO_CD", "OFF"]`（保留枚举以便未来扩展其他自动 AI 策略）。
  - 移除 `RotationConfig.kibo_passive_overrides` 字段及其校验逻辑。
  - 移除 `RotationToken.kind` 中的 `"kibo_small"`。
- **词法、引擎与 CLI**（[dsl.py](../../src/ap_workbench/engine/rotation/dsl.py) · [actions.py](../../src/ap_workbench/engine/rotation/actions.py) · [timeline.py](../../src/ap_workbench/engine/rotation/timeline.py) · [cli/main.py](../../src/ap_workbench/cli/main.py)）：
  - 移除 DSL 输入指令 `qs1` / `qs2`（`kibo_small` 词法与校验分支）；**保留** `AUTO_CD` 自动调度器写入并行事件日志的展示动作名 `qs1` / `qs2`。
  - 移除 `timeline.py` 中 `MANUAL` 模式分支与 `kibo_passive_overrides` 叠层覆写逻辑；移除 `actions.py` 中的 `kibo_passive_overrides` 槽位检查。
  - CLI `--auto-skills` 选项缩减为 `("AUTO_CD", "OFF")`。
- **前端与文档**（[RotationPage.tsx](../../web/src/features/rotation/RotationPage.tsx) · [RotationTargetCard.tsx](../../web/src/features/rotation/RotationTargetCard.tsx) · [RotationPass2Panel.tsx](../../web/src/features/rotation/RotationPass2Panel.tsx) · [rotation-dsl.md](../rotation-dsl.md)）：
  - 快捷指令条与指令速查移除 `qs1`、`qs2`；排轴模拟规则下拉框仅保留「按 CD 自动触发」「关闭」，移除「常驻叠层覆写」折叠区与 `stackOptions`。
  - 同步更新 `docs/rotation-dsl.md`、重新生成 `web/src/api/generated.ts`，并更新回归测试（原有“换人不截断奇波脱手命中”的断言改用 `AUTO_CD` 覆盖）。

---

## 1. 在「轴计算」保存定稿轴（按人数分类）

### 1.1 `RotationConfig` 人数归属与结构化结果增强

- **编队人数归属（`slot_count`）**（[rotation.py](../../src/ap_workbench/domain/rotation.py) · [actions.py](../../src/ap_workbench/engine/rotation/actions.py)）：
  - `RotationConfig` 新增 `slot_count: Literal[1, 2, 3] | None = None`。
    - 命令行/单测临时构造未显式传 `slot_count`（为 `None`）时，沿用 `len(team.slots)` 保持兼容。
    - **所有保存的 `rotations` 预设必须显式包含 `slot_count`（1、2 或 3）**；当 `config.slot_count is not None` 且 `config.slot_count != len(team.slots)` 时，引擎（`_commands`）直接抛出清晰错误：`该轴为 {config.slot_count} 人轴，不能用于 {len(team.slots)} 人编队`，**严格禁止不同人数的轴与队伍混用**。
- **结构化合击跳过与敌方架势快照**（[rotation.py](../../src/ap_workbench/domain/rotation.py) · [timeline.py](../../src/ap_workbench/engine/rotation/timeline.py) · [enemy.py](../../src/ap_workbench/engine/combat/enemy.py)）：
  - 新增 `SkippedCombo(Model)`（含 `step_index`、`original_step`、`reason`、`message`），挂载到 `BreakSummary.skipped_combos: list[SkippedCombo]`，不再要求前端解析 `steps[].events_log` 文本。
  - 新增 `EnemyPoiseProfile(Model)`（包含由 `build_enemy` 实算出的 `has_poise`、`base_max_poise`、`poise_taken_mult`、`stage1_combo_ratio`、`critical_break_ratio`、`break_duration_sec`、`enable_dynamic_toughness`、`diminishing_returns`），作为 `RotationPresetSummary` 与 `RotationSummary` 的一部分（或由后端统一计算工具生成），用于精确比对目标架势条是否发生变化。

### 1.2 预设库新增 `rotations` 类别

- **后端预设库**（[presets_repo.py](../../src/ap_workbench/server/presets_repo.py) · [contracts/presets.py](../../src/ap_workbench/server/contracts/presets.py) · [routers/presets.py](../../src/ap_workbench/server/routers/presets.py)）：
  - `PresetKind` 扩展为 `Literal["teams", "heroes", "kibos", "globals", "rotations"]`，按 `presets/rotations/<名称>.yaml` 读写，随 `--presets-dir` 切换，沿用内置/用户分层、命名规则、只读保护与 `create_only` 语义。
  - `_dump_preset` 显式增加 `isinstance(config, RotationConfig)` 分支（避免落入末尾 `else` 误调用 `_integer_global_keys`）。保存时将 `script` 归一化确保带 `@{initial_slot}` 前缀或与 `initial_slot` 一致。
  - 保存校验：要求 `config.slot_count in (1, 2, 3)`；调用 `validate_rotation(config.script, config.initial_slot, config.slot_count)` 确认无语法与槽位越界错误；校验 `combo_insertions` 步位均在 `1..step_count` 内；校验 `config.enemy` 可通过 `build_enemy(config.enemy, registry)` 成功构造。
  - 新增 `RotationPresetDocument` 与 `RotationPresetSummary`，摘要至少包含：`slot_count`（1/2/3）、`initial_slot`、`step_count`、`combo_count`（手排 `f` 数 + 已选 `combo_insertions` 数）、`has_combo`、`enemy_name`、`enemy_level`、`enemy_poise_profile`、`timing_mode`、`crit_mode`、`kibo_auto_skill_mode`、`include_kibo_damage`、`script_preview`。
- **「轴计算」页与 `PresetDrawer` 衔接**（[teamStore.tsx](../../web/src/features/team/teamStore.tsx) · [PresetDrawer.tsx](../../web/src/features/presets/PresetDrawer.tsx) · [RotationPage.tsx](../../web/src/features/rotation/RotationPage.tsx)）：
  - 将当前编辑的 `rotation` 状态提升至共享 Context（如 `teamStore` 或独立的 `RotationProvider`），并在 `PresetDrawer` 增加第 5 个「轴预设」标签页；同时在「轴计算」编辑器顶栏提供快捷「保存 / 载入轴预设」入口直达该标签页。
  - 「轴预设」列表按 **3 人轴 / 2 人轴 / 1 人轴** 分组展示（支持按人数筛选）。
  - 保存定稿轴时，写入当前编队人数 `slot_count = team.slots.length` 以及传给 Pass 2 的完整 `RotationConfig`（含 `@N` 脚本、敌人、已选 `combo_insertions`、计时/暴击/伴战设置）。若已在 Pass 1 将含 `f` 的展开脚本写回编辑器，沿用现有行为清空 `combo_insertions`，避免重复插入。
  - 在「轴计算」页载入轴预设时：若预设 `slot_count !== team.slots.length`，禁止静默钳制，直接阻断载入并提示「该轴为 X 人轴，与当前 Y 人编队不匹配，请先切换为 X 人编队后再载入」（仍允许在抽屉中查看 YAML）。人数一致时完整恢复整份 `RotationConfig`。

---

## 2. 在「伤害对比」一键结算

### 2.1 导航与编队人数分组（禁止不同人数混用）

- 通过 [routes.ts](../../web/src/app/routes.ts)、[App.tsx](../../web/src/app/App.tsx) 和 [TeamBar.tsx](../../web/src/features/team/TeamBar.tsx) 新增第五页「伤害对比」（路径 `/compare`）。
- **按编队人数隔离对比组**：页面顶部提供 `3 人编队 / 2 人编队 / 1 人编队` 切换器（各人数分组独立保留各自的方案列表，切页时保持挂载不丢失）。
  - 当前选中 `N 人编队` 时，轴预设下拉**仅显示 `slot_count === N` 的轴预设**，整队预设下拉**仅显示 `heroes.length === N` 的整队预设**，从源头杜绝不同人数的轴混在同一对比表或混配到不匹配人数的队伍中。
  - 若某已选预设在外部被修改了人数或被删除，该行保留并显式标红报错（如「预设人数不匹配」或「预设已删除」），仅影响该行。
- **与顶部 `TeamBar` 职责隔离**：页面顶部显式提示「本页各方案独立使用所选整队预设（含预设内因子设置），不受顶部当前编队与因子开关影响」。

### 2.2 对比口径控制：差异警示 + 可选统一覆写环境 + Boss 架势条警告

- **建议 1 — 跨行口径不一致警示**：
  - 未开启统一覆写时，以基准行的测试条件为参照；若某方案的**目标敌人 / 等级 / 计时模式 / 暴击口径 / 是否计入奇波伤害**与基准行不一致，在该行展示明显警示徽章（列出差异项，提示对比仅供参考）。
  - 若任一方案为 `crit_mode === "random"`，额外提示随机暴击可能引入波动，建议改用期望/必暴。
- **建议 2 — 可选「统一覆写测试环境」开关**：
  - 提供可选开关（默认关闭，即按各轴预设自带环境结算）。
  - 开启后可复用 [RotationTargetCard.tsx](../../web/src/features/rotation/RotationTargetCard.tsx) 的敌人与模拟规则配置，将所有参与对比的方案统一覆写到同一份 `enemy`、`timing_mode`、`crit_mode`、`kibo_auto_skill_mode`、`ai_gap_sec`、`include_kibo_damage` 后再调用 Pass 2 结算。
- **Boss 架势条不一致警告（`f` 位置不能沿用）**：
  - 当开启统一覆写（或覆写后的敌方参数生效）时，将该轴预设原始目标的 `EnemyPoiseProfile` 与实际结算目标的 `EnemyPoiseProfile` 逐项比对（`has_poise`、`base_max_poise`、`poise_taken_mult`、`stage1_combo_ratio`、`critical_break_ratio`、`break_duration_sec`、`enable_dynamic_toughness`、`diminishing_returns`）。
  - 只要两者**任一项不一致**：
    - 若该轴包含合击（手排 `f` 或 `combo_insertions` 非空），**必须显式弹出醒目警告**：「目标架势条与原轴 Boss 不一致，原 `f` / 合击插点位置不能直接沿用，建议回到轴计算重新规划」；
    - 若该轴不含合击，也给出提示徽章说明「目标架势条已变更，破韧节奏可能与原轴不同」。

### 2.3 一键结算执行与并发管理

- 每行选择一个轴预设与一个整队预设，支持**添加方案、复制当前行、删除行、任意行设为基准**（默认首行）。
- 点击「一键结算」时：
  1. 先按预设名**去重读取**引用的 `rotations` 和 `teams` 预设（避免 N 行重复拉取同一预设）；
  2. 逐行校验人数匹配（`rotation.slot_count === team.slots.length`）并应用可选的统一覆写配置；
  3. 通过受控并发队列（如并发 2～3）依次调用现有 `POST /api/rotation/simulate` 直接执行 Pass 2，**逐行流式展示进度与结果**；
  4. 配合 `AbortController`，重复点击结算、删行或切换人数分组时取消在途请求，防止旧结果覆盖新结果。
- 预设变更同步：当用户在 `PresetDrawer` 中保存、覆盖或删除了 `teams` / `rotations` 预设后，对比页自动刷新下拉列表，并将引用到变更预设的已有结果标为「预设已更新，待重算」。

### 2.4 结果展示与工作流闭环

- **主表字段**：
  - 基准标记、轴预设名、队伍预设名、目标（含等级/木桩或实表敌人名）、口径/架势警示徽章；
  - **总伤**、**相对基准 `Δ总伤 (%)`**（确保 `timing_mode === "step"` 无 DPS 时仍可正常对比）；
  - **实际轴长**、**相对基准 `Δ耗时 (s)`**；
  - **DPS**、**相对基准 `ΔDPS (%)`**（基准失败、基准 DPS 为零或任一方案缺少 DPS 时留空）；
  - **破韧次数 / 破韧窗内伤害占比**；
  - **状态 / 提示**（合击触发与跳过摘要、`RotationResult.warnings`、不兼容或报错信息）。
- **行详情与快捷动作**：
  - 点击任意成功行可展开详情：常规/超限/真伤/奇波伤害分项、各槽位角色/奇波伤害占比、破韧窗口、合击跳过明细（步号 + 原因）。
  - 每行提供**「在轴计算中打开」**按钮：一键将该行的整队预设和轴预设载入工作台并跳转至 `/rotation`，方便回到 Pass 1 重新规划合击插点后另存。
  - 结果区顶部提供**「复制对比表」**（Markdown / TSV），便于直接贴入文档或讨论。

---

## 3. 验收清单

1. **DSL 与 `MANUAL` 清理**：
   - 验证 `@3 e q r` 与 `@1 3 e q r`（及省略前缀的 `3 e q r`）在入场技、退场技和耗时上的语义差异；验证 `@3 3 e`、非法 `@4`、中段 `@2`、超编队 `@3` 均准确报错。
   - 验证 `expanded_script` 携带 `@N` 前缀，复制/写回与 CLI `--initial-slot` 均可无损复现非 1 号位开局。
   - 验证「轴计算」页切换「初始站场」会同步更新脚本 `@N` 并清空 `combo_insertions`，且不再静默钳制超编队槽位。
   - 验证 `MANUAL`、`qs1`/`qs2` DSL 输入指令与 `kibo_passive_overrides` 已彻底移除，`AUTO_CD` 脱手命中回归测试持续通过。
2. **定稿轴预设与人数隔离**：
   - 分别保存并重载带 `combo_insertions` 的原始脚本和已写回含 `f` 的展开脚本（含非 1 号位开局），确认两者均只在指定位置执行一次合击判定。
   - 验证 1 / 2 / 3 人轴按人数保存与分类展示；验证 3 人轴配 2 人队、2 人轴配 3 人队在前端被拦截，在后端 `simulate` 亦显式报错拒绝。
3. **伤害对比页与口径/架势校验**：
   - 验证同人数下「同轴不同队」「同队不同轴」的每行结果与「轴计算」单独跑 Pass 2 完全一致；验证 `step` 模式下总伤及 `Δ总伤` 正常显示、DPS 及 `ΔDPS` 留空。
   - 验证跨行敌人/等级/暴击/计时/奇波伤害口径不同时出现差异警示。
   - 验证开启「统一覆写测试环境」更换不同架势条 Boss 时，含 `f` / 合击插点的轴显式弹出「目标架势条与原轴不一致，原 `f` 位置不能沿用」警告，且合击未触发时通过 `BreakSummary.skipped_combos` 准确展示跳过原因。
   - 验证槽位/动作不兼容、已删除或损坏预设仅标记对应行，其余方案正常结算；验证连续点击结算与切页中断请求无竞态错乱。
4. **契约与工程检查**：
   - 运行后端 `pytest`、`ruff check`，重新生成并校验 `web/src/api/generated.ts`（`npm run check:api`）、前端 `tsc --noEmit` 与 `vite build` 全部通过。

---

## 相关文件索引

- 域模型与引擎：[domain/rotation.py](../../src/ap_workbench/domain/rotation.py) · [engine/rotation/dsl.py](../../src/ap_workbench/engine/rotation/dsl.py) · [engine/rotation/actions.py](../../src/ap_workbench/engine/rotation/actions.py) · [engine/rotation/timeline.py](../../src/ap_workbench/engine/rotation/timeline.py) · [engine/combat/enemy.py](../../src/ap_workbench/engine/combat/enemy.py)
- 服务端与预设库：[server/presets_repo.py](../../src/ap_workbench/server/presets_repo.py) · [server/contracts/presets.py](../../src/ap_workbench/server/contracts/presets.py) · [server/contracts/rotation.py](../../src/ap_workbench/server/contracts/rotation.py) · [server/routers/presets.py](../../src/ap_workbench/server/routers/presets.py) · [server/routers/rotation.py](../../src/ap_workbench/server/routers/rotation.py) · [cli/main.py](../../src/ap_workbench/cli/main.py)
- 前端工作台：[web/src/app/routes.ts](../../web/src/app/routes.ts) · [web/src/app/App.tsx](../../web/src/app/App.tsx) · [web/src/api/client.ts](../../web/src/api/client.ts) · [web/src/features/team/teamStore.tsx](../../web/src/features/team/teamStore.tsx) · [web/src/features/team/TeamBar.tsx](../../web/src/features/team/TeamBar.tsx) · [web/src/features/presets/PresetDrawer.tsx](../../web/src/features/presets/PresetDrawer.tsx) · [web/src/features/rotation/RotationPage.tsx](../../web/src/features/rotation/RotationPage.tsx) · [web/src/features/rotation/RotationTargetCard.tsx](../../web/src/features/rotation/RotationTargetCard.tsx)
- 测试与文档：[tests/unit/test_rotation_dsl.py](../../tests/unit/test_rotation_dsl.py) · [tests/integration/test_rotation.py](../../tests/integration/test_rotation.py) · [tests/api/test_api.py](../../tests/api/test_api.py) · [docs/rotation-dsl.md](../rotation-dsl.md)
