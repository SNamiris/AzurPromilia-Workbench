# 《蓝色星原：旅谣》计算工作台

计算角色与奇波养成面板、配队增益和木桩排轴。Workbench `0.2.0` 使用国服 2026 年 12 月 17 日的战斗数据 `35102511`，随包提供八份 Schema `4.0.0` 注册表及四套整队样板。

本版支持源千代、薄金鬼和三枚新灵子。当前收录 24 个角色条目（男女星临者分列）、259 条奇波记录和 80 枚灵子的 400 阶被动。详见[更新说明与客户端核对](docs/data-pipeline.md#2026-12-17-国服更新)和[源千代排轴](docs/rotation-dsl.md#源千代)。

## 安装与计算

在仓库根目录使用 Python 3.10 或更高版本安装。

```sh
python -m pip install .
ap-workbench panel --example han_youyou_pdf_case4
ap-workbench rotation --example xiaer_break_6gold --script "3 e q r 2 e q r 1 q r z2 e z2 a a z2"
```

也可用 `python -m ap_workbench`。已有基础依赖时，可以直接用 `python scripts/run_workbench.py` 从源码运行。`--preset PATH` 读取整队 YAML，`--format json` 输出结构化结果，`--compare-factors` 对照奇波因子开关。

## 网页工作台

使用 Node 26 和 pnpm 10 构建页面，并从源码启动服务。

```sh
python -m pip install ".[server]"
pnpm --dir web install --frozen-lockfile
pnpm --dir web build
python scripts/run_workbench.py serve --open
```

默认监听 `127.0.0.1:8000`，占用时顺延，也可用 `--port 0` 自动分配。安装版可用 `ap-workbench serve --web-dist-dir PATH` 指定网页构建目录。开发时运行 `pnpm --dir web dev`，以 `VITE_API_TARGET` 指定代理目标，缺省为 `http://127.0.0.1:8000`。交互式 API 文档位于服务的 `/docs`。

## 预设库

页面合并内置与用户预设。内置同名优先，冲突文件保留在用户库。`serve --presets-dir PATH` 现指向可读写的用户库，内置样板始终可见。源码的用户预设默认保存在 `.local/presets/`，安装版使用系统用户数据目录。保存、导入、覆盖和删除都作用于用户库。「轴计算」可保存按编队人数分类的定稿轴，「伤害对比」可结算多组同人数轴与整队预设。各类预设目录及平台默认路径见 [架构与预设库](docs/architecture.md#预设库)。

## 文档

- [架构](docs/architecture.md)
- [面板与结算公式](docs/formulas.md)
- [排轴语法与模拟模式](docs/rotation-dsl.md)
- [数据输入、编译与校验](docs/data-pipeline.md)
- [近期计划](docs/work-plan.md)
- [已知问题与实机核对](docs/known-issues.md)
- [候选功能计划 · 用 ok-ap 和战斗录像验收伤害规则](docs/live-validation-plan.md)
- [暂不实现的功能与 Agent 分工](docs/deferred.md)
- [历史计划](docs/archive/PLAN.md)

开发验证运行 `python -m pip install ".[server,dev]"`、`python -m pytest -v`、`python scripts/check_registry.py` 和 `pnpm --dir web check:api`。

## 版权声明与许可

- **开源协议**：本项目源码基于 [MIT](LICENSE) 许可发布。
- **游戏素材版权**：所使用的游戏图片、动画、音频及原文文本，其版权均属于上海蛮啾网络科技有限公司。
- **免责声明**：本项目为免费、非官方开源学习与辅助工具，不提供任何形式担保，不保证账号安全；请自行了解并遵守游戏用户协议。

