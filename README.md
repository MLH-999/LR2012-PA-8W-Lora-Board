# 面向 LR2012 + 8W PA 数传板的嘉立创 EDA 设计与复验工具

**工具生态赛道** · [嘉立创 EDA AI 驱动硬件开发工具生态热身赛](https://oshwhub.com/activities/ai-hardware-tool-ecosystem) · `#嘉立创EDA AI生态热身赛`

面向远距离无线数传与应急通信开发者。Sub-GHz 射频板改版需要同时顾及器件选型、匹配网络、接收保护、供电、散热和已有布局。一个引脚丢网、一列电容朝向不当，或者一次保存后连接关系变化，都可能让原先的验证结果失效。

本项目把这些问题拆成可重复检查的步骤。模型提出设计或修改建议，CLI 和 Python 脚本核对器件、逐脚连接、固定位置和几何规则，再把成功与失败都保存下来。**这个仓库是参赛入口**，所需源码、样例和验收说明都在本仓库内。通用工具同步维护在 [lceda-ai-schematic-kit](https://github.com/MLH-999/lceda-ai-schematic-kit)。

[中文目标验收表](docs/验收表.md) · [LR2012 历史布局记录](tests/case4_pcb_layout/progress.md) · [原理图可读性检查扩展](tools/eda-overlap-ext/README.md) · [PCB 工具](tools/lceda-r3/README.md)

## 参赛硬件 · 三份可编辑工程

三块板的 **8 页原理图均由 AI 绘制**。**LR2012-8W 射频模块（Board1）的 PCB 由参赛者 MLH-999 亲自布局布线**。配套载板和 MINI 的 PCB 由 AI 完成。

点击板图可查看各页原理图，点击「下载工程」可获取嘉立创 EDA 专业版文件。[查看分工与版本说明](hardware/README.md#设计分工)

| Board1 · LR2012-8W 射频模块 | Board2 · 控制与供电载板 | MINI Rev B · 无外置 PA |
|:---:|:---:|:---:|
| [<img src="hardware/board1/pcb.png" width="295" alt="LR2012-PA-Board1 复开图">](hardware/board1/README.md) | [<img src="hardware/board2/pcb.png" width="295" alt="LR2012-Carrier-Board2 复开图">](hardware/board2/README.md) | [<img src="hardware/mini/pcb.png" width="295" alt="LR2012-MINI-490-CR2450-B 复开图">](hardware/mini/README.md) |
| 原理图 · AI<br>**PCB · MLH-999 手工绘制** | 原理图 · AI<br>**PCB · AI** | 原理图 · AI<br>**PCB · AI** |
| 42.3 × 17.4 mm · 83 件 | 50 × 72 mm · 79 件 | 32 × 31 mm · 64 件 |
| [查看图纸](hardware/board1/README.md) · [下载工程](hardware/board1/LR2012-PA-Board1.epro2?raw=true) | [查看图纸](hardware/board2/README.md) · [下载工程](hardware/board2/LR2012-Carrier-Board2.epro2?raw=true) | [查看图纸](hardware/mini/README.md) · [下载工程](hardware/mini/LR2012-MINI-490-CR2450-B.epro2?raw=true) |

三份 PCB 副本在编辑器中复开后均为 0 飞线。Board1 和 Board2 各有 1 条网表同步提示，MINI 的 PCB DRC 为 0。[工程树、检查范围与源码核对方法](hardware/README.md#复开与检查) · [目标验收表](docs/验收表.md)

## 多模型实测与兼容性复验

**[先看历史工程与复验结果](acceptance/eda-history/README.md)**　Gemini、DeepSeek、HY、MiMo 和 Qwen 共留下 8 份可核对的工程归档。按各自的工程规则复算，走线和过孔均与保存的编辑器回读相符。另列 Kimi 样板、Step‑5 的人工修正及连续失败记录。

[![六份电源板走线对照，点开查看逐份验证记录](acceptance/eda-history/routes.png)](acceptance/eda-history/README.md)

[17 张原始截图](acceptance/20261229-model-gallery/README.md) · [复验脚本](acceptance/eda-history/verify_history.py) · [按工程查看数据](acceptance/eda-history/data/)

### 同一块板上的摆位实验

把 Kimi 桌面版与 WorkBuddy 留下的 15 套 TPS63020 摆位放进同一份 RC30.2-R3 工具，锁定连接器和芯片，逐套检查、试布。**两款模型首轮均为 0/3。** 后续反馈不同，下表分别展示每轮结果。

| 模型 | 首轮原案 | 第二轮原案 | 第三轮原案 | 第二轮由工具重排后 |
|---|---:|---:|---:|---|
| Kimi K3.2 Flash 进阶 | 0/3 | **1/3** | 未测 | 原案通过，无需重排 |
| HY4.1 Flash | 0/3 | 0/3 | 0/3 | **1/4**，调整了 7 件 |

[查看原始坐标、失败原因与复验命令](acceptance/model-comparison/README.md) · [查看重排前后对照图](acceptance/model-comparison/hy-revision.png) · [下一批统一测试题](acceptance/model-comparison/prompt.txt)

这是历史输出的同版离线复验。原案通过表示工具按模型原坐标完成寻路。工具重排和截图记录单列，不计入模型原案通过数。

### 多模型 EDA 设计截图

本次收录 17 张设计过程截图，其中 9 张标记 PASS、8 张标记 FAIL。下图可对照电源板布线完成时的画面与摆位仍在板框外的情况。点击可查看原图。

| Kimi 3.2 Flash · 原理图与 PCB · PASS | Mini M4 · 器件在板框外 · FAIL |
|:---:|:---:|
| [<img src="acceptance/20261229-model-gallery/images/kimi-32-pass.png" width="315" alt="Kimi 电源板原理图与布线截图">](acceptance/20261229-model-gallery/images/kimi-32-pass.png) | [<img src="acceptance/20261229-model-gallery/images/mini-m4-fail.png" width="315" alt="Mini M4 空板框和框外器件">](acceptance/20261229-model-gallery/images/mini-m4-fail.png) |

[查看 17 张原图、用时及失败记录](acceptance/20261229-model-gallery/README.md) · [查看 TPS63020 受控摆位和复开记录](acceptance/20261228-kimi-r3/README.md)

标记来自原始文件名，表示当次任务阶段的记录。不同题目和运行条件下的截图仅供观察设计过程，LR2012 射频板的验收进度见[目标验收表](docs/验收表.md)。

## 复现 LR2012 历史网表检查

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

预期输出为 `replay = MATCH` 和 `release = BLOCKED`。检查通过表示脚本能重现当时的状态、识别异常。R22 记录了 AI 早期布局尝试，参赛者手工布线的 Board1 另见上方图纸。三份公开工程的检查结果见[工程复开与检查](hardware/README.md#复开与检查)。发射功率、通信距离与实物验收仍待补充。

## 立项目标与本次实现

目标是围绕 Semtech LR2012 和外置 8W PA，支持从产品需求、选型、可编辑设计到增量改版与复验。软件功率分档、默认低功率、接收保护与合规性都需要独立验证。8W 是项目设计目标，未在此次工作中测得。

仓库提供三份可编辑工程、LR2012 原理图回归入口，以及可本地运行的 RC30.2-R3 工具和小板样例。下面 4 项测试用一块 TPS63020 电源板隔离验证算法，在同一规则下比较原案与辅助改版。它们覆盖 PCB 生成、调整和部分制造几何规则。从一句需求自动生成整套 LR2012 工程、BOM 和制造文件的能力，仍需按[验收表](docs/验收表.md)逐项验证。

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
