# Board2 · LR2012 发射载板 · 3S 单电池版

[下载独立工程](LR2012-Carrier-Board2.epro2?raw=true) · [可编辑源码](source/) · [BOM](BOM.csv) · [逐脚核对](Pin-check.csv) · [下载离线器件查询页](placement.html?raw=true) · [验收数据](review.json) · [三板总览](../README.md)

**打样前复核版，未做生产放行。** 当前板框为 **53 × 100 mm**，四层，116 个器件，385 个焊盘，207 个过孔。旧版 50 × 72 mm 载板的尺寸和接线不再适用。板上保留 [Board1 射频模块](../board1/)的 27 个独立焊盘。

[![Board2 在立创 EDA 专业版复开后的元件面](pcb.png)](pcb.png)

## 电池和操作区

正看元件面，SMA 朝上。下沿由左到右是 Type-C、电池座、电池开关和发射按键。

[![原工程下方接口和极性标注](controls.png)](controls.png)

| 位号 | 接线和用途 |
|---|---|
| J502 | 唯一供电入口。3.96 mm 两针 VH 电池座，左侧方焊盘 1 接电池包 P+，右侧 2 接 P−。无独立反接保护。 |
| J501、U501 | Type-C 仅用于 IP2326 充电。设计要求 5 V 且 CC 声明 3 A。充电输入有效时 U504 关断 Q502，主板断电。 |
| SW501、SW401 | SW501 控制电池放电。右下方 SW401 为发射键，接 PB5，按下接地。 |
| D407、D501 | D407 为 PA11 低电平点亮的对码灯，闪烁逻辑由固件控制。D501 指示充电。 |

原 12 V 输入 J201、支路 F201、合路二极管 D201 和 D502、外接 NTC 插座 J503 已移除。保留电池保险 F501。IP2326 第 4 脚经 R509（51 kΩ）接地，**主板不检测电芯温度**。设计要求电池包自带逐节保护、均衡和独立的充电高低温保护，采用同口充放电的 3S 锂离子电池包。总充电电压典型值 12.5 V，电池端电流设计值约 0.75 A，均待实测。参数依据见 [IP2326 规格书](https://datasheet.lcsc.com/datasheet/pdf/6aa3821340da5e73caf821c7fe4760e8.pdf?productCode=C5441281#page=8)。

## 打样前核对

- 在立创 EDA 专业版导入上方单板工程，或保留完整 `source` 目录并打开 [LR2012-Carrier-Board2.eprj3](source/LR2012-Carrier-Board2.eprj3)。工程树应只有 Board2、Schematic2 的 P1 至 P4 和 PCB2。
- 核对四层叠层、板边外伸件、电池座极性与模块焊盘配合，检查铜皮、网表差异和加工厂 DFM。BOM 有 24 件沿用器件缺少立创料号。表格坐标仅供定位，不能直接作贴片机文件。把 `placement.html` 下载到本地后可离线搜索位号。
- 首件仍需验证电池保护配合、充电终止与温升、插拔互锁、负载瞬态和射频表现。未进行实物测试。

## 编辑器复核范围

立创 EDA 专业版 4.1.128 独立复开单板目录副本，PCB DRC 0，飞线 0，原理图 0 错误，仍有 32 条 `NETOBJECTONGRID` 和 1 组 `ATTRMATCHCODE` 警告。355 个逻辑脚的原理图、PCB 网表与原工程相符。模块独立焊盘单列。再导出的 PCB 和四页原理图与公开归档的图元记录一致，比较时忽略文档头和编辑器占位记录。

单文档格式校验仍有缺失字段和悬空引用，明细见 [review.json](review.json)。P1 归档有一条无父图元的历史 `12V_IN` 属性，当前网表没有该供电网络。PCB2 源文件有 613 条 `LINE`，编辑器接口返回 612 条。差异为上一版已有的一条约 0.0007 mm 的 `PTT_N` 记录，保留原始数据，制板前需核对 CAM 输出。

## 原理图

| [P1 · 稳压与供电](source/sch/Schematic2/P1.esch2) | [P2 · 主控与模块接口](source/sch/Schematic2/P2.esch2) |
|:---:|:---:|
| [![P1](P1.png)](P1.png) | [![P2](P2.png)](P2.png) |
| [P3 · 按键、指示灯和电量采样](source/sch/Schematic2/P3.esch2) | [P4 · Type-C 充电和电池互锁](source/sch/Schematic2/P4.esch2) |
| [![P3](P3.png)](P3.png) | [![P4](P4.png)](P4.png) |
