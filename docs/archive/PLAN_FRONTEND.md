# 前端设计与实施子计划（React + TypeScript + Vite + Tailwind + FastAPI）

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

> **所属课题**：[总实施方案 PLAN.md](PLAN.md) ｜ [Phase 0 & Phase 1 子计划](PLAN_PHASE0_PHASE1.md) ｜ [轴计算接入子计划](PLAN_ROTATION_WEB.md)  
> **当前状态**：✅ **Step F-1 ~ Step F-8 全部完成**，轴计算页已接入 Phase 3 两步式引擎。  
> **工作目录**：工作台仓库（后端薄 API 层 `api/`、前端工程 `web/`、API 测试 `tests/test_api.py` 与 `cli.py serve`）  
> **本机已就绪运行环境**：
> - Python 3.10（已安装 `fastapi 0.128`、`uvicorn 0.40`、`pydantic 2.12`、`pyyaml`、`numpy`、`pytest`）
> - Node `v26.13.1` + `pnpm 10.27.0`

---

## 0. 核心设计原则与硬性约束

1. **单一计算真相源（零精度分叉）**：
   - 全部数值计算（`float32` 链式运算、银行家舍入、向零截断、定弦 3/5 阶位阶、双向牵绊防循环隔离、8 槽因子分轨与同 ID 防重校验、皇冠资质）**100% 保留在既有 Python `engine/`**；
   - 前端使用目录实表即时预览图腾和图鉴奖励，局外面板及全局增益差值使用后端求值结果。
2. **严格写边界**：
   - 所有新增和修改均位于工作台仓库内；
   - 保持既有黄金算例通过，并验证全局增益与 `build-registry`、`panel` 的正常使用。
3. **双运行模式（开发热更 + 生产单命令托管）**：
   - 开发模式：FastAPI（`:8000`）+ Vite Dev Server（`:5173`，代理 `/api`）；
   - 生产模式：`pnpm build` 产出 `web/dist/`，由 FastAPI 静态托管并提供 SPA Fallback；执行 `python cli.py serve` 一条命令即可打开使用。
4. **信息架构（顶部常驻编队条 + 四个页面）**：
   - 顶部跨页常驻 **1/2/3 号位编队条**（`[角色 ↔ 奇波 (牵绊Lv)]`）+ 全局开关（`启用/清空奇波因子`对照、`预设读写抽屉`、全队冲突告警）；
   - **页面 1：角色配装页**（基础养成与定弦 / 灵子与职业门控 / 5 部位装备与 23 词条累加进度条 + 右侧吸顶角色面板）；
   - **页面 2：奇波配置页**（物种与源脉 / 六维潜能与皇冠资质 / 8 槽先天与自由因子矩阵 + 右侧吸顶奇波面板、入队 vs 离线预览、双向牵绊拆解）；
   - **全局增益页**（`/global`，配置家园图腾、图鉴、深渊与自定义属性，查看局外面板差值和三阶触发器）。
   - **轴计算页**（`/rotation`，标准木桩与实表敌人、实时校验、合击规划、伤害结算和奇波因子对比）。

---

## 1. 目标目录结构

