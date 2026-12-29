# Board1 · LR2012-8W 射频功放模块

[三板总览](../README.md) · [设计分工](../README.md#设计分工) · [下载 LR2012-PA-Board1.epro2](LR2012-PA-Board1.epro2?raw=true) · [可编辑目录工程](source/) · [复查记录](review.json)

在 P21 查看 LR2012，再沿 P22、P23 找到功放链路。PCB1 的上下两排半孔与载板上的模块位对应。

## PCB1 · MLH-999 手工布局布线

[![LR2012 射频功放模块 PCB 实际复开画面](pcb.png)](pcb.png)

**板框约 42.3 × 17.4 mm**　·　83 个器件　·　384 条直线段　·　213 个过孔

## 打开与复核

使用嘉立创 EDA 专业版导入上方的 `.epro2`，或下载完整仓库后用桌面版打开 [source/LR2012-PA-Board1.eprj3](source/LR2012-PA-Board1.eprj3)。保留同级 pcb、sch 等子目录。原理图可从 [P21](source/sch/Schematic1/P21.esch2) · [P22](source/sch/Schematic1/P22.esch2) · [P23](source/sch/Schematic1/P23.esch2) 查看，PCB 文件见 [PCB1](source/pcb/PCB1.epcb2)。

本次在独立副本中打开 Board1，按本地工程已有规则计算，飞线为 0，PCB DRC 为 1 条网表同步提示（Import Changes）。编辑器导出的 PCB 记录与归档一致。文件格式校验也有必填字段缺失与原理图悬空引用提示，详细位置与检查限制见[验证说明](../README.md#复开与检查)。当前状态为待工程复核。

## 原理图预览

点击各页可查看原始导出画面，检查引脚和标注细节请打开可编辑源文件。

### P21 · LR2012 收发电路 · AI 绘制

[![P21 原理图](P21.png)](P21.png)

### P22 · 一级功放 · AI 绘制

[![P22 原理图](P22.png)](P22.png)

### P23 · 二级功放 · AI 绘制

[![P23 原理图](P23.png)](P23.png)
