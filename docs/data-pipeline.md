# 注册表数据流水线

运行时从 `data/registry/` 读取八份 Schema `4.0.0` JSON，安装版从包内读取。编译器读取上游 `tables_lua` 数值 TSV、`tables_csv` 简体中文 CSV 和 252 份 `data/rules/` YAML，先建立通用属性字典，再编译角色、装备、灵子、奇波、全局增益、敌人，最后生成两层动作蓝图。

```sh
ap-workbench build-registry --tables-dir path/to/tables_lua --text-dir path/to/tables_csv
python scripts/check_registry.py
```

| 用途 | 命令行 | 环境变量 |
| --- | --- | --- |
| 数值 TSV | `--tables-dir` | `APW_TABLES_DIR` |
| 中文 CSV | `--text-dir` | `APW_TEXT_DIR` |
| YAML 规则 | `--rules-dir` 或 `--sources-dir` | `APW_RULES_DIR` |
| 编译输出 | `--out-dir` | `APW_REGISTRY_OUT_DIR` |
| 运行时注册表 | `--registry-dir` | `APW_REGISTRY_DIR` |

参数优先于环境变量。源码默认规则目录为 `data/rules/`，输出为 `data/registry/`。安装版编译时需指定规则和输出路径。`--data-version` 可覆盖注册表记录的数据版本。

每个输入文件的 SHA-256 和解析结果均由同一份字节生成。`source_hashes` 保留 `tsv/`、`csv/`、`yaml/` 键前缀。Git 对 `data/rules/**` 禁用换行转换，避免检出后的原始字节变化。检查脚本校验产物 Schema、批次、哈希格式和 YAML 文件的 SHA-256。比对两次重编结果可逐表比较 `records` 和 `source_hashes`，每次编译的 `generated_at` 会变化。

奇波状态分支按技能 ID 列出实际使用该技能的奇波、基础轨与派生轨。编译器校验分支的倍率引用、命中索引与对应奇波技能。按元素 ID 引用倍率时，每个技能等级必须能找到唯一的实表元素参数。[奇波状态分支规则](../data/rules/kibo_action_branches.yaml)

### 审计复跑

上游 `work/partial_audit/20261212/client33/baseline/` 保存本轮开始时的源码和数据。起始工作树含上轮未提交的修订，复跑需使用这份快照。按 `client33/README.md` 核对四组客户端证据，再从该目录执行 `python -B -X utf8 axes.py` 对照两套引擎和注册表。运行 `python -B -X utf8 publish.py --publish` 校验哈希、重编正式动作并更新[逐动作清单](action-audit.tsv)、[33 项客户端复核](action-client-review.tsv)和[触发器清单](kibo-trigger-audit.tsv)。原 `followup/` 仅用于追溯上一批次。

动作键采用编译器的 `energy_action_entries`，另加通用动作。状态置于动作名之前，分支覆盖不重复统计。奇波兜底按[专用规则](../data/rules/kibo_fallback_actions.yaml)读取同技能投影或独立时序。计时模式中，标记 `periodic_damage` 的动作按实际施加时点进入共用异常层，不能再重复注入展开的 `dot` 段。触发器按首次审计的技能和零基序号记录，规则合并后位置可能前移。两张 TSV 用于查阅，运行时只加载注册表。

`python -m build` 生成源码包，再从源码包构建 wheel。wheel 携带注册表和内置预设。源码包同时提供规则、文档、测试和前端源码。前端构建目录可通过 `serve --web-dist-dir` 或 `APW_WEB_DIST_DIR` 指定。
