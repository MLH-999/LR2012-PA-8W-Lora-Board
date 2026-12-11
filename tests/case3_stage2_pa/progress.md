# 案例 3：P23 二级 PA 增量改版进度（执行模型：K3.1 Pro）

## 当前状态：电气设计与符号布局整理均已完成并在线保存（2026-12-11）

- 工程：`redacted_user/LR2012一级原理图`；P21=LR2012 主体，P22=一级 PA，P23=二级 PA。
- 目标：一级 `PA_OUT≈27dBm` 直接驱动二级 HTL7G06S009P；二级 7.2V、IDQ≈200mA、目标输出约 39dBm（8W）。
- 未增加级间衰减器；保留 SKY13330；输出串联隔直电容 C62=100pF；TPS62933F 不属于本射频模块，7.2V 由后续主板提供。
- P22 完全未改。P21 仅将 U4-11 的网络旗标由 `PA_OUT` 改为 `PA2_OUT`，其它器件、导线和网络未改。
- 最终 ERC：`type=error` 为 0；唯一 `fatalError` 是用户自行处理的 U3 `MISSFOOTPRINT`，无新增 `MISSDEVICE`/`MISSFOOTPRINT`。
- P21/P22/P23 已分别在线保存、关闭并重开。重开后 P21=44、P22=25、P23=23 个器件，全工程位号无重复；92 个器件记录及 51 个网络与保存前语义完全一致。
- R14～R17 根据用户截图整理 P23：C57/C58/L30/C69 接地符号上移，R32/C66/C67/C68 下移并拉开水平间距，位号和容值移到器件右侧；C68 额外上移以避开图框。只改布局，电气连接未变。
- 布局整理后再次在线保存并关闭重开 P23；R32/C66/C67/C68 坐标和 6 条备注保持，92 个器件及 51 个网络与整理后保存前完全一致。证据：`eda-work/case3_r17_layout_reopen.json`、`eda-work/case3_r17_reopen_compare.json`。

## 最终链路

```text
一级 PA_OUT（P22 输出匹配）
  → C56 100pF
  → C57/C58 15pF 对地、L30 5.6nH 对地、C69 NC 对地
  → Q_PA2 栅极（R30 51Ω 将 PA2_VGG 共路径接入栅极）
Q_PA2 漏极
  → C70 NC 对地、C59/C60 22pF 对地
  → L31 手绕串联线圈
  → C61 8pF 对地
  → C62 100pF 串联隔直
  → PA2_OUT
  → P21 U4-11 / SKY13330 RF2
```

- 栅偏：`PA_EN → R31 1.00kΩ → PA2_VGG → R32 2.87kΩ → GND`；PA2_VGG 经 R30=51Ω 接栅极。
- 分压计算：`VGG=3.3×2.87/(1.00+2.87)=2.447V`（空载），对应规格书曲线估算 IDQ≈200mA；打样以实测为准。
- 二级 PA_EN 与一级及射频开关控制保持同源，发射时两级同时开启。
- 馈电：`7V2 → FB4 → 7V2_PA`；C63=10µF/50V、C64=1nF、C65=100pF 对地；经 L32 向漏极馈电。
- L31/L32 是实体手绕线圈；规格书中的其它 nH 微带等效方块没有建成实体器件，仅在图上保留长度备注。

## P23 器件清单

| 位号 | 值 / 型号 | 用途与备注 |
|---|---|---|
| Q_PA2 | HTL7G06S009P | 二级 PA，SOT-89，工程库器件及封装绑定正常 |
| FB4 | BLM31KN121SH1L | 120Ω@100MHz、6A、1206，7V2 馈电磁珠 |
| L30 | LQW18AN5N6D00D | 5.6nH，栅极匹配对地 |
| L31 | AIR_COIL_4T_ID1.2_D0.4 | 0.4mm 漆包线、内径 1.2mm、4 匝，输出串联匹配 |
| L32 | AIR_COIL_8T_ID1.5_D0.8 | 0.8mm 漆包线、内径 1.5mm、8 匝，漏极馈电；打样重新调匹配并测温 |
| R30 | 51Ω，0402WGF510JTCE | 栅偏共路径串阻 |
| R31 | 1.00kΩ | PA_EN 至 PA2_VGG 上分压 |
| R32 | 2.87kΩ | PA2_VGG 至 GND 下分压 |
| C56 | 100pF | 二级输入串联隔直 |
| C57、C58 | 15pF | 输入匹配对地 |
| C59、C60 | 22pF | 漏极输出匹配对地 |
| C61 | 8pF | L31 后匹配对地 |
| C62 | 100pF | 二级输出串联隔直，按用户裁决执行 |
| C63 | 10µF/50V | 7V2_PA 馈电去耦 |
| C64 | 1nF | 7V2_PA 馈电去耦 |
| C65 | 100pF | 7V2_PA 馈电去耦 |
| C66 | CL31B475KAHNNNE，4.7µF/25V | PA2_VGG 滤波 |
| C67 | 1nF | PA2_VGG 滤波 |
| C68 | 100pF | PA2_VGG 滤波 |
| C69、C70 | NC(DNP) | 栅极、漏极匹配调试预留，不贴片 |

## 电源、散热和开关风险

- `Pout=8W≈39.03dBm`；按效率 60% 的保守档计算：`IDD≈8/(7.2×0.60)=1.852A`。
- 馈电设计目标 ≥4A（大于 2 倍裕量）；建议走线 ≥2.5mm 或等效铺铜，最终以热实测为准。
- 预计耗散：`Pdc≈13.33W`，`Pdiss≈13.33-8=5.33W`；SOT-89 散热盘接 GND，并要求热过孔及大面积铺铜。
- SKY13330 在 39dBm 时相对 40dBm 绝对最大输入仅 1dB 裕量；原理图已挂风险备注，打样限制连续满功率并测温。
- 微带备注：输入 3/5/2/4mm、栅偏 2mm、漏极 3+3/5/4mm；7V2_PA→L32 为 20mm，L32→漏极为 4mm。
- 计算证据：`eda-work/case3_design_calculations.json`、`eda-work/case3_calculations.py`。

