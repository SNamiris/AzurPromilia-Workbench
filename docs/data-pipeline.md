# 注册表数据流水线

运行时从 `data/registry/` 读取八份 Schema `4.0.0` JSON，安装版从包内读取。编译器读取上游 `tables_lua` 数值 TSV、`tables_csv` 简体中文 CSV 和 254 份 `data/rules/` YAML，先建立通用属性字典，再编译角色、装备、灵子、奇波、全局增益、敌人，最后生成两层动作蓝图。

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

## 2026-12-17 国服更新

Workbench `0.2.0` 以国服 [12 月 17 日维护公告](https://azurpromilia.manjuu.com/home/news/detail/920725774150012928)和[项目组技能修复说明](https://www.taptap.cn/moment/880500102332942310)为核对清单。战斗数据版本取 `raw_base_package`、`raw_nostreaming_package` 和 `raw_streaming_package` 三份生效清单共同的 `35102511`。另一个资源包 `default_package` 的编号为 `35089360`，不用于战斗数据版本。重编时请同时指定同版 TSV 与中文 CSV。仅覆盖 `--data-version` 不会更新表内容。

源千代 `104001` 的技能与星赐已按实表接入。[动作规则](../data/rules/heroes_actions/yuanqiandai.yaml)使用子技能的元素参数，等级取对应母技能。薄金鬼 `500639` 计入暗系图鉴，特技按九击结算，命中刷新同类 4% 易伤，持续 16 秒。[灵子](../data/rules/soulessence_rules.yaml)新增庭有时雨、不思议集市、斩尽妖影。斩尽妖影的重击、星鸣、星决分别检查两枚暗印和各自的 3 秒冷却，双会共用四层上限。

| 核对对象 | 现行结算与实表依据 |
| --- | --- |
| 涂山小玉 | 星决起手获得结缘加成。第 271 帧转入 10 秒结缘，补两枚风印。详情见[两段计时](known-issues.md#涂山小玉)。极限反击派生按新文案展示，木桩不模拟受击。 |
| 阿比 | 星决末击 `107003262` 无印也施加易伤，耗印分支仍决定超限和额外削韧。2 弦触发后全队角色星鸣冷却各减 3 秒。 |
| 夏儿 | 星决按 `109002151/056/371` 逐级取值，避免再套旧显示补偿。投枪的普通、双印及星鸣或星决后 8 秒三档取 `10900241` 对应元素。1 弦追加伤害随普攻成长，投枪后可接第五段。天马骑士在第 70 帧生效。4 弦保留首次触发起算的 10 秒间隔。 |
| 法兰塔、末音 | 法兰塔星携可接追击，扬翼的层数随主控转移。末音两种追击均取 `10900143` 星鸣倍率和伤害标签，星决的刷新目标含星鸣与星携。当前引擎只对星鸣、星决、奇波特技检查主动施放冷却，切人仍按原有入场规则。 |
| 红宝石 | 1 弦入场不依赖消印。星决仅消耗前段雷印也能从第七枪起算。4 弦红温增伤仅作用于自己。 |
| 米砂、兰香子、璐璐卡 | 米砂 2 弦快速重击第 32 帧施加荆棘。兰香子星决新召第二型，已有木棺升至第三型，满级再升级仍叠鼓起勇气。璐璐卡 1 弦召唤技 `48006101` 改挂星鸣，保留 80 次按星鸣等级成长的伤害。 |
| 奇波与因子 | 小黑小白和黑白无安以一阶基础暴击率换算暴伤并按特技等级封顶。突发奇想只刷新两项自动小技能。同步移除目绒兔、小星喵和丝绒的旧倍率补偿，保留音霸蛙按显示值回能。 |
| 其他客户端差异 | 姬瑟贝露星携扣除 9 帧时停，命中、回能和取消窗同步平移。兰香子星决的切换窗口按第 273 帧扣除 187 帧时停。 |

新增动作时长、投射物与分支均来自静态配置和单目标模拟。可运行 `python -m pytest tests/integration/test_group_b_rules.py tests/integration/test_rotation.py` 核对逐击结果。已发布的历史算例仍对应其原始数据批次。

### 3292500 历史审计复跑

上游 `work/partial_audit/20261212/client33/baseline/` 保存本轮开始时的源码和数据。起始工作树含上轮未提交的修订，复跑需使用这份快照。按 `client33/README.md` 核对四组客户端证据，再从该目录执行 `python -B -X utf8 axes.py` 对照两套引擎和注册表。运行 `python -B -X utf8 publish.py --publish` 校验哈希、重编正式动作并更新[逐动作清单](action-audit.tsv)、[33 项客户端复核](action-client-review.tsv)和[触发器清单](kibo-trigger-audit.tsv)。原 `followup/` 仅用于追溯上一批次。

动作键采用编译器的 `energy_action_entries`，另加通用动作。状态置于动作名之前，分支覆盖不重复统计。奇波兜底按[专用规则](../data/rules/kibo_fallback_actions.yaml)读取同技能投影或独立时序。计时模式中，标记 `periodic_damage` 的动作按实际施加时点进入共用异常层，不能再重复注入展开的 `dot` 段。触发器按首次审计的技能和零基序号记录，规则合并后位置可能前移。两张 TSV 用于查阅，运行时只加载注册表。

`python -m build` 生成源码包，再从源码包构建 wheel。wheel 携带注册表和内置预设。源码包同时提供规则、文档、测试和前端源码。前端构建目录可通过 `serve --web-dist-dir` 或 `APW_WEB_DIST_DIR` 指定。
