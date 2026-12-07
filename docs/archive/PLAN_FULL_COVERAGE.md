# 全量未录入内容补齐方案（多 Codex 并行分工）

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

## 背景与全库缺口盘点

在完成 4★ 灵子（33/33）与奇波因子（234/234）后，全项目剩余未录入内容如下：

1. **角色动作蓝图 `sources/heroes_actions/*.yaml`**：已录 13/23，缺失 **10 名角色**（导致这 10 人回退 `common_actions.yaml`，无产印记、无超限消球、无入场/离场星携技与技能 Buff）：
   - `101010 涂山小玉`、`199008 枫糖`、`107002 米砂`、`101003 寒悠悠`、`101007 芃芃`
   - `102001 莉莉`、`107001 西芙莉雅`、`108001 忒拉拉`、`108003 米蒂`、`109001 末音`
2. **角色星阶规则 `sources/heroes_meta.yaml` `grade_rules`**：已录 1/23（仅寒悠悠），其余 **22 名角色** 的 `1/2/4/6` 阶（`mainSkill != 0`）战斗效果待补。
3. **3★ 灵子 `sources/soulessence_rules.yaml`**：已录 54/77（全部 4★+5★），剩余 **23 枚 3★ 灵子**待补，补齐后达成 77/77 全灵子覆盖。
4. **奇波动作蓝图 `sources/kibos_actions/*.yaml`**：232 只可伴战奇波中已录 9 只，10 只无特技/破韧技占位体与 1 只多技能 Boss 变体（`500538 凶化菜鸡`）维持 fallback，剩余 **212 只常规可伴战奇波** 全部补齐专属动作蓝图。
5. **奇波固有特性与特技效果 `sources/kibo_rules.yaml` `intrinsic_skills`**：已录 13 条，补齐全部可建模 **73 个非空 `property_skills`** 及 **带 Buff/转化/易伤/治疗/护盾/印记等附加效果的 `signature_skills`**。

---

## 并行分工与严格文件所有权（禁止越界写文件）

> **所有并行子代理必须遵守**：
> - **严禁修改 `engine/*.py`、`data_loader/*.py`、`registry/*.json`、`tests/*.py`**；
> - **严禁修改不属于本代理清单的任何文件**；
> - **不过度防御、不做复杂向后兼容**；
> - 使用内存 Python 校验脚本验证自己产出的 YAML 可通过 `schemas.py` / `Compiler` 严格校验，不落盘覆盖 `registry/*.json`（由协调者在全部代理完成后统一重编注册表并跑全量回归）。

| 代理 | 独占文件范围 | 任务目标 |
| :--- | :--- | :--- |
| **H1** | 仅新建 5 个文件：`sources/heroes_actions/{tushanxiaoyu,fengtang,misha,hanyouyou,pengpeng}.yaml` | 补齐涂山小玉、枫糖、米砂、寒悠悠、芃芃完整动作蓝图 |
| **H2** | 仅新建 5 个文件：`sources/heroes_actions/{lili,xifuliya,telala,midi,moyin}.yaml` | 补齐莉莉、西芙莉雅、忒拉拉、米蒂、末音完整动作蓝图 |
| **H3** | 仅修改：`sources/soulessence_rules.yaml`、`sources/heroes_meta.yaml` | 补齐全部 23 枚 3★ 灵子 + 补齐全部 22 名角色 `grade_rules`（1/2/4/6 阶） |
| **K1** | 仅新建：`sources/kibos_actions/<pet_id>.yaml`（`198003 <= pet_id <= 500130`，跳过已有 `500001/500042/500044`） | 补齐第 1 批 71 只可伴战奇波专属动作蓝图 |
| **K2** | 仅新建：`sources/kibos_actions/<pet_id>.yaml`（`500131 <= pet_id <= 500356`，跳过已有 `500134/500168/500206/500260`） | 补齐第 2 批 71 只可伴战奇波专属动作蓝图（含 `500185 森彩灵蝶`、`500313 绒心布里尼` 等） |
| **K3** | 仅新建：`sources/kibos_actions/<pet_id>.yaml`（`500357 <= pet_id <= 501018`，跳过已有 `500364/500558` 及 `500538`） | 补齐第 3 批 70 只可伴战奇波专属动作蓝图（含 `500370 音霸蛙`、`500751 莱朵斯`、`500871 玉鳞玄龙` 等） |
| **K_INS** | 仅修改：`sources/kibo_rules.yaml` 的 `intrinsic_skills:` 节（**严禁改动 `factor_families:` 与 `factors:`**） | 补齐全部可建模奇波 `property_skills`（73 条）与带附加效果的 `signature_skills` |