```text
工作台仓库
├── api/
│   ├── __init__.py
│   ├── catalog.py                   # 前端目录组装与文本清洗（含 10 图腾、215 图鉴物种与 10 段位标签、26 深渊词条）
│   ├── rotation.py                  # 排轴脚本实时语法与防重切人校验
│   └── server.py                    # 极薄 FastAPI 应用（catalog / evaluate / compare / presets / rotation-validate / 静态托管）
├── web/
│   ├── package.json                 # React 19 + TS + Vite + Tailwind + lucide-react
│   ├── tsconfig.json
│   ├── vite.config.ts               # /api 代理至 127.0.0.1:8000，build 输出至 dist/
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── index.css                # 星原深空数据工坊主题 Token、tabular-nums、滚动条与品级色带
│       ├── App.tsx                  # 顶栏编队上下文、四页路由、预设抽屉
│       ├── types/combat.ts          # 严格对齐 engine/models.py 与 /api/catalog 的 TS 类型定义
│       ├── lib/
│       │   ├── api.ts               # 统一 fetch 客户端与中文错误提取
│       │   ├── theme.ts             # 官方 10 元素十六进制色值、5 阶品级、6 档因子配色与格式化工具
│       │   └── defaults.ts          # 新建槽位/角色/奇波/装备安全默认配置构造器
│       ├── store/teamStore.tsx      # 跨页共享编队状态、防抖自动求值（~120ms）、对比态与预设读写
│       ├── components/
│       │   ├── ui/                  # 轻量可复用 shadcn 风格基础组件（Card/Badge/Button/Tabs/Modal/SearchSelect/Switch）
│       │   ├── TeamBar.tsx          # 顶部常驻 1/2/3 号位编队条 + 导航 + 全局因子开关 + 冲突告警
│       │   ├── PresetDrawer.tsx     # 四类预设列表加载 / 覆盖已有预设（弹出确认框） / 另存、复制与导入 YAML
│       │   ├── StatPanelCard.tsx    # 吸顶实时面板卡（UI 白+绿拆解 / 二阶 float32 精准尾数 / 因子 Δ / 来源审计）
│       │   └── TriggerListCard.tsx  # 已激活 Stage3 触发器与二阶属性转化清单
│       └── pages/
│           ├── HeroPage.tsx         # 页面 1：角色基础/定弦/技能 + 灵子 + 5 部位装备/词条累加/套装
│           ├── KiboPage.tsx         # 页面 2：奇波物种/源脉/牵绊 + 六维潜能/皇冠资质 + 8 槽因子矩阵
│           ├── GlobalPage.tsx       # 图腾、图鉴、深渊、自定义增益与汇总
│           └── RotationPage.tsx     # 木桩配置、排轴实时校验与 Pass 1/2
└── tests/
    └── test_api.py                  # FastAPI TestClient 端到端接口与边界测试
```

---

## 2. 视觉设计规范（星原深空数据工坊风）

1. **高对比深色基底与数据排印**：
   - 背景层次：主画布 `#0b0f19`、卡片面 `#121828`、抬升交互面 `#1a2236`、细边框 `#26324d`；
   - 文字与强调：主文字 `#e6ecf8`、次要说明 `#8ea0c2`、星蓝主操作 `#60bbff`、曜金高亮 `#e2ca2a`、成功绿 `#34d399`、告警琥珀 `#fbbf24`、错误红 `#f87171`；
   - 全部数字表格、百分比、进度值强制使用 `font-variant-numeric: tabular-nums`（等宽对齐，跳动不抖动）。
2. **官方 10 元素配色（直接对齐 `tables_lua/element_type.tsv`）**：
   - `0 无 #a3c3d0` ｜ `1 火 #ff6364` ｜ `2 风 #ff9537` ｜ `3 地 #ce8556` ｜ `4 木 #9ed948`
   - `5 冰 #59d7d4` ｜ `6 水 #60bbff` ｜ `7 雷 #708bff` ｜ `8 光 #e2ca2a` ｜ `9 暗 #8e65da`
3. **装备五阶品级与奇波因子稀有度色带**：
   - 装备品级：`1 新手`（灰 `#94a3b8`）、`2 进阶`（苍绿 `#4ade80`）、`3 精良`（幽蓝 `#38bdf8`）、`4 史诗`（华紫 `#c084fc`）、`5 传奇`（曜金 `#facc15` 搭配微妙金色流光描边）；
   - 奇波因子：`1 深红负面`（`#dc2626`）、`2 浅红负面`（`#f87171`）、`3 1★普通`（`#cbd5e1`）、`4 2★优良`（`#38bdf8`）、`5 3★卓越`（`#fbbf24`）、`6 彩虹闪光`（蓝紫金流光边框）。
4. **响应式布局**：
   - 桌面宽屏（`>= 1280px`）：角色、奇波和全局增益使用左侧配置流与右侧吸顶结果卡。
   - 窄屏（`< 1280px`）：自动切换上下堆叠，无横向溢出。

---

## 3. 分步骤实施方案（Step F-1 ~ Step F-8）

### Step F-1：极薄 FastAPI 后端 (`api/server.py`) 与 `cli.py serve`
- **交付文件**：
  - `api/__init__.py`
  - `api/server.py`
  - 更新 `cli.py`（增加 `serve` 子命令）
