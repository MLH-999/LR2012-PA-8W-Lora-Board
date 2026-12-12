# 进度：LR2012 一级原理图与一级 PA（执行模型：K3.1 Pro）

## 当前状态：R5 已修复 VBAT/VPAX 实际断线，在线重开与 34 项检查通过（2026-12-12）

- 工程：`redacted_user/LR2012一级原理图`；P21 为 LR2012 主体，P22 为一级 PA。
- 三轮均执行“写入→`waitForAllDocsConsistent`→读回→ERC→Protel2 网表→截图→在线保存”。未重画整页，未改动 SPI/BUSY/NRESET 等控制口的直连方式。
- 最终在线保存后，P21、P22 均关闭并重开；P21=43 个器件、P22=25 个器件。重开前后均为 44 个网络、68 个器件，网络和器件内容语义一致；C52～C55 容值显示也保持。
- R4 当时唯一 `fatalError` 是用户自行处理的 U3 `MISSFOOTPRINT`；R21 已补齐目标器件封装关联并修正 EP33，当前 ERC `error=0`、`fatalError=0`，其余为既有警告。
- R1～R3 证据：`eda-work/k9_finalize.net`、`eda-work/k9_finalize_result.json`、`eda-work/k9_finalize_checks.json`、`eda-work/k9_online_reopen.net`、`eda-work/k9_online_reopen_result.json`、`eda-work/k9_online_reopen_compare.json`、`docs/p21_power_final_k31pro.png`。
- **R4 最新证据**：`eda-work/k10_fix_vpax.net`、`eda-work/k10_fix_vpax_result.json`、`eda-work/k10_fix_vpax_checks.json`、`docs/p21_vpax_fixed_k31pro.png`。R4 已在线保存；快速 ERC、网表、PA 回归及截图检查全部通过。

### R1：VDCC 磁珠互连（已完成）

- 用户裁决：U3-12（VDCC1）经磁珠到 U3-26（VDCC2），不外接 3V6；31/32 保持 NC。
- 新增 FB1=`BLM18PG121SN1D`，120Ω@100MHz、0603、额定 2A，立创 C14709。
- 原 12 脚侧 `VDCC` 旗标改为 `VDCC1`；26 脚及 C16=10µF、C17=100nF 保持在 `VDCC`。
- 网表：`VDCC1 = U3-12 + FB1-1`；`VDCC = FB1-2 + U3-26 + C16-2 + C17-2`。
- ERC error=0，无新增 MISSDEVICE；已在线保存。
- 证据：`eda-work/k9_r1_vdcc_result.json`、`eda-work/k9_r1_vdcc.net`、`eda-work/k9_r1_vdcc_checks.json`、`docs/p21_power_r1_k31pro_v2.png`。

### R2：VBAT 官方脚位馈电（已完成）

- VBAT 仅使用 U3-17；U3-31/32 保持 NC，未放置所谓 VBAT_IN 支路。
- 新增 FB2=`BLM18PG121SN1D`（0603、120Ω@100MHz、2A、C14709），从 P3V3 馈电。
- 新增 C52=470pF（CGA2B2C0G1H471J050BD，C3884342）和 C53=4.7µF（GRM155R61A475KEAAD，C77004），均为 VBAT 对地。
- 原 U3-17 的 P3V3 导线/旗标已改为 VBAT；P3V3 上其余负载未改。
- 网表：P3V3 含 FB2-1；`VBAT = U3-17 + FB2-2 + C52-1 + C53-1`；C52-2/C53-2 接 GND。
- ERC error=0，无新增 MISSDEVICE；已在线保存。
- 证据：`eda-work/k9_r2_vbat_result.json`、`eda-work/k9_r2_vbat.net`、`eda-work/k9_r2_vbat_checks.json`、`docs/p21_power_r2_k31pro.png`。

### R3：VPAX 初版（已由 R4 取代）

- 初版曾放 C54=100pF、C55=1nF；用户复核后确认该容值与官方参考不符，不再是当前设计。
- 历史证据：`eda-work/k9_r3_vpax_result.json`、`eda-work/k9_r3_vpax.net`、`eda-work/k9_r3_vpax_checks.json`、`docs/p21_power_r3_k31pro.png`、`docs/p21_power_final_k31pro.png`。

### R4：VPAX 按 490MHz 官方评估板修正（当前版本）

- 新增 FB3=`BLM18PG121SN1D`（0603、120Ω@100MHz、2A、C14709）。
- C54、C55 均更换为 2.2µF，料号 `CL05A225MQ5NSNC`、0402、立创 C12530；容值显示可见。
- 网表：`VPAX1 = U3-13 + C54-1 + FB3-1`；`VPAX = U3-2 + C55-1 + FB3-2`；C54-2/C55-2 接 GND。
- 快速检查：ERC error=0、无新增 MISSDEVICE；VDCC、VBAT、31/32 NC 及 PA 网络均未回退；截图确认布局和标注。
- 已在线保存。证据：`eda-work/k10_fix_vpax_result.json`、`eda-work/k10_fix_vpax.net`、`eda-work/k10_fix_vpax_checks.json`、`docs/p21_vpax_fixed_k31pro.png`。

