# 2026-12-28 · 两轮模型摆位和立创 EDA 复开记录

**对象为一块 30 × 20 mm 双层 TPS63020 电源板。** 这里验证小板的摆位、寻路、增量改版、错误检测与可重复性。LR2012 射频板的审核结果单独记录。未经制板放行。

![第二轮第 3 套摆位在立创 EDA 复开后的真实画面](reopened.png)

## 谁做了哪一步

- Kimi 桌面应用的 Work 模式，界面标明 K3.2 Flash 进阶。新对话选择不使用文件夹。第一轮只发题面，第二轮在同一对话中补充实际冲突、封装外包框和长度预算。用时分别为 5 分 19 秒、14 分 1 秒。没有把参考摆位或其它模型结果发给它。
- 模型每轮提交 3 套 10 个活动件的位置和角度。J1、J2、U1 固定。本地脚本负责预检、寻路和复验。每套最多 4 次寻路，布通且通过约束复核时结束该套。独立成绩仅统计原案。
- [第一轮题面](fixtures/round1/question.txt) · [坐标](fixtures/round1/answers.json) · [预检](observations/round1/screen.json) · [试布](observations/round1/trials.json)
- [第二轮题面](fixtures/round2/question.txt) · [坐标](fixtures/round2/answers.json) · [预检](observations/round2/screen.json) · [试布](observations/round2/trials.json)

| 输入 | 静态预检通过 | 实际试布次数 | 通过全部离线布线检查 | 最短合格方案 |
|---|---:|---:|---:|---|
| 第一轮 Kimi 原案 | 0/3 | 0 | 0/3 | 几何冲突分别为 14、14、20 处 |
| 第一轮 R2 微调，保持角度 | 4/4 | 12 | 0/4 | 全部超出地线预算 |
| 第一轮 R3 同中心转向 | 4/4 | 10 | 2/4 | 100.025 mm，6 个过孔 |
| 第一轮按组重排并转向 | 4/4 | 10 | 2/4 | 101.480 mm，6 个过孔 |
| 第二轮 Kimi 原案 | 3/3 | 9 | 1/3 | 95.726 mm，7 个过孔 |
| 第二轮 R2 微调 | 5/5 | 15 | 0/5 | 保留原案 |
| 第二轮 R3 微调并允许转向 | 5/5 | 15 | 0/5 | 保留原案 |
| 对照组，R2 根据本轮几何自行排布 | 4/4 | 9 | 3/4 | 101.519 mm，6 个过孔 |

首轮的局部改版对照在同一批微调坐标上只转动 C1、C2。按组重排的优选只保留了原案两颗电容的中心，其余 8 件重排。第二轮第 2 套预检有位号空间警告，第 3 套原始坐标第 3 次尝试通过。R3 的 rescue 已在原案通过时停止。第二轮微调数据是额外对照。多行共用原始输入，不能相加作为模型成功率。

## 在本机复验

在仓库根目录运行。推荐 Python 3.12，原实验环境见 [editor.json](observations/editor.json)。无需 Kimi 账号、凭据或现有工程，不联网请求模型。每次运行选择不同的输出目录。

~~~sh
python -m pip install -r tools/lceda-r3/requirements.txt
python tools/lceda-r3/verify.py all --out output/kimi-01
~~~

依次执行 generate、revise、regression、recover。成功输出 REPLAY_OK，退出码 0。出现不符时返回非零并保留报告。预期失败的注入项只有被准确识别时才算测试通过。输出中的 choice 和 seed 从 0 开始计数。可在 [工具说明](../../tools/lceda-r3/README.md) 查看单项命令。

## 保存、复开与未验收项

第二轮原案经本地立创 EDA 两次独立会话验证。初次重铺两处铜区、保存、关闭后再次打开同一工程。两次记录均为 13 件、39 个引脚、16 个原理图线组、73 条线段，PCB DRC 0，飞线 0。[保存快照](fixtures/saved.json) 和 [复开快照](fixtures/reopened.json) 可与参考走线双向比对。[汇总](observations/editor.json) 保留了两次文件的 SHA-256 和告警。历史会话由本机另备的会话驱动完成，公开案例仅读取快照，不会开启另一轮编辑器操作。

- 原理图 J2 留有 ATTRMATCHCODE 警告，SCH_PAGE 和 PANEL 缺 CANVAS。R2、U1 的位号中心距器件中心约 5.04、5.67 mm，容易看错。
- 最小间隙为 0.1552 mm。地线长度 44.232 mm，上限 45 mm，窄段累计 11.799 mm，上限 12 mm。参见 [逐网数据](observations/geometry.json) 和 [预算](observations/quality.json)。
- 原理图告警、回流、载流、温升、机械、公差、完整 DFM 和实物性能仍待核验。任何 REPLAY_OK、OFFLINE_OK 或 READBACK_MATCH 都保留 **release BLOCKED**。
- 公开样例移除了账号、会话及原工程标识，重新绑定了模板与计划摘要。网表、器件、规则、走线和原案坐标保持一致。公开快照用作离线回放，不能作为原工程的身份凭据。

## 公开源码验证

初版联用包在本机通过 75 项 PCB 测试与 33 项原理图测试。整理公开版时新增缺少 CLI 的回归检查，在干净目录运行 76 项 PCB 与 33 项原理图测试。单元测试主要验证离线行为及模拟接口。公共案例的格式校验运行于独立 PCB 文件，立创 CLI 报 0 个错误、0 个警告和 79 条 REF_UNVERIFIABLE 提示，缺失外部引用的信息需回到完整工程核对。

[初版 PCB 日志](observations/lceda-pcb.txt) · [原理图日志](observations/lceda-schematic.txt) · [公开版 PCB 日志](observations/public-pcb.txt)
