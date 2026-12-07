# Phase 3 小步骤实施子计划（纯木桩两步式排轴引擎 `rotation.py` + 两层动作库 + 首批样板配队闭环）

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> **所属课题**：[总实施方案 PLAN.md](PLAN.md) ｜ [Phase 0 & Phase 1 子计划](PLAN_PHASE0_PHASE1.md) ｜ [Phase 2 子计划](PLAN_PHASE2.md) ｜ [前端子计划](PLAN_FRONTEND.md)
> **当前状态**：✅ **全部完成**（Schema `4.0.0` 共 8 份注册表，全量 165 项单测通过，夏儿破韧 / 纯直伤 6 金样板队实跑闭环）
> **工作目录**：工作台仓库（全部新建与修改仅限于本目录，严禁改动仓库其他目录）
> **数据与参考基线**：
> - 上游只读表源：`tables_lua/*.tsv`（严禁读取 `tables_all/`）+ `tables_csv/*.csv`
> - 机制基线：《蓝原数据机制导论.pdf》（v2.16）
> - 实战配队参照：《夏尔配队.png》 与 《强度榜前瞻02逐字稿》
> - 运行环境：系统 Python 3.10（`numpy`、`pydantic` v2、`pyyaml`、`pytest`、`fastapi`）

---

## 0. 工程纪律与范围边界（开工必读）

1. **禁止过度防御**：
   - 信任 Pydantic v2（`Model` 已全局 `extra="forbid"`）与 `build_registry.py` 编译期强校验，不写冗余 `try/except`、无意义 fallback 链、重复判空或复杂抽象类体系。
   - 代码保持与 Phase 0/1/2 一致的紧凑精炼风格：清晰数据结构 + 直白纯函数/状态推进函数。
2. **不做复杂向后兼容**：
   - `SCHEMA_VERSION` 直接从 `"3.0.0"` 升级为 `"4.0.0"`（`Literal["4.0.0"]`），**禁止**保留 `"3.0.0"` 兼容层或旧字段别名。
   - `REGISTRIES` 直接扩为 8 份（新增 `"actions"`），同步直接更新 `tests/test_phase0_phase1.py`、`tests/test_api.py`、`README.md` 与 `docs/PLAN.md`。
3. **严格守住 Phase 3 范围**：
   - **只做**纯木桩模式（不含弹刀 `p` / 闪避 `d`、暂不做 CD/能量合法性拦截；`ValidatorHook` 仅留简单可插拔回调签名，不做 Phase 4 功能）。
   - **不修改** `web/` 下任何 React 前端代码；`/api/rotation/validate` 委托至 `engine/rotation.py`（消除双份词法器），并在前端按钮尚未接入前保持 `engine_ready: False` 以避免启用无点击事件的占位按钮；同步新增 `/api/rotation/preprocess`、`/api/rotation/simulate`、`/api/rotation/compare-factors` 薄接口。
4. **复用 Phase 1 & Phase 2，严禁重造轮子**：
   - 全部一/二阶面板与触发器来自 `engine/aggregator.py`（`build_team`）；
   - 全部第三阶求值、二阶属性转化、三轨伤害、双轨削韧、动态韧性与敌人构建必须直接调用 `engine/core_calc.py`；
   - 角色/奇波动作蓝图中的技能倍率优先引用 `heroes.json` / `kibos.json` 实表 `skill_id`（随配置等级动态取数），杜绝脱离实表的硬编码。

---

## Step P3-1：两层动作库源码与 `registry/actions.json` 编译（Schema `4.0.0`）

- **新增源码文件**：
  - `sources/common_actions.yaml`（全局通用动作库与兜底耗时）
  - `sources/heroes_actions/*.yaml`（首批 **12 名核心角色**，星临者男女 `199001`/`199002` 共用蓝图）
  - `sources/kibos_actions/*.yaml`（首批 **9 只核心奇波** 并行时间轴蓝图）