### R21：LR2012 EP33 映射（当前版本）

- 封装 `QFN32_L5.0-W5.0-P0.5-EP3.6` 原本就有 1～32 和 33 共 33 个焊盘；将目标符号的 EP 从 0 改为 33，未新增封装或重画 P21。
- 目标器件 `LR2012IMLTRT` 已关联上述符号与封装；U3 保持原 primitiveId、位置、方向和全部其它引脚连接。
- 三页在线保存、关闭重开后，U3 共 33 个引脚，EP33 位于原坐标 `(380,225)` 并接 GND；ERC error/fatalError=0。
- 网表与 R20 相比仅 GND 的 `U3-0 → U3-33`，其它网络及 92 个器件记录不变。证据：`eda-work/case3_r21_reopen_verify.json`、`eda-work/case3_r21_online_reopen.net`、`eda-work/case3_r21_netcheck_final.json`、`docs/p21_u3_ep33_r21_k31pro.png`。

## LR2012 逐脚核对表

依据：`docs/LR20xx_Datasheet.pdf` 第 31～36 页、第 127 页、第 233 页，以及 `docs/LR2012_eval_module_sch_layout.pdf` 的 ANT_LF SubGHz 页。R1～R3 逐脚结果见 `eda-work/k9_pin_audit.json`；R4 后实时连接以 `eda-work/k10_fix_vpax.net` 和 `eda-work/k10_fix_vpax_checks.json` 为准。

| 引脚 | 名称 | 当前实时连接 | 核对结论 |
|---|---|---|---|
| 33 | EP/GND | GND | [x] R21 已统一符号引脚与封装焊盘编号，接地完整 |
| 1 | VR_PA | L6-2、C18=1nF、C11=470pF；两电容另一端接 GND | [x] 去耦齐全，470pF 在 VR_PA 而非射频链路 |
| 2 | VPAX2 | 与 C55=2.2µF、FB3-2 同网；C55 另一端接 GND | [x] 按 R4 完成，经 FB3 接 VPAX1 |
| 3 | NTC | 悬空 | [x] 未使用 NTC；规格书第 233 页明确可悬空 |
| 4 | XTA | Y2-1、C19-2 | [x] 32MHz 晶体连接完整 |
| 5 | XTB | Y2-3、C20-2 | [x] 32MHz 晶体连接完整 |
| 6 | VTCXO/VNTC | 悬空 | [x] 本设计使用普通晶体且未启用 TCXO/NTC 可选功能；未擅自增加外部电路 |
| 7 | DIO11 | 悬空 | [x] 未使用 DIO，按第 233 页悬空 |
| 8 | DIO10 | 悬空 | [x] 未使用 DIO，按第 233 页悬空 |
| 9 | DIO9 | 悬空 | [x] 未使用 DIO，按第 233 页悬空 |
| 10 | DIO8 | J2-7 | [x] 直连半孔 |
| 11 | DIO7 | R1-2、J2-6、R20-1（跨页） | [x] 跨页网络已合并 |
| 12 | VDCC1 | FB1-1 | [x] 仅经 FB1 输出至 VDCC2，未接 3V6 |
| 13 | VPAX1 | 与 C54=2.2µF、FB3-1 同网；C54 另一端接 GND | [x] 经 FB3 接 VPAX2，去耦完整 |
| 14 | LXB | L7-1 | [x] 与 LXA 分别接 L7 两端 |
| 15 | GND_DCC | GND | [x] 接地完整 |
| 16 | LXA | L7-2 | [x] L7=4.7µH，连接完整 |
| 17 | VBAT | FB2-2、C52=470pF、C53=4.7µF | [x] P3V3 经 FB2 馈电，去耦完整 |
| 18 | DIO6 | J2-5 | [x] 直连半孔 |
| 19 | DIO5 | J2-4 | [x] 直连半孔 |
| 20 | NRESET | R4-1、C21-2、J1-8 | [x] 保持既有复位电路，未加串联电阻 |
| 21 | MISO | J1-7 | [x] SPI 直连半孔 |
| 22 | MOSI | J1-6 | [x] SPI 直连半孔 |
| 23 | SCK | J1-5 | [x] SPI 直连半孔 |
| 24 | NSS | J1-4 | [x] SPI 直连半孔 |
| 25 | BUSY | J1-3 | [x] BUSY 直连半孔 |
| 26 | VDCC2 | FB1-2、C16=10µF、C17=100nF | [x] 磁珠后电容组保留，电容另一端接 GND |
| 27 | RFO_LF2 | 与 U3-28、L6-1、L2-1 同网 | [x] LF 发射输出连接完整 |
| 28 | RFO_LF1 | 与 U3-27、L6-1、L2-1 同网 | [x] LF 发射输出连接完整 |
| 29 | RFI_LF | L4-1 | [x] LF 接收输入连接完整 |
| 30 | GND | GND | [x] 接地完整 |
| 31 | NC（LR2012） | 悬空 | [x] 规格书第 35、233 页要求不连接 |
| 32 | NC（LR2012） | 悬空 | [x] 规格书第 35、233 页要求不连接 |

