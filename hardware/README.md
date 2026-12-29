# LR2012 三板工程

[返回比赛首页](../README.md) · [全部文件的 SHA-256](SHA256SUMS) · [离线核对脚本](../tests/verify_board_projects.py)

Board1 是射频模块，Board2 提供模块安装位、供电和主控。MINI 是独立的纽扣电池方案。点击板图进入对应的原理图和 PCB 页面。

| Board1 · 射频功放模块 | Board2 · 控制与供电载板 | MINI Rev B · 无外置 PA |
|:---:|:---:|:---:|
| [<img src="board1/pcb.png" width="295" alt="LR2012-PA-Board1 复开图">](board1/README.md) | [<img src="board2/pcb.png" width="295" alt="LR2012-Carrier-Board2 复开图">](board2/README.md) | [<img src="mini/pcb.png" width="295" alt="LR2012-MINI-490-CR2450-B 复开图">](mini/README.md) |
| 42.3 × 17.4 mm · 83 件 | 50 × 72 mm · 79 件 | 32 × 31 mm · 64 件 |
| [查看图纸](board1/README.md) · [下载工程](board1/LR2012-PA-Board1.epro2?raw=true) | [查看图纸](board2/README.md) · [下载工程](board2/LR2012-Carrier-Board2.epro2?raw=true) | [查看图纸](mini/README.md) · [下载工程](mini/LR2012-MINI-490-CR2450-B.epro2?raw=true) |

## 在工程树里找图纸

| 工程 | 板卡与 PCB | 原理图 | 识别特征 |
|---|---|---|---|
| [射频模块](board1/source/) | Board1 → PCB1 | Schematic1 / P21、P22、P23 | LR2012、外置 PA、半孔接口 |
| [控制载板](board2/source/) | Board2 → PCB2 | Schematic2 / P1、P2、P3 | STM32F103C8T6、供电和按键 |
| [MINI Rev B](mini/source/) | 独立工程 Board1 → PCB1 | Schematic1 / P1、P2 | STM32U031K8U6、LR2012、无外置 PA |

前两份从同一份「LR2012一级原理图」工程按板卡拆出。两个工程可独立打开，分别保留相应图页、PCB 和关联器件库。工程副本已移除账户资料。MINI 沿用已更正芯片名的 Rev B，按工程和板上丝印使用 **LR2012-MINI-490-CR2450-B**。板框尺寸由源文件轮廓换算，外伸连接器另计。

## 复开与检查

在嘉立创 EDA 专业版中，将三份目录工程分别复制到新的独立目录打开。逐一核对工程树、原理图和 PCB，再从打开的副本导出并比较全部 PCB 图元记录。检查使用保存的铜区与工程规则，未改变布线。数字按 PCB 中的元件对象、直线记录与过孔统计。

| 工程 | 原理图页 | 元件 | 直线段 | 过孔 | 飞线 | 当前副本的 PCB DRC |
|---|---:|---:|---:|---:|---:|---|
| [Board1](board1/review.json) | 3 | 83 | 384 | 213 | 0 | 1 条网表同步提示 |
| [Board2](board2/review.json) | 3 | 79 | 418 | 155 | 0 | 1 条网表同步提示 |
| [MINI Rev B](mini/review.json) | 2 | 64 | 346 | 95 | 0 | 0 条 |

**复核重点**　Board1、Board2 均报告 `Netlist Error / Import Changes`。将原理图与对应 PCB 的变更预览逐项对照，特别留意手工焊盘与连接器。历史 R22 跑在布线前的设计上，当前数字仅对应此次打开的三份副本。

CLI 对单文档做格式校验时仍报必填字段缺失，涉及封装、符号或图元显示属性，Board1 的 P21、P23 及 Board2 的 P1 还有悬空引用提示，Board2 的 P1 另有一处线组引用提示，详见上表对应的 `review.json`。复开记录覆盖项目树与 PCB 图元。原理图与 PCB 的最终一致性、敷铜重建、DFM 以及实物性能仍需独立验收。8 W 为设计目标。

## 下载与复现

下载单板时，点击表中的「下载工程」，在嘉立创 EDA 专业版导入 `.epro2`。需要查看源文件时，下载仓库并保留各自 `source` 目录，在桌面版打开其中的 `.eprj3`。示例工程请复制后编辑。

在完整仓库根目录运行以下命令，使用 Python 3.10 及以上版本的标准库即可。

~~~sh
python tests/verify_board_projects.py
~~~

脚本对照 SHA-256 检查文件，再逐板比对归档与可编辑源码中的图页、PCB、器件、直线、过孔及覆铜定义。三行 MATCH 表示归档和源码核对一致。画面与 DRC 摘要为本次编辑器的检查记录。离线命令仅读取本地文件。
