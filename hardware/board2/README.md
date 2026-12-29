# Board2 · 控制与供电载板

[三板总览](../README.md) · [设计分工](../README.md#设计分工) · [下载 LR2012-Carrier-Board2.epro2](LR2012-Carrier-Board2.epro2?raw=true) · [可编辑目录工程](source/) · [复查记录](review.json)

在 P1 查看供电，P2 查看 STM32F103C8T6 及外围，P3 查看控制信号。在 PCB2 上可见模块安装区、电源接口和按键。

## PCB2 · AI 布局布线

[![控制与供电载板 PCB 实际复开画面](pcb.png)](pcb.png)

**板框约 50 × 72 mm**　·　79 个器件　·　418 条直线段（源文件）　·　155 个过孔

## 打开与复核

使用嘉立创 EDA 专业版导入上方的 `.epro2`，或下载完整仓库后用桌面版打开 [source/LR2012-Carrier-Board2.eprj3](source/LR2012-Carrier-Board2.eprj3)。保留同级 pcb、sch 等子目录。原理图可从 [P1](source/sch/Schematic2/P1.esch2) · [P2](source/sch/Schematic2/P2.esch2) · [P3](source/sch/Schematic2/P3.esch2) 查看，PCB 文件见 [PCB2](source/pcb/PCB2.epcb2)。

本次在独立副本中打开 Board2，按本地工程已有规则计算，飞线为 0，PCB DRC 为 1 条网表同步提示（Import Changes）。编辑器导出的 PCB 记录与归档一致。文件格式校验也有必填字段缺失与原理图悬空引用提示，详细位置与检查限制见[验证说明](../README.md#复开与检查)。当前状态为待工程复核。

## 原理图预览

点击各页可查看原始导出画面，检查引脚和标注细节请打开可编辑源文件。

### P1 · 供电 · AI 绘制

[![P1 原理图](P1.png)](P1.png)

### P2 · 主控与模块接口 · AI 绘制

[![P2 原理图](P2.png)](P2.png)

### P3 · 按键与状态指示 · AI 绘制

[![P3 原理图](P3.png)](P3.png)