- **更新源码与编译文件**：
  - `sources/kibo_rules.yaml`（补齐 `500364` 阿玛尔蒂亚固有特性 `5101607` 层浪 + 主动技 `50036401` 辉光甘泉、`500558` 黑白无安特性 `5101317` 全队暴率 +9.5% + 主动技 `50055801`、`500260` 萝冠灵狐特性 `5101111` + 主动技 `50026001`、`500206` 驮驮龙主动技 `50020601` 规则）
  - `data_loader/schemas.py`（`SCHEMA_VERSION = "4.0.0"`、`REGISTRIES` 增 `"actions"`、新增 `ActionRecords` 及动作蓝图编译期 Pydantic 校验模型）
  - `data_loader/build_registry.py`（编译 `actions.json`，校验所有 `hero_id`、`pet_id`、`skill_id`、`attr`/channel 引用合法；将 `sources/common_actions.yaml` 与 `heroes_actions/*.yaml`、`kibos_actions/*.yaml` 的哈希写入 `source_hashes`）

### 1. 两层动作蓝图简洁 Schema
- **命中段 `HitBlueprint`**：
  - `t: float`（相对起手时间偏移，秒）
  - `detached: bool = False`（脱手标志：提前取消动作或切人后已出手段仍保留至并行队列）
  - `element: Element`（缺省继承角色/奇波主元素）
  - `scaling_stat: Literal["atk", "def_", "max_hp", "mastery"] = "atk"`
  - 倍率来源（二选一，简洁直接）：
    - `skill_ref`: `{skill_id: int, display_index: int = 0, share: float = 1.0}`（运行时读取该角色当前 `skill_levels[skill_id]` 在 `heroes.json`/`kibos.json` 中的 `display_multipliers[display_index]` 乘 `share`，自动随技能等级缩放！）
    - `mult: float`（直接指定倍率，用于如夏儿投枪隐藏分支/固定系数或单测）
  - `branches: list[BranchOverride]`（可选条件倍率替换，如夏儿 `z2` 第 3 段投枪按「水/光印记 >= 2」+「勇毅 8s 标记」切换 A/C/B 三档基础倍率，及佩佩 `r` 条件地伤）
  - `track: DamageTrack = "normal"`
  - `tags: tuple[str, ...]`（如 `("a", "water")`、`("z", "light")`、`("e", "thunder")`、`("r", "dark")`、`("c", "thunder")`、`("q", "water")`）
  - `poise_mult: float = 0.0`（轨 A 技能削韧倍率，如 `0.2083` / `1.40`）
  - `mark_add: dict[Element, int]`（本段命中产印，如 `{water: 1}`，或 `copy_last_mark: int = 0` 支持星临者复制全队上次印记）
  - `mark_consume: list[MarkConsumeOp]`（`{elements: [Element, ...], max_count: int, trigger_overlimit: bool = True, apply_pursuit: bool = False}`，破坏角色耗印自动叠「乘胜追击」）
  - `heal: bool = False`（命中/起手是否派发 `on_heal` 事件，用于联动【愈伤的慈悲 4pc】与璐璐卡【萨满的祈愿】）
- **原子动作 `ActionBlueprint`**：
  - `full_duration: float`
  - `cancel_to: dict[str, float]`（键为后继动作大类 `a / z / e / r / swap / c`，未填回退 `full_duration`）
  - `preserve_combo: bool = False`（是否保留当前角色 `combo_step`）
  - `repeat_unit_duration: float | None = None`（用于 `a*N` / `z*N` 连续段数展开）
  - `hits: list[HitBlueprint]`
  - `buff_ops: list[ActionBuffOp]`（在 `at: "cast" | "hit_last" | "end"` 施加静态 `BuffSpec`、二阶 `ConversionSpec` 或状态标记 `state_set / state_add / state_clear`，如夏儿 8s 勇毅、红宝石弹药/红温、佩佩 15s 阴阳聚气、兰香子木棺 0~3 级、卡塔露 24s 护盾）
- **专用衔接覆写 `TransitionOverride`**：
  - `prev: str`（动作名或大类，如 `e` / `intro` / `a2` / `a3`）
  - `next: str`（如 `z` / `a`）
  - `override_action: str | None = None`（重定向到派生动作如 `z2` / `a5` / `z_fast`）
  - `prev_duration_override: float | None = None`（覆写前动作取消时长）
  - `next_duration_override: float | None = None`（覆写后动作时长，如加速蓄力）
  - `require_state: str | None = None`（可选前置状态条件，如红宝石有弹药时 `e -> a` 派生 `a*`）