---

## 统一编写规范与校验硬约束

### A. 角色动作蓝图（H1 / H2）
- 参照既有标杆：[xiaer.yaml](../../data/rules/heroes_actions/xiaer.yaml)、[lanxiangzi.yaml](../../data/rules/heroes_actions/lanxiangzi.yaml)、[luluka.yaml](../../data/rules/heroes_actions/luluka.yaml)、[hongbaoshi.yaml](../../data/rules/heroes_actions/hongbaoshi.yaml)、[katalu.yaml](../../data/rules/heroes_actions/katalu.yaml)。
- 必须严格核对 `registry/heroes.json` 中每名角色的 `skillSystem`、`skill_ids`、各级 `display_multipliers`、中文技能说明（含 `skillSystem[4]` 固有被动技能！），准确录入：
  - `a1..aN`（完整普攻段数）、`z`（及 `z2`/`z3`/`z*`/`z_fast` 若技能含多段蓄力/强化重击）、`e`、`r`、`intro` 或 `outro`（严格按 `skillSystem[3]` 文案「入场时触发」写 `intro`、「离场时触发」写 `outro`！）、`f`、`transitions`；
  - 所有 `mark_add`（产印记）、`copy_last_mark`（若技能复制印记）、`mark_consume`（消印记超限；破坏职业按实表设 `apply_pursuit: true`）、`heal: true`（治疗段）、`buff_ops`（含技能自带与固有被动 `skillSystem[4]` 的 Buff/转化/状态，如涂山小玉「玉未央」「与君结缘」、枫糖「喵喵连击」「喵呜斗志」、米砂「育树之风」、寒悠悠「焰火」「灼灼」「来点好玩的！」、芃芃「连珠拳！」、米蒂「破穹之翼」、忒拉拉「炽腾」「最强猎人」、西芙莉雅「风语/风息」、末音「哈库茵之耀」等）。
- 校验规则：
  - `skill_ref.skill_id` 必须在该角色 `skill_ids` 内，且 `display_index` 在 1~12 级均为合法百分比（通过 `Compiler.has_damage_multiplier`）；
  - 非 `detached` 命中必须满足 `hit.t <= action.full_duration`；
  - `mark_add` / `mark_consume` 不允许 `none`（无属性）；
  - `buff_ops` 的 `stat_channel` / `target_stat` 必须通过 `Compiler.action_channel`（精确单元素推荐 `elem_dmg_up:<1..9>` / `elem_dmg_down:<1..9>`，元素编号 `1=火,2=风,3=地,4=木,5=冰,6=水,7=雷,8=光,9=暗`）。

### B. 3★ 灵子与全角色 `grade_rules`（H3）
- **3★ 灵子（23 枚）**：全部使用 `{element_id: ...}` 对接 `skillsub_ele_value`；单元素增伤用 `elem_dmg_up:<1..9>`；纯木桩无击杀事件的 `10063 屋嘟娃娃` 用 `on_hit` `{on_kill: true}`, `active: false`；`10052 小小木雕` 用 `always_in_combat` `{observe: mark_acquired}`；其余常驻属性用 `always_in_combat`。
- **全角色 `grade_rules`**：
  - 仅允许对 `grade in (1, 2, 4, 6)` 且实表 `mainSkill != 0` 的阶数编写；
  - `grade_rules` 编译时 `level_data = {}`，因此**全部使用字面数值**（禁止 `{element_id: ...}`），与既有 `101003 寒悠悠` 写法保持一致；
  - 能由现有 `TriggerEvent` / `Condition` / `EffectRule` / `ConversionSpec` 直接驱动的效果设为 `active: true`；依赖未建模专用机制或纯数值说明/无木桩触发源的效果可设 `stage: special` 或 `active: false` + 精确 `notes`；
  - 不修改 `heroes_meta.yaml` 的 `heroes:`、`star_gift_templates:` 与既有 `108002` `skill_rules`、`101003` `grade_rules`。