## 最终逐网验收

最终依据：`eda-work/case3_r13_online_reopen.net`、`eda-work/case3_r13_netcheck_final.json`。

| 网络 | 最终节点 | 结果 |
|---|---|---|
| PA_OUT | C43-1 + C48-2 + C56-1 | [x] 一级输出接二级输入，U4-11 已移出 |
| PA2_OUT | C62-2 + U4-11 | [x] 二级输出接开关 RF2 |
| PA_EN | R23-1 + Q3-3 + C49-1 + C50-1 + C51-1 + R31-1 | [x] 两级 PA 同源 |
| 7V2 | J2-3 + FB4-1 | [x] 模块电源输入 |
| 7V2_PA | FB4-2 + C63-2 + C64-2 + C65-2 + L32-1 | [x] 磁珠、三级去耦及馈电线圈齐全 |
| PA2_VGG | R31-2 + R32-2 + C66-2 + C67-2 + C68-2 + R30-1 | [x] 分压、滤波及栅偏共路径齐全 |
| 栅极输入匹配 | C56-2 + C57-2 + C58-2 + L30-2 + C69-2 + R30-2 + Q_PA2-1 | [x] 全部同一网络 |
| 漏极输出匹配 | Q_PA2-3 + C70-2 + C59-2 + C60-2 + L31-1 + L32-2 | [x] 全部同一网络 |
| L31 后 | L31-2 + C61-2 + C62-1 | [x] 全部同一网络 |
| GND | Q_PA2-2、R32-1、L30-1，以及 C57/C58/C59/C60/C61/C63/C64/C65/C66/C67/C68/C69/C70 的接地端 | [x] 所有要求的 P23 接地引脚齐全 |

## P21/P22 回归

- 对比 `eda-work/case3_r10_merge_nets.net` 与 `eda-work/case3_r12_final_link.net`：除 U4-11 从 PA_OUT 移至 PA2_OUT 外，所有器件记录及其它网络完全一致。
- 证据：`eda-work/case3_regression_compare.py`、`eda-work/case3_r12_regression.json`。
- 保存后重开对比：92 个器件、51 个网络，器件内容和逐引脚连接均无差异。字节不一致仅来自属性排列顺序。
- 证据：`eda-work/case3_compare_reopen.py`、`eda-work/case3_r13_reopen_semantic_compare.json`、`eda-work/case3_r13_online_reopen.json`。

## 轮次记录

| 轮次 | 操作与结论 |
|---|---|
| R1 | 新建并保存 P23，未改 P21/P22 |
| R2 | 从工程库放置 Q_PA2，SOT-89 绑定正常 |
| R3 | 放置 FB4，并按读回引脚位置修正布局 |
| R4 | 放置 C56～C70，修正栅偏电容布局；C66 最终为 4.7µF/25V |
| R5 | 创建 L31/L32 手绕线圈工程库器件及两焊盘封装并放置 |
| R6 | 放置 R30/R31/R32，位号查重通过 |
| R7 | 放置 PA_OUT/PA2_OUT/PA_EN/7V2/7V2_PA/PA2_VGG 旗标和全部 GND |
| R8～R9 | 初步布线后 ERC error=0，但逐网核对发现 5 组跨导线组未合并；不作为验收通过版本 |
| R10 | 仅重建 P23 的 5 组问题导线为各自单一折返导线组，10 项网络核对全部通过 |
| R11 | 添加微带、电流、散热和 SKY13330 风险备注，网表无变化 |
| R12 | 仅改 P21 的 U4-11 旗标为 PA2_OUT，最终网络检查及一级回归通过 |
| R13 | 三页在线保存、关闭重开、全图位号查重、ERC、网表和截图复核通过 |
| R14 | C57/C58/L30/C69 接地符号由 y=330 上移至 y=345，消除与 PA2_VGG 的视觉重叠；最终网表通过 |
| R15 | R32/C66/C67/C68 下移至独立分支并拉开间距，重新布置位号、容值及开关风险备注；最终网表通过 |
| R16 | C68 由 y=235 上移至 y=255，接地符号避开图框；ERC error=0，最终网表通过 |
| R17 | 布局版 P23 在线保存、关闭重开；23 个器件、6 条备注及布局坐标保持，网络逐引脚一致 |

布局证据：`eda-work/case3_r14_netcheck.json`、`eda-work/case3_r15_netcheck.json`、`eda-work/case3_r16_netcheck.json`、`eda-work/case3_r17_netcheck.json`。

关键排障证据：`eda-work/case3_r9_netcheck.json`（失败）、`eda-work/case3_r10_netcheck.json`（修复后通过）。

## 最终截图

- P23 连线修复：`docs/p23_r10_merged_nets_k31pro.png`
- P23 备注完成：`docs/p23_r11_notes_k31pro.png`
- P21 的 PA2_OUT 旗标：`docs/p21_r12_pa2out_k31pro.png`
- P23 在线保存并重开后的电气终版：`docs/p23_final_online_verified_k31pro.png`
- P23 符号重叠整理后的当前终版：`docs/p23_layout_final_k31pro.png`

## 提交范围

仅暂存案例 3 的脚本、网表、核对结果、进度记录和截图；不暂存 `eda-work/eda_local.py`，不纳入其它无关历史临时文件。
