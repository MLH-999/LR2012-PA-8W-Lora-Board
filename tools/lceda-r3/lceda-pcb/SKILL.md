---
name: lceda-pcb
description: 用立创 EDA 专业版做双层 PCB 试摆、45 度走线、过孔换层、铜线连通复核和 PCB 源文件输出。可接 RC28 原理图或 DSF 沙盒候选。用于低压小板离线候选与工程复核，不负责射频匹配或自动投产。
---

# PCB 试排与验证 · RC30.2-R1

先读 [R1 操作与验收](../R1.md)。独立新工程采用本轮首份完整基准，在线画布写线仅限新空白页试用。


独立设计优先读 [RC30.2 实操](../RC302.md)。保留首版约束。用 localrails 处理公共网跨区交叉，适用的双层升降压先用 cluster，再 screen 和 handoff。其余拓扑按通用流程。

独立设计先读 [独立测试](../INDEPENDENT.md) 并跳过下文模板和演练。先 screen，再用 handoff.py project --independent --baseline 交接。失败时先检查焊盘朝向与规则，不可删丝印或放宽距离。

**联用包先读 [RC30 工程检查手册](../RC30.md)。** 正式任务从上级目录的 handoff.py project 进入，必须带新鲜的完整单板单页工程。电气检查后，还要用 quality 检查同排同向、焊盘距离、关键线长、窄地线累计长度。legend 要真实写位号并读回，支持直线与弧形封装外框。观察 top.svg、bottom.svg 与真实重铺后截图。模板 dsjr13-right.json 限 13 件指定构型。其他电路使用真实几何创建自己的候选和限制。下文旧例是底层回归演练。

从本目录运行。先确认 Python 能导入 numpy、shapely 2。需要安装时用 `python -m pip install -r requirements.txt`。无需模型 API。保留输入，每次用新输出目录。先只读摘要，按需打开失败记录。脚本命令均用 UTF-8。

## 直接生成自动摆件和走线的立创工程

在本机解压后，进入 lceda-pcb，运行以下命令。使用自带 Python 3.12 运行环境时，run.cmd 会优先使用本机 Codex 的 Python，缺少 Shapely 时从包内离线 wheel 解压到 .runtime312，仅影响该目录。依赖授权文本随 wheel 保留。其他系统把 .\run.cmd project 替换为 python -X utf8 scripts/project.py，其他入口同理。需在 PATH 中找到 lceda-pro 做格式校验。

```powershell
.\run.cmd project --input examples/empty-tps.epro2 --plan examples/schematic.json --intent examples/intent.json --policy examples/automatic.json --out runs/auto-01
.\run.cmd pcb audit --run runs/auto-01/evidence
```

查看 runs/auto-01/PCB-RC30.2-DRAFT.epro2 和 evidence/preview.svg。固定 U1、J1、J2，按相对方位搜索 10 个器件的坐标，尝试三档间隔。生成新副本，保留源文件。正式设计使用自己的实测输入。

## 仅演练路由

```powershell
python -X utf8 scripts/pcb.py demo --out run01
python -X utf8 scripts/pcb.py audit --run run01
python -X utf8 scripts/pcb.py demo --case sandbox --out run02
```

打开 preview.svg 看顶底层，查看 geometry.json、trials.json 和 state.json。演练图、模拟数据和以前的 DRC 不能当作本次板子的验证。

## 接新任务

1. 先读 [布局布线方法](references/design.md)，把需求、锁定件、板框、层叠、禁布区、关键回路和可用线宽写清楚。优先满足约束，再比较路径长度和过孔。
2. 有 RC28 plan 与 pcb-intent 时核对来源、脚号、封装、网络和 NC。按 [输入与命令](references/interface.md) 读入实测焊盘，模型只写摆放关系和布线策略。已有 DSF 快照时传入同一 revision 的候选，坐标仅作沙盒试算。
3. 引脚出不来时先查实际焊盘朝向、附近障碍、线宽与网格，再改行距或优先级。不能通过减小硬间距、改网名、去掉禁区或删焊盘过关。保留失败证据。电源线细颈、回流、散热与反馈耦合要单独复核。
4. 只把 OFFLINE_OK 报告为离线通过。原生文件回读、真实工程回读、设计规则检查和实物验证分别记录。按 [验收与交接](references/review.md) 核实实际文件。不得清空原工程、切换全局模式或把放行阻塞项改成通过。需要真实编辑时先确认用户已授权目标副本。

交付给用户两层预览、可复跑命令、各候选结果、未通过项和下一步。若 BOARD 或网络发生改变，重新生成本轮证据。
