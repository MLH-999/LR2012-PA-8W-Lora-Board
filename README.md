# 面向 LR2012 + 8W PA 数传板的嘉立创 EDA 设计与复验工具

**工具生态赛道** · [嘉立创 EDA AI 驱动硬件开发工具生态热身赛](https://oshwhub.com/activities/ai-hardware-tool-ecosystem) · `#嘉立创EDA AI生态热身赛`

面向远距离无线数传与应急通信开发者。Sub-GHz 射频板改版需要同时顾及器件选型、匹配网络、接收保护、供电、散热和已有布局。一个引脚丢网、一列电容朝向不当，或者一次保存后连接关系变化，都可能让原先的验证结果失效。

本项目把这些问题拆成可重复检查的步骤。模型提出设计或修改建议，CLI 和 Python 脚本核对器件、逐脚连接、固定位置和几何规则，再把成功与失败都保存下来。**这个仓库是参赛入口**，所需源码、样例和验收说明都在本仓库内。通用工具同步维护在 [lceda-ai-schematic-kit](https://github.com/MLH-999/lceda-ai-schematic-kit)。

[中文目标验收表](docs/验收表.md) · [LR2012 历史布局记录](tests/case4_pcb_layout/progress.md) · [原理图可读性检查扩展](tools/eda-overlap-ext/README.md) · [PCB 工具](tools/lceda-r3/README.md)

## 多模型 EDA 设计截图

本次收录 17 张设计过程截图，其中 9 张标记 PASS、8 张标记 FAIL。下图可对照电源板布线完成时的画面与摆位仍在板框外的情况。点击可查看原图。

| Kimi 3.2 Flash · 原理图与 PCB · PASS | Mini M4 · 器件在板框外 · FAIL |
|:---:|:---:|
| [<img src="acceptance/20261229-model-gallery/images/kimi-32-pass.png" width="315" alt="Kimi 电源板原理图与布线截图">](acceptance/20261229-model-gallery/images/kimi-32-pass.png) | [<img src="acceptance/20261229-model-gallery/images/mini-m4-fail.png" width="315" alt="Mini M4 空板框和框外器件">](acceptance/20261229-model-gallery/images/mini-m4-fail.png) |

[查看 17 张原图、用时及失败记录](acceptance/20261229-model-gallery/README.md) · [查看 TPS63020 受控摆位和复开记录](acceptance/20261228-kimi-r3/README.md)

标记来自原始文件名，表示当次任务阶段的记录。不同题目和运行条件下的截图仅供观察设计过程，LR2012 射频板的验收进度见[目标验收表](docs/验收表.md)。

## 先用参赛板跑一次检查

需要 Python 3.10 或更高版本，只用标准库。在仓库根目录执行以下命令。

~~~sh
python tests/verify_lr2012.py
~~~

脚本读取仓库中的 [保存网表](eda-work/repair_final_p22_p23.net) 和 [复开网表](eda-work/repair_final_online_reopen.net)，比较型号、封装与引脚归属，重算 P22、P23 的 42 项检查，并在内存副本中断开一处连接，验证检测器会拒绝它。

| 历史输入 | 预期结果 |
|---|---|
| LR2012 原理图保存与复开 | 92 个器件、52 个网络、228 条引脚归属一致，42 项检查通过，模拟断连被拦截 |
| 当次 ERC 记录 | 10 条警告，见 [复开记录](eda-work/repair_final_online_reopen.json) |
| R22 四层 PCB 布线前的独立快照 | 40 条间距、238 条连接、1 条网表错误，见 [原始 DRC](eda-work/case4_r22_drc_four_layers.json) |

预期输出为 `replay = MATCH` 和 `release = BLOCKED`。检查通过表示脚本能重现当时的状态、识别异常。R22 是历史快照，不能据此判断更新版 PCB 的状态。**目前没有用本次测试证明 LR2012 板已完成布线、全板 DRC、射频性能或实物验收。**

## 立项目标与本次实现

目标是围绕 Semtech LR2012 和外置 8W PA，支持从产品需求、选型、可编辑设计到增量改版与复验。软件功率分档、默认低功率、接收保护与合规性都需要独立验证。8W 是项目设计目标，未在此次工作中测得。

本次提交增加了 LR2012 原理图回归入口，以及可本地运行的 RC30.2-R3 工具和小板样例。下面 4 项测试用一块 TPS63020 电源板隔离验证算法，在同一规则下比较原案与辅助改版。它们覆盖 PCB 生成、调整和部分制造几何规则。基于一句话完整生成 LR2012 的 `.eprj3`、BOM、制造文件、固件与完整 DFM，仍需按[验收表](docs/验收表.md)逐项交付。

## 在 TPS63020 样板上运行 4 个工具案例

在仓库根目录执行。推荐 Python 3.12 和独立虚拟环境。离线案例使用已公开的输入，不需要模型密钥，也不会改写正在编辑的工程。安装依赖后可断网运行。

~~~sh
python -m venv .venv
~~~

Windows PowerShell 运行 `.\.venv\Scripts\Activate.ps1`，macOS 或 Linux 运行 `source .venv/bin/activate`。随后执行以下命令。

~~~sh
python -m pip install -r tools/lceda-r3/requirements.txt
python tools/lceda-r3/verify.py generate --out output/gen-01
python tools/lceda-r3/verify.py revise --out output/edit-01
python tools/lceda-r3/verify.py regression --out output/check-01
python tools/lceda-r3/verify.py recover --out output/recover-01
~~~

| 案例 | 操作 | 预期结果 |
|---|---|---|
| generate | 从原理图计划、器件约束、空板和第二轮模型坐标生成 PCB，写出并重读 `routed.epcb2` | 9 次寻路，1/3 套通过，95.726 mm、7 个过孔 |
| revise | 比较局部微调前后，复查 J1、J2、U1 和每轴 ≤ 3 mm 限制 | 未转向 0/4，允许整列转向 2/4。优选 100.025 mm、6 个过孔 |
| regression | 比对两次真实编辑器回读，在副本注入移位、线宽、过孔、DRC、飞线、错网和空铺铜故障 | 两份快照匹配，7 种故障均被检出 |
| recover | 先评估模型原案，全部失败后才尝试按组重排 | 第一轮选择 assisted，第二轮保留 raw |

也可一次运行 `python tools/lceda-r3/verify.py all --out output/all-01`。重跑时换用新目录。成功会写出 `report.json` 并打印 `REPLAY_OK`，失败返回非零。若 PATH 中有嘉立创 EDA 专业版 CLI，生成案例还会执行文件格式检查。无 CLI 时该子项标为 BLOCKED，仍可运行离线验证。真实编辑器检查与实板测量须另行完成。

**模型与证据**　Kimi 桌面应用 Work 模式，K3.2 Flash 进阶。第一轮 3 套原案均因封装冲突未通过预检。第二轮补充实测冲突、封装外形、位号空间及长度预算后，3 套都通过预检，1 套通过试布。原案由模型提供坐标，工具完成寻路和审计。此处使用相同的模型输出复跑，未重新请求模型。

[两轮题面、原始回答及实测记录](acceptance/20261228-kimi-r3/README.md) · [工具源码和单元测试](tools/lceda-r3/README.md) · [保存与复开汇总](acceptance/20261228-kimi-r3/observations/editor.json)

![TPS63020 第二轮第 3 套原始摆位的立创 EDA 复开画面](acceptance/20261228-kimi-r3/reopened.png)

*图为工具验证用 TPS63020 双层电源板。PCB 在保存与独立复开时均为 DRC 0、飞线 0。J2 仍有一条原理图属性警告，两个文档段缺少画布记录，R2 和 U1 位号偏远。整体验收保持 BLOCKED。*

## 开发记录

本仓库自项目立项起保留真实、连续的开发记录。下列里程碑按实际记录整理。

- 2026-12-04 项目立项，仓库创建，README 与验收表首版
- 2026-12-04 修订：取消级间 π 衰减器，LR2012 降功率直驱
- 2026-12-04 修订：取消双天线与 CLA4607 限幅器，改用 SKY13330-397LF 单天线 T/R 开关 + 时序互锁

- 2026-12-14 保存 LR2012 原理图与布局阶段记录，补充图面检查工具。
- 2026-12-28 按报名信息校正为工具生态赛道，引入 R3 公开源码、模型原始坐标、LR2012 回归脚本和可运行的小板案例。

[初版设计方案与历史说明](https://github.com/MLH-999/LR2012-PA-8W-Lora-Board/blob/1239c626300b7823dca7d5627c58b75fa0606be7/README.md)用于追溯。当前状态以本页及验收表为准。
