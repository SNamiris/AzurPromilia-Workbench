# 注册表数据流水线

运行时从 `data/registry/` 读取八份 Schema `4.0.0` JSON，安装版从包内读取。编译器读取上游 `tables_lua` 数值 TSV、`tables_csv` 简体中文 CSV 和 250 份 `data/rules/` YAML，先建立通用属性字典，再编译角色、装备、灵子、奇波、全局增益、敌人，最后生成两层动作蓝图。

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

`python -m build` 生成源码包，再从源码包构建 wheel。wheel 携带注册表和内置预设。源码包同时提供规则、文档、测试和前端源码。前端构建目录可通过 `serve --web-dist-dir` 或 `APW_WEB_DIST_DIR` 指定。
