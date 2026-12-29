# MINI Rev B · LR2012 无外置 PA

[三板总览](../README.md) · [设计分工](../README.md#设计分工) · [下载 LR2012-MINI-490-CR2450-B.epro2](LR2012-MINI-490-CR2450-B.epro2?raw=true) · [可编辑目录工程](source/) · [复查记录](review.json)

使用 STM32U031K8U6、LR2012 和纽扣电池座。P1 为主控与电源，P2 为射频部分。此板独立使用，工程内的 Board1、PCB1 属于 MINI。

## PCB1 · AI 布局布线

[![LR2012 MINI · 无外置 PA · Rev B PCB 实际复开画面](pcb.png)](pcb.png)

**板框约 32 × 31 mm**　·　64 个器件　·　346 条直线段　·　95 个过孔

## 打开与复核

使用嘉立创 EDA 专业版导入上方的 `.epro2`，或下载完整仓库后用桌面版打开 [source/LR2012-MINI-490-CR2450-B.eprj3](source/LR2012-MINI-490-CR2450-B.eprj3)。保留同级 pcb、sch 等子目录。原理图可从 [P1](source/sch/Schematic1/P1.esch2) · [P2](source/sch/Schematic1/P2.esch2) 查看，PCB 文件见 [PCB1](source/pcb/PCB1.epcb2)。

本次在独立副本中打开 Board1，按本地工程已有规则计算，飞线为 0，PCB DRC 为 0 条。编辑器导出的 PCB 记录与归档一致。文件格式校验会提示缺少必填字段，详细位置与检查限制见[验证说明](../README.md#复开与检查)。当前状态为待工程复核。

## 原理图预览

点击各页可查看原始导出画面，检查引脚和标注细节请打开可编辑源文件。

### P1 · 主控与供电 · AI 绘制

[![P1 原理图](P1.png)](P1.png)

### P2 · 射频电路 · AI 绘制

[![P2 原理图](P2.png)](P2.png)