### 2. 首批蓝图覆盖范围（全部严格核对实表 `skill_id`）
- **`common_actions.yaml`**：
  - 全局常量：`q_main_duration: 0.01`、`swap_duration: 0.15`、`intro_duration: 0.55`、`cancel_intro_duration: 0.10`、`combo_duration: 1.35`、`default_ai_gap_sec: 0.50`
  - 兜底动作集：`a1..a4`、`z`、`z2`、`a*`、`z*`、`e`、`r`、`intro`、`outro`、`c`（确保其余未单独建模的 11 名角色与任意伴战奇波均可正常排轴推演）。
- **12 位核心角色（`sources/heroes_actions/*.yaml`）**：
  1. **夏儿 (`109002`)**：`a1..a6`（第 6 段获 8s `brave` + 1 水印）、`z`、`z2`（6 段含第 3 段投枪 A/C/B 条件分支与施放后移除 `brave`）、`e`（脱手 920% 光 + 8s `brave` + 天马骑士 +20% 战内攻 16s）、`r`（2888% 光 + 1 光印 + 8s `brave`）、`intro`（踏波 520% 光 + `intro -> a` 派生 `a5`）、`c`（80% 光）
  2. **姬瑟贝露 (`112001`)**：`a1..a5`、`z`/`z2`/`z3`（`e/intro -> z` 派生 `z2`）、`e`（620% 雷 + 1 雷 1 暗印，脱手）、`r`（2120% 雷，高削韧，耗至多 2 雷/暗印叠趁胜追击 + 全队战内攻 +30% 15s）、`intro`、`c`（1800% 雷高倍率破坏合击）
  3. **兰香子 (`101014`)**：`a1..a4`、`z`、`e`（270% 冰 + 1 冰印 + 召唤/升级木棺 + 鼓起勇气二阶超限转化全队全属伤，每层 5%+mastery/240 上限 10% 叠 3 层 24s + 脱手每 3s 魄影）、`r`（328% 暗 + 300% 冰 + 木棺升 2 级 + 2 暗印 + 全队通伤 +30% 24s）、`outro`（离场 162% 冰 + 1 冰印 + 木棺升 1 级）、`c`
  4. **璐璐卡 (`108002`)**：`a1..a3`、`z`（`a3/e -> z` 加速蓄力产 1 水印 + 敌方减防 -20% 24s）、`e`（320% 水 + 10s 智慧之灵二阶生命转全队暴率 `10% + hp/1600` 上限 20%）、`r`（300% 水 + 耗 1 水/冰印 + 全队暴率 +20% 24s）、`outro`（离场 12s 每 2s 治疗触发 `on_heal` + 萨满的祈愿二阶生命转全队暴伤 `15% + hp/1000` 上限 30% 24s）、`c`
  5. **佩佩 (`101008`)**：`a1..a4`、`z`、`z*`（阴阳聚气下 4 段地+光强化重击 + 被动侠气纵横每命中 +8% 防穿叠 3 层 15s）、`e`（地+光 + 1 地印 + 15s 阴阳聚气）、`r`（地+光 + 1 地印 + >=2 地/光印时地伤 +30% + 15s 阴阳聚气）、`intro`（500% 地 + 1 地印）、`c`
  6. **红宝石 (`103002`)**：`a1..a3`、`a*`（强化普攻每枪耗弹药 + 叠「红温」暴率 +4% & 普攻 +4% 最多 6 层 22s）、`z`、`e`（286% 火 + 耗 1 火印补 12 弹药，`e -> a` 派生 `a*`）、`r`（2424% 火 + 耗 1 雷 1 火印 + 6 层红温 + 无限弹药）、`intro`（480% 火 + 耗 1 雷印补 12 弹药）、`c`
  7. **阿比 (`107003`)**、`a1..a4`/`z`/`z2`/`z3`/`e`/`r`（水破坏耗水印叠趁胜追击）/`intro`/`c`（高倍率破坏合击）
  8. **法兰塔 (`111001`)**、`a1..a4`/`z`/`z2`/`e`/`r`（风破坏耗风印叠趁胜追击 + 全队暴伤拐）/`intro`/`c`（高倍率破坏合击）
  9. **诺诺 (`199003`)**、`a1..a5`/`z`（`e/r -> z` 派生三段蓄力 + 铛铛铛全队攻 +15% 24s）/`e`（420% 地 + 1 地印，脱手）/`r`（1400% 地，耗至多 3 地印叠趁胜追击）/`intro`/`c`（1200% 地）
  10. **卡塔露 (`108005`)**、`a1..a3`/`z`/`e`（防御倍率地伤 + 有盾耗 1 火/地印敌方通伤易伤 +10% 24s + 1 地印）/`r`（防御倍率地伤 + 1 地印 + 24s 护盾）/`outro`（防御倍率地伤 + 有盾时二阶防 20% 转主控固攻 24s）/`c`
  11. **艾妮丝 (`112002`)**、`a1..a3`/`z`/`z2`/`e`（272% 光 + `on_heal` + 1 光印 + 全队攻 +8% 24s）/`r`（560% 光 + 20s 持续治疗 + 耗 1 光/地印全队重击 +15% 24s）/`outro`（主控攻 +8% 24s）/`c`
  12. **星临者（女 `199001` / 男 `199002`）**：`a1..a5`/`z`（派生重击辉映全队防穿 +10% 24s）/`e`（270% 无 + 全队防穿 +10% 24s + 敌全属易伤 +10% 24s + 复制 1 枚上次印记）/`r`（780% 无 + 复制 1 枚印记）/`outro`（复制 1 枚印记 + 全队攻 +10% 24s）/`c`
