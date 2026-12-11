# 案例 4：PCB 布局布线进度（执行模型：K3.1 Pro）

## 当前状态：原理图已闭环，准备 PCB 评审方案；尚未开始 PCB

- 已阅读 `tests/case4_pcb_layout/prompt_case4_pcb.md` 及 `docs/AI_硬件设计工作规范.md`。
- 尚未调用 PCB CLI，未创建或修改板框、封装、器件位置、布线及敷铜。
- 开工门槛：先提交板框/层叠/50Ω 阻抗/半孔/散热方案供用户批准；用户批准前不动 PCB。

## 原理图开工门槛复核

- R20 已将 P23 的 L30 修正为 5.6nH 串联输入匹配。
- R21 已将 LR2012 目标符号 EP 从 0 改为 33，补齐目标器件与原封装的关联；U3 原位置不变。
- 三页在线保存、关闭重开后，P21/P22/P23 器件数为 44/25/23，位号无重复；ERC `error=0`、`fatalError=0`。
- 最终网表核对通过：GND 仅发生 `U3-0 → U3-33`，其它网络及 92 个器件记录不变。
- 证据：`eda-work/case3_r21_reopen_verify.json`、`eda-work/case3_r21_online_reopen.net`、`eda-work/case3_r21_netcheck_final.json`、`docs/p21_u3_ep33_r21_k31pro.png`、`docs/p23_l30_ep33_r21_k31pro.png`。

## 下一步

1. 阅读官方评估板 PCB 和 PA 封装/散热资料，编制板框、层叠、50Ω、半孔、散热及大电流方案。
2. 输出文字评审方案并等待用户批准；批准前不调用 PCB CLI。