### C. 奇波动作蓝图（K1 / K2 / K3）
- 参照既有标杆：[500044.yaml](../../data/rules/kibos_actions/500044.yaml)、[500206.yaml](../../data/rules/kibos_actions/500206.yaml)、[500364.yaml](../../data/rules/kibos_actions/500364.yaml)。
- 每只奇波文件名为 `<pet_id>.yaml`，字段：`pet_id`, `q`, `small_skills`, `break_skill`。
- 必须严格核对 `registry/kibos.json` + `tables_lua/skill_level.tsv` + `tables_csv/skill_level.csv`：
  - `q.skill_id == row["signature_skills"][0]`，`break_skill.skill_id == row["break_skills"][0]["skill_id"]`，`[s.skill_id for s in small_skills] == [s["skill_id"] for s in sorted(row["small_skills"], key=lambda s: s["slot"])]`；
  - 解析完整中文描述（`skillDescribeDetail` 与 `skillDescribe`），精准填写：
    - 多段攻击与持续领域跳数（如每 0.5s/1s/2s 跳伤或治疗，设 `detached: true`）；
    - 正确的 `scaling_stat`（`atk` / `def_` / `max_hp` / `mastery`）与 `element`（无属性或未写明元素则取技能 `element_code` 或奇波主元素）；
    - 正确的 `skill_ref.display_index`（必须全等级皆为 `%` 数值，通过 `Compiler.has_damage_multiplier`；纯 Buff/治疗/护盾技能无伤害倍率时用 `mult: 0` + `heal: true`/`mark_add`/`buff_ops` 或空 `hits`）；
    - 特技自带的 `mark_add`（产印记）、`mark_consume`（消印记超限）、`heal: true`（治疗）；
    - 合理 `full_duration`（`q` 约 `0.80~1.10s`，`small_skills` 约 `0.65~0.85s`，`break_skill` 约 `0.95s`）、`tags`（`[q, <elem>]` / `[qs1, <elem>]` / `[qs2, <elem>]` / `[f, <elem>]`）与 `poise_mult`（非零伤害段给合理削韧倍率如 `0.20~0.60`，纯治疗/Buff 设 `0`）。
  - 注意：**不要**把已在 `kibo_rules.yaml` `intrinsic_skills` 中通过 `on_cast` 施加的 Buff/转化重复写进 `kibos_actions/*.yaml` 的 `buff_ops`（避免双倍叠加！动作蓝图负责伤害段、`mark_add`、`mark_consume`、`heal`、`poise_mult` 与时序；Buff/转化统一归 `kibo_rules.yaml` `intrinsic_skills` 管理）。

### D. 奇波固有特性与特技附加效果（K_INS）
- **仅编辑 `sources/kibo_rules.yaml` 的 `intrinsic_skills:` 节**，完整保留既有 13 条及全部 `factor_families:` / `factors:`。
- 覆盖范围：
  1. 全部 73 条非空 `property_skills`（跳过 5 条空描述占位如 `500111/520038/520058/520078/10900260`）；
  2. 全部可伴战奇波 `signature_skills` 中包含 Buff / 转化 / 敌方易伤或减防 / 护盾 / 治疗转化 / 冷却或充能 / 特殊状态效果的条目（不含纯伤害或仅在 `kibos_actions` 已建模的单纯 `mark_add`）。
- 严格校验：
  - 每个 `skill_id` 必须真实存在于 `pet.tsv` 的 `signatureSkillList` 或 `fPropertyskillList`；
  - 若使用 `{element_id: ...}`，必须验证该技能**所有带 `description` 的等级（如 Lv1~Lv7）**均唯一存在该 `element_id`；若 `skillsub_ele_value` 缺失/跨级断链/数值与文案不一致，直接从各等级实表或文案提取准确值（或若跨级不变则写字面量并在注释说明）；
  - 不可叠加或同源敌方减益统一加 `unique: kibo_skill_<id>_<key>`；纯木桩无法触发的条件（如受击/低血/免疫异常/纯召唤物数量变化）按现有习惯用 `subject: damage_receiver` / `hp_below` 或 `active: false` + `notes`。