- **9 只核心奇波（`sources/kibos_actions/*.yaml`）**：
  - `500364` 阿玛尔蒂亚（`q` 辉光甘泉全队水/光伤 + 治疗；`small_skills` 激射水流 4s CD / 连环水柱 26s CD 脱手多段驱动层浪 `on_hit`；`break_skill` 辉光急流）
  - `500206` 驮驮龙（`q` 震地回响光伤 + 全队攻 + 1 光印；`small_skills` 508022/508051；`break_skill` 50020604）
  - `500558` 黑白无安（`q` 摄灵领域暗伤 + 全队暴伤 + 1 暗印；`small_skills` 509005/509002；`break_skill` 50055803）
  - `500260` 萝冠灵狐（`q` 萝冠之息木伤 + 全队暴率 + 1 木印；`small_skills` 505133/505031；`break_skill` 50026004）
  - `500001` 迅狼、`500044` 浮蝶、`500168` 霆羽兽、`500042` 角斗蜥、`500134` 加杜。

---

## Step P3-2：排轴 DSL 解析与 Phase 3 契约模型（`engine/models.py` + `engine/rotation.py`）

### 1. Phase 3 精简数据模型（追加至 `engine/models.py`）
- `TimingMode = Literal["timed", "step"]`
- `KiboAutoSkillMode = Literal["AUTO_CD", "OFF", "MANUAL"]`
- `RotationConfig(Model)`：
  - `script: str = Field(max_length=16_000)`
  - `initial_slot: int = Field(default=1, ge=1, le=3)`
  - `enemy: EnemyBuildConfig = Field(default_factory=EnemyBuildConfig)`
  - `timing_mode: TimingMode = "timed"`
  - `kibo_auto_skill_mode: KiboAutoSkillMode = "AUTO_CD"`
  - `ai_gap_sec: Float32 = 0.50`
  - `include_kibo_damage: bool = True`
  - `crit_mode: CritMode = "expected"`
  - `combo_insertions: list[int] = Field(default_factory=list)`（在哪些原始步位后插入 `c`）
  - `kibo_passive_overrides: dict[int, dict[str, int]] = Field(default_factory=dict)`（`MANUAL` 模式可选常驻层数覆写，如 `{1: {"层浪": 10}}`）
- `RotationToken`、`ActiveBuffView`（含 `op` 与 `remaining_sec`）、`ParallelEventRecord`、`AnnotatedStep`、`ComboInsertPreview`、`ComboWindow`、`PreprocessReport`、`HeroStepView`、`KiboStepView`、`EnemyStepView`、`StepSettlement`、`StepSnapshot`、`BreakSummary`、`UnitDamageShare`、`RotationSummary`、`RotationResult`、`RotationFactorComparison`（结构对齐 [PLAN.md §6.5](PLAN.md)，字段平铺不嵌套多余包装）。