补充：Y2-2/Y2-4 接 GND，C19/C20=12pF 且另一端接 GND。**原理图连接核对通过，但 Y2 当前只标 `32MHz-3225`，采购晶体的实际负载电容 CL 尚未核实，因此 12pF 是否完全匹配仍待按采购型号确认。**

## PA 回归检查

- 最终重开网表再次通过既有 PA 检查：PA_IN 跨 P21/P22 合并；PA_OUT=U4-11+C48-2+C43-1；PA_EN 含 Q3-3、R23-1 及 C49/C50/C51；DIO7 跨页合并；3V6 网络未回退。
- C11=470pF 仍在 VR_PA 对地，未回到射频链路；R3 两端未短接。
- 证据：R4 最新网表 `eda-work/k10_fix_vpax.net`；电源检查 `eda-work/k10_fix_vpax_checks.json`。

## 上一轮 PA 修改已完成

- PA 输入匹配按 HTL7G06S009P 规格书重画；PA_EN 增加 4.7µF/1nF/100pF；C11=470pF 接 VR_PA 对地；电容容值显示完整；2301P 栅极 100K 支路未改。
- 两页已在线保存并关闭重开验证；ERC error=0，网表检查通过。
- 证据：`docs/p21_state_k31pro.png`、`docs/p22_state_k31pro.png`、`eda-work/p21p22_k8_online_reopened.net`、`eda-work/k8_online_reopen_verify_result.json`。
- GitHub commit：`94fe442c557157453680d34e7805f7805b19a952`。

## R5：VBAT/VPAX 电源断线修复（2026-12-12）

- 当前在线截图和逐脚网表发现：FB2、C52、C53、C54、C55 的所有引脚均无网络；VBAT 只剩 U3-17 单脚，VPAX 两侧去耦均未接入。此前仅凭 ERC=0 验收不充分，本轮以实际网表连接为准。
- 只补 10 根短导线，不改器件、位号、取值和布局：`P3V3 → FB2 → VBAT`，C52=470pF、C53=4.7µF 对地；C54=2.2µF 接 VPAX1 对地，C55=2.2µF 接 VPAX 对地。
- 最终网表：`P3V3` 含 FB2-1；`VBAT = U3-17 + FB2-2 + C52-1 + C53-1`；`VPAX1 = U3-13 + FB3-1 + C54-1`；`VPAX = U3-2 + FB3-2 + C55-1`；四只新增电容另一端均接 GND。
- 34/34 项检查通过，覆盖 VDCC、VBAT、VPAX、VR_PA、SIMO、32M 晶振、NRESET、射频开关供电和接地。除原先悬空的 FB2/C52～C55 共 10 个引脚外，其它器件引脚网络零变化。
- 已在线保存、关闭并重开 P21：重开前后均为 44 个器件、110 根导线；52 个网络语义完全一致；ERC `error=0`、`fatalError=0`。
- 证据：`eda-work/power_audit_r1_current.json`、`eda-work/power_audit_r1_current.net`、`eda-work/power_audit_r2_connected.json`、`eda-work/power_audit_r2_checks.json`、`eda-work/power_audit_r3_online_reopen.json`、`eda-work/power_audit_r3_online_reopen.net`、`eda-work/power_audit_r3_checks.json`、`eda-work/power_audit_r3_reopen_compare.json`。
- 最终截图：`eda-work/power_audit_P21_fixed.png`，已确认磁珠、电容和电源/地旗标之间导线连续。

## 本轮提交

- R1～R3 已提交并推送：`d7df1a31328ea8ef14d396176804f2d2f84f16d2`。
- R4 仅提交 VPAX 修正、快速检查证据、最终截图和本进度记录；不暂存 `eda-work/eda_local.py`，不纳入无关历史临时文件。
- R4 提交信息：`K3.1-Pro修正VPAX：补FB3磁珠并将两侧电容改为2.2uF`。
- R5 仅提交本轮 `eda-work/power_audit_*` 修复脚本、网表、审计结果和截图，以及本进度记录；不纳入其它无关文件。
