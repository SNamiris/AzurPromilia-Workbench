# 工作台架构

| 层 | 职责 |
| --- | --- |
| `domain` 与 `precision` | 通用模型、数值类型、属性通道、增益与配队配置 |
| `registry.loader` | 校验八份产物的版本和批次，用文件指纹缓存加载快照 |
| `registry.compiler` | 从规则和导出表构建注册表，调用时加载 |
| `engine` | 养成与面板、战斗结算、排轴解析与模拟 |
| `cli` 与 `server` | 调用引擎，负责输入校验、错误展示及网页托管 |
| `web/src` | 应用入口、OpenAPI 派生客户端、共享控件与各功能页 |

`engine` 依赖领域模型、单精度算子与注册表加载器。FastAPI 和 Uvicorn 属于可选服务依赖。排轴的预处理、插点重放和伤害结算共用同一执行时间轴、状态机、事件队列及种子随机源。健康检查的版本信息与目录投影使用同一注册表快照。

## 预设库

| 类别 | 子目录 | 加载范围 |
| --- | --- | --- |
| 整队 | `teams/` | 编队及全局增益 |
| 角色 | `heroes/` | 当前槽位的角色、装备、灵子 |
| 奇波 | `kibos/` | 当前槽位的奇波养成和因子 |
| 全局 | `globals/` | 当前编队的全局增益 |
| 轴 | `rotations/` | 同人数编队的排轴脚本、合击插点、敌人与模拟规则 |

内置样板由 `data/presets/` 提供，wheel 中位于 `ap_workbench/_assets/presets/`。同类预设按 `name.casefold()` 匹配。发生同名时列表显示内置来源、保护状态与冲突，磁盘上仍保留用户文件。内置名称的覆盖和删除返回 HTTP `400`。保存时先验证配置，再原子替换用户文件。网页在用户尚未确认覆盖时带 `create_only=true`，服务会拒绝此时已存在的同名文件。

用户库在首次写入时创建。按命令行 `--presets-dir`、`APW_PRESETS_DIR`、默认路径的顺序解析。

- 源码工作树使用 `.local/presets/`。
- Windows 安装版使用 `%LOCALAPPDATA%/AzurPromilia-Workbench/presets/`。
- Linux 安装版使用 `$XDG_DATA_HOME/AzurPromilia-Workbench/presets/`，缺省的数据目录为 `~/.local/share/`。
- macOS 安装版使用 `~/Library/Application Support/AzurPromilia-Workbench/presets/`。

## HTTP 契约与前端类型

启动服务后在 `/docs` 查看契约。离线导出命令 `python scripts/export_openapi.py` 可在缺少注册表及前端构建时运行。`pnpm --dir web gen:api` 生成 `web/src/api/generated.ts`，`pnpm --dir web check:api` 检查漂移。框架参数验证与业务配置验证统一返回 `422` 和字符串 `detail`。DSL 校验端点用 `200` 和 `valid: false` 返回脚本诊断。