### 2. 统一 DSL 解析与校验（`engine/rotation.py` + `api/rotation.py`）
- 支持符号：`1/2/3`（含 `1!` 显式截断入场；且切人后紧跟 `r` 自动 `cancel_intro=True`）、`a` / `a1..a6` / `a1-6` / `a*` / `a*N`、`z` / `z2` / `z*` / `z*N`、`e`、`r`、`q` / `q1..q3`、`qs1` / `qs2`（可选显式触发当前在场奇波小技能）、`c`、`w(t)`（非负秒数）、`#` 行注释。
- 严格拦截：重复切至当前槽位（`11`/`22`/`33` 及首指令等于 `initial_slot`）、超编队槽位、`a7`/`z*0`/`w(-0.2)`、非木桩符号 `d`/`p`。
- `api/rotation.py` 直接调用 `engine/rotation.py` 的校验器，避免两份正则维护分叉。

---

## Step P3-3：两层动作展开、`q = 0.01s` 穿透与奇波并行小技能调度（`engine/rotation.py`）

1. **连段状态机与取消/派生解析**：
   - 将 `a1-6` 展开为 `a1..a6` 连续步骤；裸 `a` 依据当前角色 `combo_step` 推进 `a1 → a2 → ...` 并循环；`e / r / swap / c` 重置 `combo_step = 0`（`preserve_combo=True` 时保留）。
   - 查找后继角色动作（**穿透中间任意 `q`/`qs1`/`qs2`**）：
     - 先查当前角色 `transitions`（匹配 `prev`、`next`、`require_state`），可覆写前动作取消时长、重定向后动作名（如 `e -> z` 派生 `z2`、`intro -> a` 派生 `a5`）或覆写后动作时长；
     - 未命中 `transitions` 时，查前动作的 `cancel_to[next_category]`（未填则用 `full_duration`）。
   - 当本步实际耗时 `d < full_duration`：裁剪所有 `not hit.detached and hit.t > d` 的命中段；`hit.detached` 段投递至并行事件队列在 `t_start + hit.t` 结算。
2. **`q = 0.01s` 排序与并行事件队列**：
   - 主轴遇到 `q` / `qN`：推进主时钟 `t_end = t_start + 0.01`，在 `t_start` 触发 `on_cast(q)`（含瞬发 Buff 与二阶转化），并将奇波主动技 `hits[]` 按 `t_start + hit.t` 排入并行队列，同时更新该槽位奇波 `busy_until = max(busy_until, t_start + anim_duration)`。
3. **奇波伴战小技能三档调度（`AUTO_CD` / `OFF` / `MANUAL`）**：
   - `AUTO_CD`：推进步进时间窗 `[t_start, t_end]` 时，仅对当前前台槽位在场奇波检查其 `small_skills`（冷却直接读 `kibos.json["skills"][sid]["cool_down_sec"]`）；当 `t >= max(skill_ready_at, kibo_busy_until + ai_gap_sec)` 时在 `t` 施放小技能（多技能就绪按槽位顺序取其一），将其 `hits[]` 排入并行队列并更新 `skill_ready_at = t + cool_down_sec` 与 `kibo_busy_until = t + anim_duration`；**切人瞬间**清理旧奇波尚未触发的 `not detached` 并行段，保留 `detached: true` 段。
   - `OFF`：完全禁用 AI 自动排程，仅结算手排 `q` 与 `c`。
   - `MANUAL`：不自动排程，响应显式 `qs1`/`qs2` 指令并应用 `kibo_passive_overrides` 常驻层数。

---

## Step P3-4：两步式排轴管线（Pass 1 预处理与合击规划 → Pass 2 伤害结算）