- **核心接口规格**：
  1. **`GET /api/health`**：返回 `{ status: "ok", data_version, schema_version, registry_ready, frontend_built }`。
  2. **`GET /api/catalog`**：基于 `load_registry(registry_dir)` 组装前端全量目录（缓存于应用实例，不重复解析）：
     - `elements`（0..9 含名称、简称、官方 hex 颜色、克制矩阵）；
     - `professions`（1..5 含名称与清洗掉 `<color=...>` 标签的纯文本描述）；
     - `battle_info`（属性 ID → 名称、`attrID`、`isRatio`、`attrGroup`）；
     - `heroes`（23 角色：元信息、定弦 1~6 标题/文案/`mainAttr`、前 4 核心技能 ID/名称/Lv1~12 描述、星赐模板与 60 槽技能加成摘要）；
     - `equips`（147 装备：id/名称/部位/稀有度/套装/max_level/max_star/主属性与元素属性预览；5 阶 `quality`；23 条 `entries` 含名称/上限/各等级数值与说明；10 套 `sets` 含 2pc/4pc 说明；`skillentry` 默认星级词条）；
     - `soulessence`（77 灵子：id/名称/稀有度/`validProfession`/Lv100 预览属性/1~5 阶被动文案）；
     - `kibos`（258 奇波：id/名称/元素/星阶/`isBattle`/`playable`（`isBattle and species_ratio is not None`）/`attrRecommend`/`starsoulId`/可用源脉最大阶数与节点数/流派标签）；
     - `factors`（234 因子：id/名称/`talentDnaType`/`family_root_id`/`rarity`/`type`/`type_name`/`gradeScore`/`description`/`classification`）；
     - `potentials`（6 维 `F~SSS` 倍率与暴率表）与 `bond_levels`（牵绊 Lv 1~10 继承率与反哺属性表）。
     - `globals` 包含 10 座图腾、9 个图鉴元素、215 种图鉴物种（附 `iconography_level.csv` 10 档调查段位名 `level_labels`）、26 条深渊词条及自定义属性元数据。
  3. **`POST /api/panel/evaluate`**：
     - 请求体使用 `TeamBuildConfig`，`global_bonuses` 缺省为空。可用 `include_offline` 控制是否求值奇波离线对照。
     - 响应包含面板快照、`global_summary` 和 `slot_extras`（皇冠资质及奇波离线一阶）。校验错误返回 HTTP `422` 和中文 `detail`。
  4. **`POST /api/panel/compare-factors`**：
     - 请求体：`TeamBuildConfig`；
     - 响应体：`FactorComparisonReport` 序列化 JSON + 每槽位 `crown_aptitude`。
  5. **`GET /api/heroes/{hero_id}/skills/{skill_id}`**（查询参数 `level: int = 11`）：
     - 调用 `engine/hero.py:get_skill_info`，返回技能详细倍率与元素信息。
  6. **预设管理**使用 `teams`、`heroes`、`kibos`、`globals` 四类，与 [presets/](../architecture.md#预设库) 下的同名目录对应。
     - `GET /api/presets/{kind}` 列出预设名称、摘要和更新时间。
     - `GET /api/presets/{kind}/{name:path}` 返回 `{ name, config, yaml_text }`。
     - `PUT /api/presets/{kind}/{name:path}` 接收 `{ config }` 或 `{ yaml_text }`，验证文件名、配置模型和目录引用后保存 UTF-8 YAML。
     - `DELETE /api/presets/{kind}/{name:path}` 删除预设。整队的 `han_youyou_pdf_case4` 与 `swift_wolf_bond_case` 受写入和删除保护。
  7. **`POST /api/rotation/validate`** 提供实时排轴校验。
     - 请求体：`{ script: str, initial_slot: int = 1, slot_count: int = 3 }`；
     - 按 [PLAN.md](PLAN.md) 的排轴约定解析 `1/2/3`（含 `1!`）、`a`（含 `a1..a6`/`a*`/`a*N`）、`z`（含 `z2`/`z*`/`z*N`）、`e`、`r`、`q`（含 `q1`/`q2`/`q3`）、`c`、`w(t)`，拦截重复切人、越界槽位号和未知符号。
     - 返回 `{ valid, tokens, errors, summary: { step_count, q_count, combo_count, swap_count }, engine_ready: false }`。
  8. **工厂函数与静态托管**：
     - 提供 `create_app(registry_dir=None, presets_dir=None, web_dist_dir=None) -> FastAPI` 方便测试注入临时目录；
     - 启用本地开发 CORS（允许 `http://localhost:5173` 与 `http://127.0.0.1:5173`）；
     - 若 `web_dist_dir/index.html` 存在，挂载静态资源并在非 `/api` 路径回退 `index.html`。
  9. **`cli.py serve` 子命令**：
     - 支持 `--host`（默认 `127.0.0.1`）、`--port`（默认 `8000`，端口被占用时自动顺延检测至下一个可用端口）、`--registry-dir`、`--presets-dir`、`--open`（可选自动打开默认浏览器）。

### Step F-2：后端 API 自动化测试 (`tests/test_api.py`)
- **交付文件**：`tests/test_api.py`
- **验收断言**：
  1. `GET /api/health` 与 `GET /api/catalog` 返回 `200`，实体数量与注册表一致（23 / 147 / 77 / 258 / 234 及 10 / 215 / 9 / 26 全局项）；
  2. `POST /api/panel/evaluate` 跑寒悠悠算例四（实时攻 `2436.824` / UI `2437`）与迅狼皇冠资质（`+20 天赋异禀`）及入队/盒内破韧对照；
  3. `POST /api/panel/compare-factors` 跑迅狼算例（按客户端实机源脉二阶绿字口径：`1677` vs `1605`，白字 `717` + 绿字 `960`/`888`，继承 `438/75/1593`）；
  4. 异常拦截：重复角色、8 槽重复因子（同 `dna_id`）、装备部位错配、旧兼容字段均返回 `422` 与中文提示（不同稀有度/后缀的同类因子可共存叠加）；
  5. 四类预设 CRUD：使用 `tmp_path` 测试列表、读取、保存/覆写、回读、删除，验证 `../evil` 路径穿越与内置示例保护；
  6. `POST /api/rotation/validate`：放行 `3 e q r 2 e z q r c 1 q r a a a z2`，拦截 `1 1 e`、`2 e 2 r` 及超出当前队伍人数槽位的切换；
  7. 自动顺延端口监听（`bind_available_socket` 与 Uvicorn 真实绑定测试）。

### Step F-3：初始化 React + TS + Vite + Tailwind 前端工程 (`web/`)
- **交付文件**：`package.json`、`tsconfig.json`、`vite.config.ts`、`index.html`、`src/index.css`、`src/types/combat.ts`、`src/lib/{api,theme,defaults}.ts`、`src/store/teamStore.tsx`、`src/components/ui/*`。
- **实施细节**：
  - 使用 `pnpm` 安装 `react`、`react-dom`、`lucide-react` 及 devDependencies（`typescript`、`vite`、`@vitejs/plugin-react`、`tailwindcss`、`@tailwindcss/vite` 或标准 PostCSS 配置、`@types/react`、`@types/react-dom`）；
  - `package.json` 必须提供 `"dev"`、`"build"`、`"typecheck": "tsc --noEmit"` 脚本；
  - `teamStore.tsx` 实现：
    - 启动加载 `/api/catalog` 与 `/api/presets/teams`，自动载入内置预设 `swift_wolf_bond_case` 作为开箱演示态。
    - 任何配置变更经 `120ms` 防抖自动调用 `/api/panel/evaluate`（或在开启因子对照时调用 `/api/panel/compare-factors`），同时记录请求序号防止乱序竞态覆盖；
    - 校验报错时保留上次成功面板并在顶栏/配置区清晰显示后端中文错误，绝不清空用户输入。

### Step F-4：顶部常驻编队条 + 预设抽屉 + 吸顶实时面板组件
- **交付文件**：`TeamBar.tsx`、`PresetDrawer.tsx`、`StatPanelCard.tsx`、`TriggerListCard.tsx`。
- **关键体验**：
  - `TeamBar.tsx`：1/2/3 号位卡片直接显示角色名、元素色标、职业标签、伴战奇波名与牵绊 Lv；支持新增第 2/3 号位（自动挑选队伍中尚未选用的角色防重）、删除槽位（至少保留 1 槽）与左右调序；右上角置顶「启用/对比奇波因子」切换、「预设方案」按钮、全队重复 4pc 冲突徽章。
  - `PresetDrawer.tsx` 提供整队、角色、奇波和全局四个页签，支持保存、预览、复制、导入、加载与删除；每条已有非内置预设行均提供「覆盖」按钮，点击弹出独立 `<Modal>` 确认框后直接以当前配置覆写原预设，成功/错误提示统一置顶显示。加载全局预设只更新 `config.global_bonuses`。
  - `StatPanelCard.tsx`：
    - 核心属性总览（攻/防/血/超限/破韧/暴率/暴伤/超限会心/元素增伤/通用增伤/回能/破韧效率）；
    - 支持切换「UI 拆解视图（总计 = 白字 + 绿字）」与「精确浮点视图（Stage1 + Stage2 `float32` 实时值）」；
    - 开启因子对比模式时，自动在每行右侧展示 `Δ` 增量标签；
    - 「属性来源审计」合并一阶界面绿字和二阶来源，展示定弦、源脉（`奇波名 · 源脉第 X 阶`）、图腾、图鉴（含调查段位名）、自定义增益、牵绊、奇波因子和装备等来源。
  - `TriggerListCard.tsx`：分组展示当前槽位与全队的 Stage 3 `BuffSpec` 与 `ConversionSpec`（标明事件类型 `on_enter/on_cast/on_hit/...`、目标范围 `self/team/enemy`、是否激活以及跨职业停用原因）。

### Step F-5：页面 1 — 角色配装页 (`pages/HeroPage.tsx`)
- 完整覆盖角色、定弦、灵子、5 部位装备 4 大子配置：
  1. **角色基础与定弦**：
     - 搜索下拉选 23 名角色（附元素色标与职业），自动禁止选队伍已有角色；
     - 等级 `1~100`、临阶 `I~XII`、当前临阶五个独立星赐槽、好感 `0~10`（星临者固定 0）。一键拉满同时设置等级、临阶、好感和星赐。
     - **定弦 0~6 阶交互条**：点击任意阶激活 `0..N`，展开显示每阶标题/文案，对 3/5 阶固定攻防血显式贴标「算入一阶白字 · 显示归 UI 绿字」；
     - **核心 4 技能等级**：显示星赐赋予的 `+10` 基础等级，允许调至 Lv 1~12 并可点击查看该级实表文案与元素。
  2. **灵子配置器**：
     - 可按名称、稀有度、职业限定搜索 77 枚灵子（一键「仅看适配当前职业/通用」筛选），支持清空灵子；
     - 等级 `1~100`（标出 5 级副词条阶跃特性提示）、业务阶数 `1~5`；
     - 显眼展示职业门控状态（绿色“被动生效” / 琥珀“跨职业：主副词条 100% 生效，被动禁用”）与当阶被动描述。
  3. **5 部位装备配置器 + 23 词条累加 + 10 套装**：
     - 武器 / 上衣 / 下装 / 耳环 / 戒指 5 张槽位卡，按部位过滤可选装备（支持按套装与稀有度筛选、一键清空）；
     - 每件可调 **品级 1~5 阶**（带色标与 `1.60×~2.00×` 倍率显示）、强化等级（按稀有度自动封顶 Lv5/7/12/15）、突破星级（0~6★），并可展开自定义单件技能词条等级覆写或一键重置默认；
     - **词条累加汇总区**：列出当前 5 件装备汇总后的全部词条，以进度条标示 `总等级 / 上限`，4 条 Lv10+ 质变词条达到 Lv10 自动亮起曜金「质变解锁」标识；
     - **套装激活区**：标明“武器不计入套装”，展示已凑 2pc/4pc 效果及队伍同源 4pc 重复预警。

### Step F-6：页面 2 — 奇波与 8 槽因子配置页 (`pages/KiboPage.tsx`)
- 与顶部当前槽位强绑定（支持一键挂载/卸下奇波，并展示双向牵绊流向图卡片）：
  1. **物种、等级、源脉与牵绊**：
     - 搜索选择奇波（默认筛选可伴战物种，可选显示全部 258 只；显示元素色标、推荐属性标签与源脉流派）；
     - Lv `1~100`、源脉 `0~6` 阶（带主动技等级 `+N` 提示）、牵绊 Lv `1~10`（实时显示正向继承 `9%~18%` 与反向反哺 `+100攻/+20防/+400血/+50超限`）；
     - 提供 **「入队态（权威）vs 奇波盒离线预览」** 切换开关，以及可选连结紊乱衰减比例调节。
  2. **六维潜能与皇冠资质**：
     - 6 行 `F / E / D / C / B / A / S / SS / SSS` 分段按钮，物种推荐属性高亮星标，附「常规 D 档」「全 SSS」快捷预设；
     - 实时展示后端算出的**皇冠资质徽章与精确整数分**（如 `天赋异禀 +20`）。
  3. **8 槽因子矩阵**：
     - 1 号先天槽单独高亮标注（仅列 `talentDnaType === 1` 的 96 条），2~8 号自由槽统一网格排列（仅列 `talentDnaType === 2` 的 138 条）；
     - 弹窗选择器支持搜索、按 5 大功能分类和 6 档稀有度筛选、按正/负面分组，**仅已装配的完全相同因子（同 `id`）自动置灰锁定防重，不同稀有度/后缀的同类因子允许共存**；
     - 右侧吸顶面板同步展示双向牵绊明细（来自角色不含反哺二阶面板的继承 live/UI 值 + 反哺角色值）以及有/无因子对比差异。

### Step F-7：两步式轴计算页（`/rotation`）

1. **入战摘要**展示当前 1～3 号位角色与奇波的二阶面板，以及已登记的三阶触发器。
2. **敌方与模拟规则**支持四档标准木桩、387 名可搜索实表敌人、计时或步进、暴击口径及奇波伴战模式。
3. **脚本编辑器**按编队加载示例轴，提供 `qs1`、`qs2` 等快捷输入。通过 `POST /api/rotation/validate` 实时标明指令、合击插点和错误步位。
4. **Pass 1 合击规划**展示逐步架势、印记、遗留和触发 Buff，预览 `70% / 27.5%` 合击窗口与断 Buff 风险。增删插点后自动重算，可复制展开脚本或回填编辑器。
5. **Pass 2 伤害结算**支持直接计算当前轴或沿用 Pass 1 选定的插点。展示整轴伤害与 DPS、四轨和角色/奇波归因、有无因子对照及可展开的逐步快照和 13 乘区，支持导出 JSON。配置变更后保留上次结果并提示重算。

接口、交互与验收详见 [轴计算接入子计划](PLAN_ROTATION_WEB.md)。

### 全局增益页（`pages/GlobalPage.tsx`）

- 顶部提供全局总开关、重置和全局预设入口。编队条与状态栏显示生效项数或暂停状态。
- 图腾支持十座独立等级与批量设置。图鉴支持两种录入模式切换：①「按物种段位」（`by_species`，按全局默认、元素分项、物种覆盖三级配置游戏内 10 档段位「新星Ⅰ～结星」，实时汇总各元素调查等级）；②「照抄元素总览」（`direct_totals`，直接填入游戏星临图志各元素 `+攻/+防/+血` 总览并单独设出战物种段位）；实时显示当前槽位的个体、元素和受连结紊乱衰减后的合计。
- 深渊词条支持按来源、效果及关键词筛选，多项可同时选择。自定义项按位阶过滤属性，百分比以 `%` 编辑。
- 右栏用开启和暂停全局增益的两份后端结果比较局外面板，并显示全局三阶触发器。

### Step F-8：全链路构建与验收

```powershell
# 1. 重建六张注册表并运行黄金算例及 API 测试
python cli.py build-registry
pytest tests/test_phase0_phase1.py tests/test_api.py -v

# 2. TypeScript 静态类型检查（零报错）
pnpm --dir web typecheck

# 3. Vite 生产构建（产出 web/dist/）
pnpm --dir web build

# 4. 生产托管冒烟验证
python -c "from fastapi.testclient import TestClient; from api.server import create_app; c = TestClient(create_app()); assert c.get('/global').status_code == 200; assert len(c.get('/api/catalog').json()['globals']['abyss_buffs']) == 26; assert all(c.get('/api/presets/' + kind).status_code == 200 for kind in ('teams', 'heroes', 'kibos', 'globals')); print('SPA + API smoke OK')"
```

交付时同步更新 [README.md](../../README.md)，补全前后端启动与构建命令说明。
