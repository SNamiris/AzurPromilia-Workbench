# 伤害对比页实施计划

> 历史规划与验收记录。当前运行步骤和注册表输入配置见 [README](../../README.md)。

在现有四个工作台页面后新增第五页「伤害对比」。每个对比方案独立选择一份轴预设和一份整队预设，点击一次即可结算全部方案。同一条轴可以配不同队伍，同一支队伍也可以配不同轴。

## 1. 在「轴计算」保存定稿轴

- 在现有预设库增加 `rotations` 类别，按 `presets/rotations/<名称>.yaml` 保存，随 `--presets-dir` 切换。沿用现有预设的列表、读取、写入和命名规则。
- 将当前传给 Pass 2 的 `RotationConfig` 保存为定稿轴。它包含脚本、起始槽位、敌人、已选合击插点、计时、暴击和伴战设置。定稿轴允许手排 `f`，也允许全程无合击。
- 合击在「轴计算」的 Pass 1 预览并确认。按编辑器脚本与当前 `combo_insertions` 成对保存。若已把含 `f` 的展开脚本写回编辑器，沿用现有行为清空插点，避免重复插入。载入预设时恢复整份配置。

[现有预设接口](../../src/ap_workbench/server/app.py) · [RotationConfig](../../src/ap_workbench/domain/rotation.py) · [合击规划与写回](../../web/src/features/rotation/RotationPage.tsx)

## 2. 在「伤害对比」一键结算

- 通过现有导航新增「伤害对比」。每行选择一个轴预设与一个整队预设，首行作为基准。读取各行的 `RotationConfig` 和 `TeamBuildConfig`，分别调用现有 `POST /api/rotation/simulate`。
- 定稿轴已确定要在何处尝试合击，一键结算直接执行 Pass 2。Pass 2 自行解析指令、展开插点并按该队的实算架势判定合击。某队未触发时显示跳过原因。要为该队调整插点，可以回到「轴计算」规划后另存一条轴。
- 结果按行显示轴与队伍预设名、目标、总伤、实际轴长、DPS 和相对基准的 DPS 变化。槽位或动作不适用时只标记该行。基准失败、基准 DPS 为零或任一方案缺少 DPS 时，相应变化比例留空。

[工作台导航](../../web/src/features/team/TeamBar.tsx) · [预设与排轴客户端](../../web/src/api/client.ts) · [现有结算接口](../../src/ap_workbench/server/app.py) · [合击与结算](../../src/ap_workbench/engine/rotation/timeline.py)

## 3. 验收

1. 分别保存并重载带已选插点的原始脚本和已写回的展开脚本，确认两者都会在指定位置执行一次合击判定。
2. 比较同轴不同队、同队不同轴的方案，核对每行与在「轴计算」单独跑 Pass 2 的结果一致。
3. 验证槽位不兼容只影响对应方案，合击跳过时有对应提示，其余方案仍正常出结果。

[现有 API 测试](../../tests/api/test_api.py) · [排轴回归用例](../../tests/integration/test_rotation.py)
