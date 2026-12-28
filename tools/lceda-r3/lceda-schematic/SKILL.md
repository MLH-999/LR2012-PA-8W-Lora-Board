---
name: lceda-schematic
description: 用嘉立创 EDA 专业版创建、布线、审阅和美化电路原理图。支持从器件清单、实测符号、引脚网表和行列草图出图，也能检查已有 schematic-plan/1。用于原理图任务，PCB 布局布线另行处理。
---

# 立创原理图 · RC30.2-R1 联用版

先读 [R1 操作与验收](../R1.md)。独立新工程采用本轮首份完整基准，在线画布写线仅限新空白页试用。


独立设计优先读 [RC30.2 实操](../RC302.md)。保留首版约束。用 localrails 处理公共网跨区交叉，适用的双层升降压先用 cluster，再 screen 和 handoff。其余拓扑按通用流程。

独立设计测试请按 ../INDEPENDENT.md 从本次设计输入生成新图。跳过下方芯片示例、demo 和旧图。

请先看 [RC30 手册](../RC30.md)。TPS63020DSJR 的新参考为 examples/gpt-tps/dsjr13-revB.json，对照 TI Rev.I 图 7 和真实封装检查，不能使用旧 demo 作电路依据。先用 draw --tune --fast --attempts 2 --max-crossings 0。无 Value 且 Name 为空的器件会尝试以计划值补全 Name，仍要看真实截图和属性读回。联机收尾导出整工程并用上级 archive_check.py 对照计划。

从含本文件的目录运行命令。把器件选择、管脚功能和电气意图交给模型，把坐标、导线路径、节点和文字位置交给脚本。先只加载此说明。Python 3.9+，完整检查需要 Pillow。

## 第一次运行

```powershell
python -X utf8 canonical/clean.py demo --out demo-01 --max-crossings 0
```

打开 `demo-01/preview.svg`。只读 `report.json` 的 status、metrics 和失败的 trial。每次使用新的输出目录。示例的工程号和图框是测试数据，不能用于正式写入。

## 按现有材料选择路径

- **新原理图**。参照 [13 器件样例](examples/gpt-tps/recipe.json) 写 recipe。器件按位号列出 lcsc、value、nets。nets 的键是实际脚号，空字符串仅给已确认 NC 的脚。先核对数据手册的供电、极性、裸焊盘、使能和反馈，再按 [操作说明](references/workflow.md) 取库几何和本页图框，运行 draw。
- **有未布线 plan**。保留原坐标用 `python -X utf8 canonical/clean.py route --plan input.json --out review-01`。想重排时增加 `--grid grid.json`。已有导线或旗标时先用 `audit --plan input.json`，保留原图。另做改版应从布线前的副本起步。
- **已有工程**。先核对打开的工程和页，保留原有工作。当前执行器只在已授权空白页新建。不要把原页当作测试页。旧计划的联机流程、故障恢复见 [操作说明](references/workflow.md)。

## 先查电路

有 recipe 和库几何时，先跑 `python -X utf8 canonical/clean.py check --recipe recipe.json --inspect symbols.json`。已有 plan 用 `python -X utf8 canonical/clean.py check --plan plan.json`。遇到 ELEC_INCOMPLETE，查制造商资料和设计意图，逐项改正后再画正式图。不能直接照抄排版样例。NO_PROFILE 表示缺少该器件专用规则，NO_FINDINGS 只表示已检查项无发现。详见 [电路核查与示例](references/design-review.md)。

## 排版口诀

1. rows 逐行从上往下写，空格分列，点号占空位。例 `C1@270 . U1 . C2@270`。@ 后是绝对逆时针角度，坐标 y 向上。每个位号恰好出现一次。
2. 主芯片居中，输入输出顺着实际脚位展开。并联电容同排同向，分压电阻同列，电感跨接开关脚的一侧。芯片两侧留一格走线。优先共用短主干。
3. globalNets 仅列允许用同名网分区的公共电源与地。关键反馈、时钟和开关节点用连续线。需要强制共用局部主干时，用 railGroups 指定同一公共网的脚号集合。不要为减少交叉更改网络。
4. 预览逐项看引脚方向、交叉是否无点、T 形分支是否有点、网名是否紧靠所属线、位号和数值是否遮挡。先挪动一行或一列再试。持续失败输出具体器件、网络和原因，保留上次正确版本。

## 自动试排

对 draw 或带 --grid 的 route 加 `--tune`，最多试五组间距。定稿前比较预览，保存 selected-input.json。只要交叉上限明确，加入 `--max-crossings N`。失败先看简报中 errors 的位号和实测距离。网表、NC 与实测符号保持原样。

### 遇到密集引脚时

- 先看实测符号，别按封装或器件数放弃。五组间距都越界时，--tune 会自动收起全空行列并按实测尺寸分配间隔。只想做这一步就用 --fit。若空列是有意预留的通道，用固定行列，不开这两个选项。
- LAYOUT_OUTSIDE_FRAME 看 reason 的器件及边界。ROUTE_NO_PORT 看 blockers 和 example.source，只挪挡路的器件或给相邻引脚错开出线口。不要循环缩小净距。
- 多路先分区。仅把可分段的公共电源和地放入 globalNets。不要将全板所有地脚强制塞进同一 railGroups 子组。布通后仍需检查长回线与交叉，参考 [六张对照图](examples/dense/README.md)。

## 验收

只接受当前输出目录的 OFFLINE_OK 作为离线候选。同时读 designReview.status、blocked 和 unverified。设计为 BLOCKED 时只可交付有标注的排版练习或问题报告。COMPLETE_WITH_BLOCKED 不得宣布电路完成。只有明确授权且目标页、Board、实测图框都匹配时才进入联机流程。联机结果以实际回读网表、DRC、文字和截图为准。禁止将预览、Mock 或历史日志作为本次实画证据。
