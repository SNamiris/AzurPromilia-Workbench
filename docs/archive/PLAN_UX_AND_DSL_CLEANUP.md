# 排轴 DSL 精简与工作台默认配置 / 因子效果搜索计划

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> 范围：工作台仓库（后端排轴 DSL + 前端工作台默认项与搜索 + 回归测试）  
> 实现约束：直接按目标形态修改，不过度防御，不做复杂向后兼容。

## 改动清单

### 1. 移除 `q1` / `q2` / `q3`，保留 `q` 与 `qs1` / `qs2`
- **`engine/rotation.py`**
  - `validate_rotation`：保留 `LEXEME` 中的 `(?P<kibo>q[0-9]*)`，但仅接受 `raw == "q"`；遇到 `q1` / `q2` / `q3` 等带数字后缀的奇波主动技直接报语法错误（如 `"奇波主动技仅支持 q"`）。
  - `q` 固定指向当前前台槽位（`token.target_slot = active`、`token.seconds = 0.01`）。
  - 保留 `kibo_small`（`qs1` / `qs2`）解析与执行逻辑不变。
- **`web/src/pages/RotationPage.tsx`**
  - `SHORTCUTS` 移除 `'q1'`、`'q2'`、`'q3'`，保留 `'q'`、`'qs1'`、`'qs2'`。
  - 简化快捷指令槽位禁用判断（仅校验 `1`～`3`）与 Token 槽位归属（直接使用 `token.active_slot`）。
  - 更新「指令速查」文案，移除 `（q1～q3 指定槽）`。
- **测试同步**
  - `tests/test_rotation_regression.py`：在非法符号用例中加入 `q1` / `q2` / `q3`；更新合法语法用例为 `q` + `qs1 qs2`。
  - `tests/test_api.py`：更新 `test_rotation_valid` 与 `test_rotation_invalid`，确认 `q1`/`q2`/`q3` 被拦截且 `qs1`/`qs2` 仍合法。

### 2. 角色选择默认好感改为 10
- **`web/src/lib/defaults.ts`**
  - `newHero(hero)` 将 `favorability` 由 `0` 改为 `hero.has_favorability ? 10 : 0`（21 名常规角色默认 10 级；星临者男/女无好感系统保持 0，与 `HeroPage` 的 `maxFavorability` 一致）。
  - 角色切换（`HeroPage.tsx`）和新增编队槽位（`teamStore.tsx` → `newSlot`）均复用 `newHero`，自动生效。

### 3. 奇波选择默认源脉 6 阶 + 全 SSS 潜能
- **`web/src/lib/defaults.ts`**
  - 提供全 SSS 潜能构造辅助（6 项 `POTENTIAL_FIELDS` 全为 `'SSS'`）。
  - `newKibo(kibo)`：
    - `starsoul_stage: Math.min(6, kibo.starsoul_max_stage)`（219 只可战有源脉奇波默认 6 阶；无源脉物种保持 0 阶）；
    - `potentials`: 全部 6 维设为 `'SSS'`。
- **`web/src/pages/KiboPage.tsx`**
  - 「全 SSS」快捷按钮可直接复用同一辅助函数，保持单一来源。

### 4. 装备选择默认突破星级改为 6 星（或该装备最高星）
- **`web/src/lib/defaults.ts`**
  - `newPiece(equip)` 将 `star` 由 `0` 改为 `equip.max_star`（实表 5★ 装备 `max_star = 6`，4★/3★/1～2★ 分别取最高 3/2/1 星，与输入框 `max={equip.max_star}` 及后端校验一致）。

### 5. 因子搜索框支持效果模糊搜索
- **`web/src/components/ui/index.tsx`**
  - `SearchSelect` 检索文本纳入 `option.description ?? ''`（与 `label`、`meta`、`keywords`、`id` 合并）。
  - 支持按空白符拆分多关键词（如 `"超限 友方"`、`"破韧 超限"`），所有词项均命中即展示。
  - 搜索框占位文案改为 `"搜索名称、效果、属性或 ID"`。
- **`web/src/pages/KiboPage.tsx`**
  - `FactorSlot` 的 `option(item)` 除保留 `description: item.description`（实表 234 条因子全含中文效果描述，含 32 条「超限」相关因子）外，按效果文本补充精简的常用简称 `keywords`（如 `暴击伤害 → 暴伤 爆伤`、`暴击率 → 暴率 爆率`、`架势 → 破韧`、`防御穿透 → 穿防`、`生命 → 血量`、`友方 → 全队`、`冷却 → cd`），让玩家按效果原文或常用简称都能搜出对应因子且不产生误匹配。

## 验收标准
1. `pytest tests/ -q` 全量通过（含 `q1`/`q2`/`q3` 拦截与 `q`/`qs1`/`qs2` 回归用例）。
2. `pnpm --dir web typecheck && pnpm --dir web build` 通过且产物同步至 `web/dist/`。
3. 核查无遗留 `q1`/`q2`/`q3` 活跃逻辑，确认 `newHero` / `newKibo` / `newPiece` 默认值与因子效果搜索（例如搜「超限」「破韧」「暴伤」「全队 超限」）行为准确。
