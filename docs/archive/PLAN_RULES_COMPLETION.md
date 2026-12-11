# 全部 4★ 灵子（33 枚）与剩余 70 个奇波因子规则补齐方案

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。
> 本文记录了 2026 年 12 月 8 日的旧冷却模型。当前实现按客户端的有符号属性加总并乘基础冷却。 [技能冷却公式](../formulas.md#技能冷却)

## 目标与范围

一次性补齐 [soulessence_rules.yaml](../../data/rules/soulessence_rules.yaml) 中全部 **33 枚 4★ 灵子** 与 [kibo_rules.yaml](../../data/rules/kibo_rules.yaml) 中全部 **剩余 70 个因子（50 个家族）** 的结构化规则，并同步做极简、直接的引擎/模式扩展，使所有可建模效果在三阶面板与排轴结算中真实生效。

**实施约束**：
- 保持代码简洁克制，**不过度防御、不做复杂向后兼容**；
- 复用现有 `TriggerSpec` / `BuffSpec` / `ConversionSpec` / `ValueRef` 体系，仅补充本批规则真实依赖的最小能力；
- 改动后必须重新执行 `python -m data_loader.build_registry` 更新 `registry/soulessence.json` 与 `registry/kibos.json`，并通过全量 `pytest`。

---

## 一、最小引擎与 Schema 扩展

1. **[engine/models.py](../../src/ap_workbench/domain/effects.py)**
   - `TriggerEvent` 新增 `"on_shield"`。
   - `ConversionSpec.source_owner` 新增 `"partner"`（供 `533803 元气满满` 读取搭档生命值上限）。

2. **[data_loader/schemas.py](../../src/ap_workbench/registry/schema.py)**
   - `EffectRule.target` 放宽为 `TargetScope | CustomTarget`（与 `BuffSpec.target_scope` 对齐，直接支持 `team_kibos` / `team_heroes`）。
   - `KiboRules` 新增 `factors: dict[int, Rule] = Field(default_factory=dict)`，允许按精确 `dna_id` 定义规则（与 `factor_families` 并存，单 ID 优先于家族根），用于处理同名但数值/后缀/持续方式不同的因子（`531053` vs `531159`、`531054` vs `531160`、`532056~532058`、`532065~532067`、`532092~532094`、`533040~533042`）。

3. **[data_loader/build_registry.py](../../src/ap_workbench/registry/compiler/build.py)**
   - `soulessence()`：将覆盖断言升级为全部 4★ 与 5★ 灵子（`r["rarity"] >= 3`，合计 54/54）。
   - `kibos()`：校验 `all(str(i) in dna for i in rules.factors)`；规则查找改为 `rules.factors.get(int(key)) or rules.factor_families.get(family)`；最后断言全部 234 个因子无 `descriptive` 遗漏（`all(r["classification"] != "descriptive" for r in factors.values())`）。

4. **[engine/rotation.py](../../src/ap_workbench/engine/rotation/timeline.py)**
   - `_persistent()`：对带有 `team_unique_key` 的常驻 Buff 去重（同 `team_unique_key` 只产出一次），确保 `不可叠加` 的奇波/全队常驻光环（`533805~533808`、`536006`、`536012`、`536020`、`536022`）在双奇波携带时不重复叠加。
   - `_conditions()` 新增最小条件键：
     - `enemy_type`: `self.enemy.enemy_type == value`（`1` 为首领，用于 `533804 迎难而上`、`533811 遇强则强`）。
     - `target_is_frozen`: `(self.freeze_until > self.t if self.timed else self.freeze_until > 0) == value`（用于 `536013 逐冬`）。
     - `target_has_dot`: `any(item.kind == "fire_burn" for item in self.queue) == value`（用于 `536019 伺机而动`）。
     - `hp_full`: `bool(value)`（纯木桩模式默认满血，用于 `531035 和平主义`；低血 `hp_below` 保持 False）。
     - `actor_actions`: 字典如 `{self: [e], partner: [q]}`，当 `ctx.unit == owner` 匹配 `self` 动作集合、当 `ctx.unit == (owner[0], not owner[1])` 匹配 `partner` 动作集合（用于 `10198 星之种` 单触发器刷新而不双叠）。
   - `_conversion()`：`source` 映射补充 `"partner": (owner[0], not owner[1])`。
   - `_trigger()`：
     - `chance`：若条件含 `chance`，沿用现有确定性 `self.random`（`Random(0)`）掷骰 `self.random.randrange(10_000) < bankers_round(f32_mul(chance, 10_000))`（用于 `533824 幸运`、`536003 狡黠如风`）。
     - `random_one_effect`：若为 `True`，从 `trigger.effects` 中 `self.random.choice(trigger.effects)` 单选一条生效（用于 `533802 捣蛋鬼`）。
     - `max_triggers`：若条件含 `max_triggers`（如 `1`），达到上限后不再触发（用于 `532089 理性`）。
     - 护盾事件触发：紧邻 `heal` 事件派发，当应用 `buff.stage == "special" and buff.stat_channel == "shield"` 时对每个受护盾目标派发 `self._event("on_shield", replace(ctx, unit=owner), target=t)`；并在 `_action_ops` 执行 `state_set == "shield"` 时同样派发 `self._event("on_shield", ctx, target=unit)`（兼容卡塔露护盾与 `10216 耕种之时`）。
   - `_event()`：
     - 若 `condition` 含 `actor_actions` 且包含 `"partner"`，允许 `owner == (ctx.unit[0], not ctx.unit[1])` 响应。
     - 若 `event == "on_shield"`，允许 `owner == target` 响应（配合 `on_field: true` 驱动 `10170 攀高的幼崽`）。
   - `_cast_kibo()`：计算奇波小技能冷却时读取 `skill_cd_down`（若 `cd_eff > 0`，`cooldown = float(f32_div(cooldown, f32_add(1, cd_eff)))`），使 `533805 影响力`、`533809 干脆利落`、`533823 心急如焚`、`533040~533042 灵巧` 在定时排轴中真实缩短奇波小技能 CD。

---

## 二、全部 33 枚 4★ 灵子规则（`sources/soulessence_rules.yaml`）

全部 33 枚 4★ 灵子的 `skillsub_ele_value` 在 1~5 阶均与实表文案 100% 吻合且 `element_id` 跨阶一致，统一用 `{element_id: ...}` 取值。

> 通道约定：单元素增伤/易伤统一优先使用精确元素通道 `elem_dmg_up:<1..9>` / `elem_dmg_down:<1..9>`（无多余元素 tag，确保跨角色/快照视图准确展示且仅命中对应元素；元素编号：`1=火, 2=风, 3=地, 4=木, 5=冰, 6=水, 7=雷, 8=光, 9=暗`）。

| ID | 名称 | 触发与条件 | 效果 / 转化（引用 `element_id`） |
| :--- | :--- | :--- | :--- |
| `10001` | 汁石就是力量 | `on_cast` `{action: z}` | `break_eff` `19004802`, 10s |
| `10008` | 可以吃吗 | `on_consume_mark` `{action: z, elements: [water, wood]}` | `break_eff` `19001108`, 12s |
| `10011` | 功夫是这样的！ | `on_cast` `{action: e, any_element_marks: [earth], min_marks: 2}` | `atk` `stage3_pct` `target: team` `19005303`, 12s |
| `10018` | 飞行试验 | `on_hit` `{action: z, any_element_marks: [thunder], min_marks: 2}` | `elem_dmg_up:7` `target: team` `19004003`, 12s, `stacks: 5` |
| `10044` | 狩猎姿态 | `on_overlimit` `{elements: [fire, wind]}` | `elem_dmg_up:1` `19005503`, 16s |
| `10078` | 星晚的追忆 | `always_in_combat` `{any_element_marks: [thunder], min_marks: 2}` | `dmg_up` `tags: [e]` `19004601` + `dmg_up` `tags: [r]` `19004604` |
| `10084` | 风语之愿 | `on_cast` `{action: z}` | `mastery` `stage3_pct` `19006001`, 6s, `stacks: 4` |
| `10094` | 陪伴 | `on_cast` `{action: e}` | `dmg_up` `tags: [z]` `19006602`, 15s |
| `10095` | 甜点时光 | `on_gain_mark` `{element: wind, after_parry_sec: 5}`, `active: false`（木桩无格挡） | `atk` `stage3_pct` `target: team` `19003203`, 16s |
| `10098` | 此身为枪 | `on_hit` `{action: z}` | `dmg_up` `tags: [z]` `19006702`, 4s |
| `10101` | 归来 | `on_hit` `{action: a}` | `break_eff` `tags: [a]` `19002002`, 4s, `stacks: 5` |
| `10107` | 药草大丰收 | `on_cast` `{action: e}` | `cri_dmg` `target: team` `19003506`, 15s；转化 `max_hp * 19003503 -> team heal (special)` |
| `10120` | 来者何人 | `on_hit` `{element: ice}` | `mastery` `stage3_pct` `target: team` `19009802`, 12s |
| `10121` | 折纸寄情 | 4 条独立 `on_cast`（`a`/`z`/`e`/`r`） | 各给 `elem_dmg_up:2`，分别取 `19005802`/`04`/`06`/`08`，20s，独立计时 |
| `10123` | 桃芳春笺 | `on_overlimit` `{element: wind}` | `elem_dmg_up:2` `19005901`, 12s |
| `10130` | 女仆的疗养日 | `on_hit` `{element: thunder}` | `dmg_up` `tags: [z]` `19002802`, 5s |
| `10132` | 暗中观察 | `on_heal` `{recipient: active_hero}` | `atk` `stage3_pct` `19004303`, 8s |
| `10149` | 失控飞行 | `always_in_combat` `{observe: mark_acquired, on_field: true, element: fire}` | `mastery` `stage3_pct` `target: team` `19002202`, 24s |
| `10155` | 恶作剧前奏 | `on_hit` `{action: a}` | `elem_dmg_up:1` `19002502`, 5s, `stacks: 5` |
| `10170` | 攀高的幼崽 | `on_shield` `{on_field: true}` | `atk` `stage3_pct` `target: team` `19007406`, 20s |
| `10175` | 一点都不痛 | `on_heal` `{action: r, recipient: active_hero}` | `atk` `stage3_pct` `19001402`, 20s |
| `10197` | 安睡吧，宝贝 | `always_in_combat` | `dmg_up` `target: partner` `19007702` |
| `10198` | 星之种 | `on_cast` `{actor_actions: {self: [e], partner: [q]}}` | `elem_dmg_up:1` 给 `self` 与 `partner` 各一条，`19007602`, 8s |
| `10200` | 未来之星 | `on_cast` `{action: e}` | `atk` `stage3_pct` `target: team` `19009602`, 15s, `stacks: 2` |
| `10216` | 耕种之时 | `on_cast` `{action: starlink}` | 转化 `max_hp * 19007805 -> team shield (special)` |
| `10217` | 编织温暖 | `on_hit` `{subject: damage_receiver}` | `def_` `stage3_pct` `19011402` + `suffer_heal_up` `19011403`, 8s |
| `10222` | 拉锯！战！ | `on_enter` `{cooldown_sec: 12}` | `atk` `stage3_pct` `19011802`, 15s |
| `10223` | 嘟噜的自我修养 | `on_heal` `{cooldown_sec: 6}` | `energy_restore` `stage: special` `19011502`（`unit: bp` -> `1.6..3.2`） |
| `10224` | 加大火力 | `on_cast` `{action: e}` | `break_eff` `19011702`, 16s |
| `10225` | 美味稍等片刻 | `on_consume_mark` | `atk` `stage3_pct` `target: team` `19011602`, 24s |
| `10248` | 精打细算 | `on_cast` `{action: z}` | `elem_dmg_up:3` `19009402`, 5s, `stacks: 4` |
| `10252` | 今日风平浪静 | (1) `on_cast` `{action: e}`；(2) `on_cast` `{action: r, has_buff: 今日风平浪静·攻击}` | (1) `atk` `stage3_pct` `target: team` `19012802`, 15s, `notes: 今日风平浪静·攻击`；(2) `dmg_up` `target: team` `19012804`, 15s |
| `10253` | 星之意志 | `always_in_combat` `{observe: mark_acquired, on_field: true}` | `energy_restore` `stage: special` `19010221`（`unit: bp` -> `1.6..3.2`） |

---

## 三、全部剩余 70 个奇波因子规则（`sources/kibo_rules.yaml`）

### 数值来源重要核查结论

实表逐条核对发现：
- **50 个因子** 的 `skillsub_ele_value` 与游戏当前 `skillDescribe` 完全一致，继续用 `{element_suffix: ...}` 或 `{element_id: ...}` 查表；
- **13 个重做过的因子** 的 `skillsub_ele_value` 残留旧版过期参数（例如 `533820 越战越勇` 实表残留 `120` 即 1.2%，而当前游戏文案与实测均为 `10%`；`533813 幸运星` 残留 `1000`，当前为 `59点`；`536014 恋雪` 残留 `-5000`，当前为 `20%`），这 13 个因子**必须以当前实装文案数值为准**并在 YAML 注释标明旧表偏差；
- **5 个纯冷却/充能静态因子**（`533809`、`533823`、`533040~533042`）在 `skillsub_attrup` 与 `skillsub_ele_value` 均为空，使用 `kind: static` 写入 `attr_id: 118`（及 `105`）；
- **2 个因子**（`532066`、`532067` 无私·优良/卓越）的 `skillsub_ele_value` 仅含 `break_eff`，缺 `-2%` 自身双暴减益，按精确值补齐。

### 1. 15 个 6★ 彩虹自由因子

| ID | 名称 | 建模方式 |
| :--- | :--- | :--- |
| `533802` | 捣蛋鬼 | `always_in_combat` `{interval_sec: 10, random_one_effect: true}`：3 选 1 敌方减益 16s（`def_` `stage3_flat` `-480` `unique: dna_533802_def` / `atk` `stage3_flat` `-260` `unique: dna_533802_atk` / `all_elem_dmg_down` `-0.10` `unique: dna_533802_vuln`；注：ele_value `-70/-200/-100` 为旧值） |
| `533803` | 元气满满 | `always_in_combat` `{interval_sec: 8}`：转化 `self.max_hp * suffix:2 -> self heal (special)` + `partner.max_hp * suffix:2 -> partner heal (special)` |
| `533804` | 迎难而上 | `always_in_combat` `{enemy_type: 1}`：`break_eff` `+0.52`（注：ele_value `500` 为旧值） |
| `533805` | 影响力 | `always_in_combat`：`skill_cd_down` `target: team_kibos` `0.10` `unique: dna_533805_cd` + `dmg_up` `target: team_kibos` `tags: [q]` `0.20` `unique: dna_533805_q_dmg`（注：ele_value `-400/300` 为旧值） |
| `533806` | 慧眼无双 | `always_in_combat`：`cri` `target: team_kibos` `0.08` `unique: dna_533806_cri` + `cri_dmg` `target: team_kibos` `0.20` `unique: dna_533806_cri_dmg`（注：ele_value `360/720` 为旧值） |
| `533807` | 第六感 | `always_in_combat`：`all_elem_dmg_up` `target: team_kibos` `suffix:1` `unique: dna_533807_up` + `all_elem_dmg_down` `target: team_kibos` `suffix:10` `unique: dna_533807_down` |
| `533808` | 领袖风范 | `always_in_combat`：`atk` `stage3_pct` `target: team_kibos` `0.09` `unique: dna_533808_atk` + `dmg_up` `target: team_kibos` `0.125` `unique: dna_533808_dmg`（注：ele_value `140/200` 为旧值） |
| `533809` | 干脆利落 | `kind: static`，`static: [{attr_id: 118, value: 1000}, {attr_id: 105, value: 1100}]` |
| `533811` | 遇强则强 | `always_in_combat` `{enemy_type: 1}`：`dmg_up` `0.25`（注：ele_value `1000` 为旧值） |
| `533812` | 狂野心性 | (1) `always_in_combat`：`dmg_up` `tags: [q]` `0.375`（注：ele_value `1500` 为旧值）；(2) `on_cast` `{action: q}`：`hp_cost_current_ratio` `stage: special` `suffix:2`（`-0.04`） |
| `533813` | 幸运星 | `on_cast` `{action: q}`：`mastery` `stage3_flat` `59`, 10s（注：ele_value `1000` 为旧值） |
| `533817` | 灵巧聪慧 | `on_hit`：`all_elem_dmg_down` `target: enemy` `suffix:2`（`-0.15`）, 10s, `unique: dna_533817_vuln`（同源敌方减益刷新不叠加） |
| `533820` | 越战越勇 | `on_cast`：`cri_dmg` `target: partner` `0.10`, 10s, `stacks: 5`（注：ele_value `120` 为旧值） |
| `533823` | 心急如焚 | `kind: static`，`static: [{attr_id: 118, value: 2100}]` |
| `533824` | 幸运 | `on_cast` `{chance: 0.30}`：`mastery` `stage3_pct` `suffix:2` + `cri_dmg` `suffix:3`, 10s |

### 2. 9 个多阶因子家族（27 个 3★~5★ 因子）

| 家族 / ID | 名称 | 建模方式 |
| :--- | :--- | :--- |
| `532056` / `532057` / `532058` | 利落·普通/优良/卓越 | 按 `factors:` 逐 ID：`always_in_combat` `{observe: combat_start}` -> `atk` & `def_` `stage3_pct`, 15s（`532056` 用 `suffix:2/3`，`532057/532058` 用 `suffix:3/4`） |
| `532065` / `532066` / `532067` | 无私·普通/优良/卓越 | 按 `factors:` 逐 ID：`always_in_combat` -> `cri` `-0.02` + `mastery_cr` `-0.02` + `break_eff` `target: team`（`532065` `suffix:3`，`532066/532067` `suffix:1`） |
| `532086` 家族（3 条） | 温柔·普通/优良/卓越 | `factor_families`：`always_in_combat` -> `heal_up` `tags: [q]` `suffix:1` |
| `532089` 家族（3 条） | 理性·普通/优良/卓越 | `factor_families`：`on_hit` `{subject: damage_receiver, hp_below: 0.50, max_triggers: 1}` -> 转化 `self.max_hp * suffix:2 -> team heal (special)` |
| `532092` / `532093` / `532094` | 坚韧·普通/优良/卓越 | 按 `factors:` 逐 ID：`always_in_combat` -> `suffer_heal_up` `target: team`（`532092/532093` `suffix:3`，`532094` `suffix:1`） |
| `532095` 家族（3 条） | 不屈不挠·普通/优良/卓越 | `factor_families`：`always_in_combat` `{hp_below: 0.50}` -> `heal_up` `suffix:2` |
| `532098` 家族（3 条） | 耐心·普通/优良/卓越 | `factor_families`：`on_cast` -> `heal_up` `suffix:2`, 10s, `stacks: 5` |
| `532101` 家族（3 条） | 博爱·普通/优良/卓越 | `factor_families`：`on_cast` `{action: q}` -> 转化 `self.max_hp * suffix:2 -> team heal (special)` |
| `533040` / `533041` / `533042` | 灵巧·普通/优良/卓越 | 按 `factors:` 逐 ID：`kind: static`，`static: [{attr_id: 118, value: 840 / 1260 / 1680}]` |

### 3. 16 个 5★ 专属先天因子（`536001..536028`）

| ID | 名称 | 建模方式 |
| :--- | :--- | :--- |
| `536001` | 星光引力 | `on_cast` `{action: q}` -> `sp_get_up` `suffix:2`, 16s |
| `536003` | 狡黠如风 | `on_hit` `{chance: 0.05}` -> `def_` `stage3_pct` `target: enemy` `suffix:2`, 10s, `unique: dna_536003_def_down` |
| `536005` | 萌萌甜心 | `on_cast` `{action: q}` -> `cri` `suffix:2`, 30s, `stacks: 5` |
| `536006` | 好运常在 | `always_in_combat` -> `cri_dmg` `target: team` `suffix:2`, `unique: dna_536006_cri_dmg` |
| `536009` | 应天而行 | `always_in_combat` `{has_weather: true}`, `active: false`（木桩无天气）-> `atk` `stage3_pct` `0.20`（注：ele_value `100` 为旧值） |
| `536012` | 丰穗仁心 | `always_in_combat` -> `suffer_heal_up` `target: team` `suffix:1`, `unique: dna_536012_suffer_heal` |
| `536013` | 逐冬 | `always_in_combat` `{target_is_frozen: true}` -> `dmg_up` `suffix:2` |
| `536014` | 恋雪 | `on_hit` `{action: q}` -> `elem_dmg_down:5` `target: enemy` `-0.20`, 16s, `unique: dna_536014_ice_vuln`（注：ele_value `-5000` 为旧值） |
| `536016` | 雷暴使者 | `always_in_combat` `{observe: mark_acquired, element: thunder}` -> `atk` `stage3_pct` `suffix:1`, 16s |
| `536017` | 无拘无束 | `always_in_combat` -> `elem_dmg_up:2` 给 `self` 与 `partner` 各一条，`suffix:1` |
| `536019` | 伺机而动 | `always_in_combat` `{target_has_dot: true}` -> `dmg_up` `suffix:1` |
| `536020` | 炽阳 | `always_in_combat` -> `elem_dmg_up:1` `suffix:1` `unique: dna_536020_fire` + `cri` `suffix:2` `unique: dna_536020_cri` + `atk` `stage3_pct` `suffix:3` `unique: dna_536020_atk`（均 `target: team`） |
| `536021` | 冰火交融 | (1) `always_in_combat` `{has_mark: fire}` -> `cri` `0.07`；(2) `always_in_combat` `{has_mark: ice}` -> `atk` `stage3_pct` `0.07`（注：ele_value `500/500` 为旧值） |
| `536022` | 月华 | `always_in_combat` -> `elem_dmg_up:8` `target: team` `0.20`, `unique: dna_536022_light`（注：ele_value `1000` 为旧值） |
| `536027` | 无坚不摧 | `on_hit` -> `break_eff` `suffix:2`, 10s, `stacks: 5` |
| `536028` | 顽强斗志 | `always_in_combat` `{hp_below: 0.50}` -> `atk` `stage3_pct` `suffix:2` |

### 4. 12 个 1★~2★ 负面自由因子（`531019..531160`）

| ID | 名称 | 建模方式 |
| :--- | :--- | :--- |
| `531053` | 鲁莽（15s） | 按 `factors:`：`always_in_combat` `{observe: combat_start}` -> `def_` `stage3_flat` `{element_id: 53105301, unit: flat}`, 15s |
| `531159` | 鲁莽（常驻） | 按 `factors:`：`always_in_combat` -> `def_` `stage3_flat` `{element_id: 53115901, unit: flat}` |
| `531054` | 冲动（15s） | 按 `factors:`：`always_in_combat` `{observe: combat_start}` -> `def_` `stage3_flat` `{element_id: 53105401, unit: flat}`, 15s |
| `531160` | 冲动（常驻） | 按 `factors:`：`always_in_combat` -> `def_` `stage3_flat` `{element_id: 53116001, unit: flat}` |
| `531067` | 用力过猛 | `on_cast` `{action: q}` -> `atk` `stage3_pct` `{element_id: 53106702}`, 8s |
| `531123` | 恐惧 | `always_in_combat` -> `atk` `stage3_pct` `{element_id: 53112301}` |
| `531019` | 心理阴影 | `on_hit` -> `all_elem_dmg_up` `{element_id: 53101903}`, 8s, `stacks: 5` |
| `531035` | 和平主义 | `always_in_combat` `{hp_full: true}` -> `cri` `{element_id: 53103502}` |
| `531068` | 后遗症 | `on_cast` `{action: q}` -> `all_elem_dmg_up` `{element_id: 53106803}`, 8s |
| `531069` | 脱力 | `on_cast` `{action: q}` -> `cri` `{element_id: 53106902}`, 8s |
| `531096` | 节能模式 | `on_hit` `{on_kill: true}`, `active: false`（木桩无击杀）-> `all_elem_dmg_up` `{element_id: 53109603}` |
| `531124` | 虚张声势 | `always_in_combat` -> `all_elem_dmg_up` `{element_id: 53112402}` |

---

## 四、验收标准

1. `python -m data_loader.build_registry` 零报错编译通过，更新 `registry/soulessence.json` 与 `registry/kibos.json`；
2. 4★+5★ 灵子覆盖率 `54/54`（33/33 4★ + 21/21 5★），奇波因子覆盖率 `234/234`（`descriptive == 0`）；
3. 预设 `presets/teams/小玉超限.yaml` 面板构建与排轴零告警，且 `灵巧聪慧`（敌方全属性易伤 15%，双奇波刷新不双叠）与 `未来之星`（施放 E 叠层全队攻击力加成）真实进入结算；
4. 补充针对性单测与排轴回归测试，覆盖上述全部新引擎原语与代表性 4★ 灵子/奇波因子，`pytest tests/ -q` 全绿。