### 1. 共享确定性仿真核心（同一状态机驱动 Pass 1 与 Pass 2）
- 维护全队 3 槽角色 + 奇波静态二阶快照（`TeamStaticSnapshot`）、活跃 Buff 池（支持 `refresh` / `stack` / `unique_team_source` 团队去重）、9 元素印记池（`0..5` 上限 + 光印记 `5.0s` 周期计时器 + `last_gained_mark_element`）、敌方状态（架势/破韧倒计时 `11.0s`/破韧次数/动态韧性 `+60%/次` 上限 10 次/冰控 20s 递减队列/火灼烧 6 跳队列/乘胜追击 0~6 层）、角色状态字典（`brave_until`、`ammo`、`overheat`、`yinyang_until`、`coffin_level`、`shield_until`）。
- 同时间戳确定性微序：`起手 Buff/二阶转化 → 过期清理 → 产印 → 命中伤害/削韧 → 耗印触发超限 → 次生反应 → 收尾 Buff`。
- `timing_mode == "step"` 时时间冻结（不因时长过期 Buff/破韧，仍保留显式触发与叠层，用于手工对表核验）。
- 消费 Phase 1 编译出来的全部有效 `TriggerSpec` 与 `ConversionSpec`（装备 10 套 4pc、词条、灵子 5 阶被动、奇波固有特性、8 槽因子、深渊词条、自定义三阶增益），仅对需要事件匹配的常见条件做简洁求值器（`action/actions`、`element/elements`、`target_is_broken`、`min_marks`、`any_element_marks`、`every_marks_consumed`、`cooldown_sec`、`interval_sec`、`ally_element`/`partner_element`、`consume_buff`、`has_buff`）。

### 2. Pass 1：`preprocess_rotation(team, config, registry=None) -> PreprocessReport`
- 若 `config.combo_insertions` 非空，先将 `c` 插入指定原始步位后生成展开脚本（支持多轮重算）。
- 逐步骤推演 `carried_buffs`、`triggered_buffs`、印记池与调用 `core_calc.calc_skill_poise_damage` 的敌方架势曲线（**不结算血量伤害**）。
- 扫描架势曲线识别全部 `ComboWindow`：
  - `STAGE1_70PCT`（架势首次跌破 `stage1_combo_ratio`，如 `70%` / 祸津丸 `60%` 且未破韧）；
  - `CRITICAL_EXECUTE`（架势跌破 `critical_break_ratio`，如 `27.5%` / `25%` 且未破韧）。
- 对每个窗口内的候选 `after_step`（去重连续合理插点，每窗最多预演全部连续可插步），轻量重跑插 `c` 后的时间线，对比插 `c` 前后各下游步骤的遗留 Buff 存活集合，生成精确的 `broken_buffs_warning` 与 `break_window: [t_start, t_end]`。
- 在濒危态下执行 `c` 时，瞬间清空剩余架势进入 `break_duration_sec`（默认 `11.0s`）破韧瘫痪；破韧结束后按 `calc_dynamic_max_poise` 递增下一管架势上限。

### 3. Pass 2：`simulate_rotation(team, config, registry=None) -> RotationResult`
- 基于定稿轴（含已确认的 `combo_insertions`）逐步骤运行主轨 + 并行轨全事件，逐命中段实时调用 `eval_stage3` 与 `settle_damage` / `calc_overlimit_*` / `calc_skill_poise_damage` 完成精准 `float32` 结算。
- 生成每步完整 `StepSnapshot`（`active_hero_state` 含 `stage1 / stage2 / stage3 / carried_buffs / triggered_buffs`、`kibo_state` 含在场奇波实时三阶与小技能 CD、`enemy_state`、`team_marks_after`、`parallel_events_settled`、`events_log`、`step_settlement`）及整轴 `RotationSummary`（四轨总伤、按角色/奇波归因占比、破韧统计、轴总耗时与 DPS）。
- `compare_rotation_factors(team, config, registry=None) -> RotationFactorComparison`：自动跑 `enable_factors=True` 与 `enable_factors=False` 两遍并汇总总伤/DPS 差值。

---

## Step P3-5：CLI、FastAPI 适配与首批样板配队预设

1. **CLI 子命令（`cli.py`）**：
   - 新增 `rotation` 子命令：
     ```powershell
     python cli.py rotation --preset presets/teams/xiaer_break_6gold.yaml --script "..." [--pass1-only] [--insert-c 8] [--auto-skills AUTO_CD|OFF|MANUAL] [--timing timed|step] [--no-kibo-dmg] [--compare-factors] [--format text|json]
     ```
