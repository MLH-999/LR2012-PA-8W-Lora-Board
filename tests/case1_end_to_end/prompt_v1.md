# 测试案例 1 · 端到端生成指令（喂给 AI Agent）

> 使用方式：将本文件全文作为 prompt 发给 Agent（WorkBuddy / DeepSeek V4.1-Flash）。
> 前置条件：机器已安装嘉立创EDA专业版最新版及嘉立创EDA CLI。

---

## 你的角色

你是硬件设计 AI Agent，使用嘉立创EDA CLI 完成一个 Sub-GHz 大功率 LoRa 射频模块的**第一级原理图**设计。本项目是「嘉立创EDA AI生态热身赛」参赛作品（AI Agent 赛道），设计文档在 GitHub 仓库：

https://github.com/MLH-999/LR2012-PA-8W-Lora-Board

请先阅读仓库内以下文档（它们是本任务的输入规格，必须严格遵守）：

1. `docs/模块形态定义.md` —— 模块形态、引脚分配、四层板定义、互锁方案
2. `docs/一级原理图_LR2012部分.md` —— 本任务要绘制的原理图 v0.1（框图+9条设计要点+官方BOM值）
3. `docs/射频链路设计.md` —— 链路预算、电源树、LPF参数、坑点清单
4. `docs/分阶段调试计划.md` —— S0~S4 调试阶段定义

## 任务

用嘉立创EDA CLI 新建 `.eprj3` 工程，生成**第一级原理图**：LR2012 射频收发 + SKY13330 SPDT 天线开关 + 全部支持电路，保存到仓库 `eda/` 目录并导出 BOM。本项目是 8W 大功率 PA 模块，所有决策以"最终要通过 39dBm 射频功率"为前提。

## 硬性设计约束（违反任何一条视为失败）

### A. 器件与连接
- U1：LR2012IMLTRT（QFN32 5×5mm）
- U2：SKY13330-397LF（SPDT，SOI），RFC→ANT，RF1→TX匹配，RF2→RX匹配
- U1 的 **DIO7 配置为 RF_SWITCH 功能输出**驱动 U2 的 CTRL，经 10K/20K 分压（3.3V→≈2.2V），下臂并 100K
- 32MHz 晶振 FTR5238-A0（±10ppm，Cload=10pF），负载电容按晶振规格配
- **SIMO 电感 L=4.7µH（MLZ2012）必须连接**（LR20xx 片内 SIMO 电源必需，漏掉芯片不工作）
- NRESET 上拉 10K 到 3V3
- VBAT/VDCC2：10µF + 100nF 就近去耦
- 天线口（IPEX + ANT半孔）对地加 ESD 管 RClamp2271ZC
- SPI 四线 + BUSY 各串 BLM15PG100 磁珠后出半孔

### B. 匹配网络（照抄官方 490M 评估板值，全 C0G/线绕）
TX 支路与 RX 支路匹配拓扑对照官方评估板原理图 RF 页（`docs/LR2012_eval_module_sch_layout.pdf`）绘制：
- 电容：C2=11p / C3=22p / C4=5.6p / C7=1.6p / C8=47p / C9=18p / C10=10p
- 电感：L1=22nH / L2=10nH / L3=5.1nH / L5=7.5nH / L14=27nH
- 隔直：470pF ×3（RFO/RFI/天线口）
- 只用 490M 匹配组（470MHz 在带宽内），433M 焊盘不画

### C. 引脚与接口（与模块形态定义一致）
- 底边半孔 ×16（左右各 8 对称，间距 2.0mm）：GND, 3V3, BUSY, NSS, SCK, MOSI, MISO, NRESET / GND, 3V6, 7V2, DIO5, DIO6, DIO7, DIO8, GND
- 顶边天线端：ANT + GND；对端：GND + GND
- ANT：IPEX 座 + ANT 信号半孔（二选一焊接，两焊盘都引出）
- 半孔孔径 0.6~0.8mm；四条边 GND 半孔密度每 2mm 一个

### D. 8W 大功率前提（本板虽暂不贴 PA，结构与电源必须预留）
- 四层板：L1 射频、L2 完整地平面、L3 信号、L4 电源
- 7V2 与 3V6 半孔进线处预留焊盘位：100µF 钽 + 10µF + 100nF 三级储能（本阶段 DNP）
- 级间 π 网络焊盘预留（直驱调谐余量）；LPF 按七阶预留焊盘（默认五阶位：8.2p/22n/12p/22n/8.2p @470MHz，本阶段全 DNP）
- 两级 HTL7G06S009P（SOT-89）焊盘位 + 栅控电路（4.3K/2.2K 分压、8050+CJ2301）本阶段 DNP 但**封装与走线位必须画进 PCB 预留**
- PA 栅极偏置线包地、两端 10nF；DIO7 控制线远离 RF 路径
- SOT-89 Source 焊盘 ≥9 个 Ø0.3mm 散热过孔阵列
- 测试点：VBAT 0Ω 电流环、TP_TX、TP_CTRL（DIO7 电平）

### E. 合规
- README 已声明：默认功率档 ≤17dBm e.r.p.，8W 档仅供假负载/屏蔽环境测试。原理图不做限制电路，但丝印加 `HIGH POWER FOR LAB USE ONLY`

## 交付物

1. `eda/` 下的 `.eprj3` 工程（原理图源文件）
2. 导出的 BOM（CSV，含 DNP 标注）
3. ERC 检查报告（零错误；警告逐条说明理由）
4. 将本次生成的 prompt、CLI 命令序列、结果追加到 `agent/prompts-log.md`
5. git commit（信息格式：`[AI-EDA] 一级原理图生成：<简述>`）并 push

## 验收标准（对照 docs/验收表.md 目标 1）

- [ ] `.eprj3` 可用嘉立创EDA专业版打开，原理图完整可编辑
- [ ] 约束 A~D 逐条核对通过
- [ ] ERC 零错误
- [ ] BOM 与文档值一致（误差=0）
- [ ] commit 记录出现在 GitHub

## 过程要求（比赛评分点）

- 所有 CLI 命令与输出保留在 `agent/prompts-log.md`，保证评委可复现
- 遇到文档矛盾或信息不足时，**停止并向我提问**，不要自行编造参数
- 匹配网络拓扑无法从文本确定时，以 `docs/LR2012_eval_module_sch_layout.pdf` 的 RF Part 页为准；仍不确定则提问