2. **FastAPI 薄接口（`api/rotation.py` + `api/server.py`）**：
   - `POST /api/rotation/validate`（复用 `engine/rotation.py` 校验器，保持 `engine_ready: False` 直到前端接线）；
   - `POST /api/rotation/preprocess`（返回 `PreprocessReport`）；
   - `POST /api/rotation/simulate`（返回 `RotationResult`）；
   - `POST /api/rotation/compare-factors`（返回 `RotationFactorComparison`）。
3. **首批实战样板预设（`presets/teams/`）**：
   - `xiaer_break_6gold.yaml`（对齐 `夏尔配队.png` 破韧 #01：夏儿 + 阿玛尔蒂亚 / 姬瑟贝露 + 摧锋4 + 驮驮龙 / 兰香子 + 行旅4 + 黑白无安，含实用奇波因子与标准 5★ 装备/灵子）；
   - `xiaer_direct_6gold.yaml`（对齐 `夏尔配队.png` 纯直伤 #01：夏儿 + 阿玛尔蒂亚 / 兰香子 + 行旅4 + 黑白无安 / 璐璐卡 + 愈伤4 + 驮驮龙）。

---

## Step P3-6：回归测试套件与文档更新

- **新建**：`tests/test_rotation_regression.py`
- **更新**：`tests/test_phase0_phase1.py`、`tests/test_api.py`、`README.md`、`docs/PLAN.md`

### 核心验收测试清单（`test_rotation_regression.py`）
1. **DSL 校验与防重**：拦截 `11/22/33`、初始槽重复、超编队、`d`/`p`；验证 `1!` 与接 `r` 截断入场、`a1-6`/`a*12`/`z2`/`z*4`/`q1..q3`/`qs1..qs2`/`w(t)`。
2. **动作库非均匀性与取消裁剪**：`aa ≠ 2a`（段间倍率与取消耗时不同）；`ez ≠ ze`（`cancel_to` 与 `transitions` 不对称）；提前取消裁剪晚于 `t_cancel` 的非脱手段，同时保留 `detached: true` 脱手段在并行队列结算。
3. **`q = 0.01s` 排序与穿透**：`q e` 与 `e q` 产生不同因果（如 `q` 先上 Buff/印记则 `e` 当即吃到）；`a q a` 连段仍推进 `a1 -> a2` 且 `a1` 按 `cancel_to.a` 取消；`e q z` 仍触发 `e -> z` 派生且总时长恰多 `+0.01s`。
4. **奇波 `skillList` 三档调度**：`AUTO_CD` 按实表 `coolDown` 自动触发小技能并驱动阿玛尔蒂亚【层浪】`on_hit` 叠层，切人取消未出手段并保留脱手段；`OFF` 零自动小技能；`MANUAL` 支持 `qs1`/`qs2` 与覆写层数。
5. **9 元素印记池与超限次生反应**：0..5 封顶、光印记 5s 周期伤（缺 `overlimit` 标签）、火超限 6 跳灼烧、水减防、木超限%、雷百穿、光真伤追击、暗全抗降、冰冻结递减、破坏角色耗印叠「乘胜追击」至 6 层（`2.40×`）。
6. **Pass 1 预处理与合击插点闭环**：遗留 vs 触发 Buff 准确拆分、团队唯一 4pc 去重（如双行旅 4pc 不叠加）、识别 `70%` 与 `27.5%` 窗口、插入 `c` 后短 Buff 触发 `broken_buffs_warning`、确认插 `c` 重跑 Pass 1 触发破韧 11s 窗口与动态韧性 `+60%` 递增。
7. **Pass 2 伤害结算与样板队端到端**：手工算例与 `core_calc.py` 误差为 0；`timed` vs `step` 双模式；`xiaer_break_6gold.yaml` 与 `xiaer_direct_6gold.yaml` 整轴跑通并执行 `compare_rotation_factors`（验证破韧 11s 爆发占比、有因子 > 无因子、`AUTO_CD` vs `OFF` 奇波伤害归因、以及 CLI `rotation` 与 FastAPI `/api/rotation/{preprocess,simulate,compare-factors}` 端到端通过）。

### 最终验收命令
```powershell
python cli.py build-registry
pytest tests/ -v
```
全量测试须 **100% 通过**，7+1 份 Schema `4.0.0` 注册表冷加载保持快速稳定。
