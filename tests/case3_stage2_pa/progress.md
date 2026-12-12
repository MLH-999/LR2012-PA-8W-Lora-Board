# 案例 3：P23 二级 PA 增量改版进度（执行模型：K3.1 Pro）

## 当前状态：R22 已修复 P22 残线与 P23 移动断线，在线重开及 42 项网表审计通过（2026-12-12）

> 当前原理图已闭环：P23 因器件移动造成的输入、栅极、偏置、馈电、输出及接地断点已全部按原拓扑重建；P22 仅清除 6 根无连接漂浮残线并保留必要共点短接线，器件、位号、取值和布局未改。P21 本轮未动。最终 ERC `error=0`，P22/P23 在线保存、关闭重开及 42 项逐脚网表审计全部通过。PCB 未动。

- 工程：`redacted_user/LR2012一级原理图`；P21=LR2012 主体，P22=一级 PA，P23=二级 PA。
- 目标：一级 `PA_OUT≈27dBm` 直接驱动二级 HTL7G06S009P；二级 7.2V、IDQ≈200mA、目标输出约 39dBm（8W）。
- 未增加级间衰减器；保留 SKY13330；输出串联隔直电容 C62=100pF；TPS62933F 不属于本射频模块，7.2V 由后续主板提供。
- P22 完全未改。P21 仅将 U4-11 的网络旗标由 `PA_OUT` 改为 `PA2_OUT`，其它器件、导线和网络未改。
- R21 最终 ERC：`type=error` 为 0，`fatalError` 为 0；原 U3 `PIN2PAD` 已消除，仅剩既有警告。
- P21/P22/P23 已分别在线保存、关闭并重开。重开后 P21=44、P22=25、P23=23 个器件，全工程位号无重复；92 个器件记录及 52 个网络通过最终核对。
- R14～R17 根据用户截图整理 P23：C57/C58/L30/C69 接地符号上移，R32/C66/C67/C68 下移并拉开水平间距，位号和容值移到器件右侧；C68 额外上移以避开图框。只改布局，电气连接未变。
- 布局整理后再次在线保存并关闭重开 P23；R32/C66/C67/C68 坐标和 6 条备注保持，92 个器件及 51 个网络与整理后保存前完全一致。证据：`eda-work/case3_r17_layout_reopen.json`、`eda-work/case3_r17_reopen_compare.json`。
- R18/R19 将 L31 改为 18nH（LQW18AN18NG80D，立创 C1330613），L32 改为 47nH/4.4A（XR1111SQ-47NJLC，立创 C42418211）；删除漆包线、内径、匝数备注，保留“打样重新调匹配并测温”。
- 替换时曾出现新符号原点导致约 0.204 的 y 偏移，未带病验收；已 remove 后从系统库重放到原坐标。最终 L31 引脚为 (830,300)/(870,300)，L32 为 (580,650)/(620,650)，均与原导线端点重合。
- 最终在线保存、关闭重开后，92 个器件和 51 个网络与保存前语义完全一致；相对 R17 仅 L31/L32 器件记录变化，所有网络及其它 90 个器件记录不变。证据：`eda-work/case3_r19_online_reopen.json`、`eda-work/case3_r19_reopen_compare.json`、`eda-work/case3_r18b_regression.json`。

## 最终链路

```text
一级 PA_OUT（P22 输出匹配）
  → C56 100pF 串联
  → C57/C58 15pF 分别对地
  → L30 5.6nH 串联输入匹配
  → C69 NC 对地、Q_PA2 栅极（R30 51Ω 将 PA2_VGG 接入栅极偏置节点）
Q_PA2 漏极
  → C70 NC 对地、C59/C60 22pF 对地
  → L31 18nH 标准贴片串联匹配电感
  → C61 8pF 对地
  → C62 100pF 串联隔直
  → PA2_OUT
  → P21 U4-11 / SKY13330 RF2
```

- 栅偏：`PA_EN → R31 1.00kΩ → PA2_VGG → R32 2.87kΩ → GND`；PA2_VGG 经 R30=51Ω 接栅极。
- 分压计算：`VGG=3.3×2.87/(1.00+2.87)=2.447V`（空载），对应规格书曲线估算 IDQ≈200mA；打样以实测为准。
- 二级 PA_EN 与一级及射频开关控制保持同源，发射时两级同时开启。
- 馈电：`7V2 → FB4 → 7V2_PA`；C63=10µF/50V、C64=1nF、C65=100pF 对地；经 L32 向漏极馈电。
- L31/L32 均为可采购标准贴片电感；规格书中的其它 nH 微带等效方块没有建成实体器件，仅在图上保留长度备注。

## P23 器件清单

| 位号 | 值 / 型号 | 用途与备注 |
|---|---|---|
| Q_PA2 | HTL7G06S009P | 二级 PA，SOT-89，工程库器件及封装绑定正常 |
| FB4 | BLM31KN121SH1L | 120Ω@100MHz、6A、1206，7V2 馈电磁珠 |
| L30 | LQW18AN5N6D00D | 5.6nH，输入串联匹配；R20 已纠正原对地错误 |
| L31 | LQW18AN18NG80D，18nH、±2%、1.4A，立创 C1330613 | 0603（IND-SMD_L1.6-W0.8-1），输出串联匹配；SRF 4.6GHz |
| L32 | XR1111SQ-47NJLC，47nH、±5%、4.4A，立创 C42418211 | SMD 3.3×2.7mm，漏极馈电；SRF 2.2GHz，Q≈200@400MHz；打样重新调匹配并测温 |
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

## L31/L32 标准电感换算与采购依据

- HTL7G06S009P 规格书 7.2V 参考 BOM 只给 L2/L3 的绕线几何，没有直接给 nH；本版的 18nH/47nH 是几何估算后取最近标准值，不宣称是规格书原值。
- 采用单层密绕 Wheeler 公式 `L(µH)=0.03937×d²×N²/(18d+40×l)`（d=平均直径、l=线圈长度，单位 mm）：L31 按 N=4、d=1.6、l=1.6 得约 17.37nH，取 18nH；L32 按用户批准的加粗几何 N=8、d=2.3、l=6.4 得约 44.83nH，取 47nH。打样必须重新调匹配。
- L31 的 Murata 官方/分销商参数：18nH、±2%、1.4A、SRF 4.6GHz；立创库供应商料号 C1330613。
- L32 的立创库完整属性及祥如授权代理资料：47nH、±5%、Irms 4.4A、DCR 典型 9.8mΩ、Q 典型 200@400MHz、SRF 最小 2.2GHz；立创库供应商料号 C42418211。同几何 Coilcraft 1111SQ-47N 官方系列参数亦为 47nH、4.4A、SRF 2.2GHz，可用于交叉核对高频适用性。
- 两只器件的 SRF 均高于 470MHz；L32 的 4.4A 大于 `2×1.852A=3.704A` 的馈电设计目标。参数证据：`eda-work/case3_r18_inductor_detail.json`；最终网表中已不存在 AIR_COIL、AIR-COIL、漆包线、匝数或内径物料描述。

## 最终逐网验收

最终依据：`eda-work/case3_r21_online_reopen.net`、`eda-work/case3_r21_netcheck_final.json`（12 项关键检查全部通过，ERC error/fatalError 均为 0）。

| 网络 | 最终节点 | 结果 |
|---|---|---|
| PA_OUT | C43-1 + C48-2 + C56-1 | [x] 一级输出接二级输入，U4-11 已移出 |
| PA2_OUT | C62-2 + U4-11 | [x] 二级输出接开关 RF2 |
| PA_EN | R23-1 + Q3-3 + C49-1 + C50-1 + C51-1 + R31-1 | [x] 两级 PA 同源 |
| 7V2 | J2-3 + FB4-1 | [x] 模块电源输入 |
| 7V2_PA | FB4-2 + C63-2 + C64-2 + C65-2 + L32-1 | [x] 磁珠、三级去耦及馈电线圈齐全 |
| PA2_VGG | R31-2 + R32-2 + C66-2 + C67-2 + C68-2 + R30-1 | [x] 分压、滤波及栅偏共路径齐全 |
| R20 输入匹配节点 | C56-2 + C57-2 + C58-2 + L30-1 | [x] 与栅极网络分离，L30 不再接地 |
| R20 栅极节点 | L30-2 + C69-2 + R30-2 + Q_PA2-1 | [x] 全部同一网络 |
| 漏极输出匹配 | Q_PA2-3 + C70-2 + C59-2 + C60-2 + L31-1 + L32-2 | [x] 全部同一网络 |
| L31 后 | L31-2 + C61-2 + C62-1 | [x] 全部同一网络 |
| GND | Q_PA2-2、R32-1，以及 C57/C58/C59/C60/C61/C63/C64/C65/C66/C67/C68/C69/C70 的接地端；U3-33 在 P21 接 GND | [x] 所有要求的接地引脚齐全，L30 两端均不接地 |

## P21/P22 回归

- 对比 `eda-work/case3_r10_merge_nets.net` 与 `eda-work/case3_r12_final_link.net`：除 U4-11 从 PA_OUT 移至 PA2_OUT 外，所有器件记录及其它网络完全一致。
- 证据：`eda-work/case3_regression_compare.py`、`eda-work/case3_r12_regression.json`。
- 保存后重开对比：92 个器件、51 个网络，器件内容和逐引脚连接均无差异。字节不一致仅来自属性排列顺序。
- 证据：`eda-work/case3_compare_reopen.py`、`eda-work/case3_r13_reopen_semantic_compare.json`、`eda-work/case3_r13_online_reopen.json`。
- 电感采购化回归：`case3_r17_layout_reopen.net` 对比 `case3_r18b_standard_inductors.net`，仅 L31/L32 器件记录变化，51 个网络逐引脚完全一致；证据 `eda-work/case3_r18b_regression.json`。
- 电感版在线重开：`case3_r18b_standard_inductors.net` 对比 `case3_r19_online_reopen.net`，92 个器件及 51 个网络语义完全一致；证据 `eda-work/case3_r19_reopen_compare.json`。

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
| R18 | L31/L32 替换为标准贴片电感；发现符号原点偏移后 remove+系统库重放到原坐标，清理绕线备注；ERC error=0，10 项网络检查通过 |
| R19 | 标准电感版在线保存、关闭重开；型号、立创料号、封装、坐标、引脚及全部网络保持，保存前后语义一致 |
| R20 | L30 由对地改为 5.6nH 串联输入匹配；网表 8 项检查通过，P21/P22 连接未改，三页在线保存重开及位号查重通过；当时 ERC `PIN2PAD` 阻塞验收 |
| R21 | 将 LR2012 目标符号 EP 从 0 改为 33，保持原几何；按正确参数顺序补齐目标器件封装关联，U3 自动同步且无需重放。最终 ERC error/fatalError=0，三页在线保存重开、12 项网表核对和位号查重全部通过 |

布局证据：`eda-work/case3_r14_netcheck.json`、`eda-work/case3_r15_netcheck.json`、`eda-work/case3_r16_netcheck.json`、`eda-work/case3_r17_netcheck.json`；电感采购化证据：`eda-work/case3_r18b_netcheck_final.json`、`eda-work/case3_r19_netcheck_final.json`。

关键排障证据：`eda-work/case3_r9_netcheck.json`（失败）、`eda-work/case3_r10_netcheck.json`（修复后通过）。

## 最终截图

- P23 连线修复：`docs/p23_r10_merged_nets_k31pro.png`
- P23 备注完成：`docs/p23_r11_notes_k31pro.png`
- P21 的 PA2_OUT 旗标：`docs/p21_r12_pa2out_k31pro.png`
- P23 在线保存并重开后的电气终版：`docs/p23_final_online_verified_k31pro.png`
- P23 符号重叠整理后的布局版：`docs/p23_layout_final_k31pro.png`
- P23 标准电感采购化、在线保存重开后的 R19 版本：`docs/p23_standard_inductors_online_verified_k31pro.png`
- P23 的 L30 串联修复截图：`docs/p23_l30_series_r20_k31pro.png`
- R21 最终 P21（U3 EP33）：`docs/p21_u3_ep33_r21_k31pro.png`
- R21 最终 P23（L30 串联）：`docs/p23_l30_ep33_r21_k31pro.png`

## R20 证据与已解决阻塞

- 修复执行及首次 ERC：`eda-work/case3_r20_fix_l30.json`；网表：`eda-work/case3_r20_l30_series.net`。
- 在线保存、关闭重开及第二次 ERC：`eda-work/case3_r20_reopen_verify.json`、`eda-work/case3_r20_l30_series_reopen.net`。
- 拓扑与回归核对：`eda-work/case3_r20_netcheck.json`。92 个器件、52 个网络；输入节点为 `$23N75`，栅极节点为 `$23N76`，L30 两端均不在 GND。
- 与 R19 相比，器件记录仅 L30 和 U3 改变；命名网络仅 GND 按预期删除 L30-1。U3 新增 `QFN32_L5.0-W5.0-P0.5-EP3.6` 封装，其它命名网络未变。
- R20 当时阻塞：ERC `PIN2PAD` 的 `primitives=[]`。R21 已确认根因是符号 EP=0 与封装 EP=33 不一致，并完成修复。

## R21：LR2012 EP33 映射修复

- 封装本身已有 1～32 及 33 共 33 个焊盘，未新建或重画封装；问题是目标符号的 EP 编号为 0。
- 将原符号 `ae905844c11b7a50` 的 `GND(EP)` 改为 33；源码逐字段比较确认原引脚位置、方向、名称及编号文字位置均保持。接口曾引入 Y 镜像和非连接标记副作用，最终已恢复；仅额外保留显式 `NO_CONNECT=no`，不显示非连接标记，也不改变电气连接。
- 目标器件 `17e42b80b998f976` 已关联符号 `ae905844c11b7a50` 和封装 `27e3a224243496fd`。`lib_Device.modify` 必须按位置参数传 association；最终读回 `symbolUuid`、`footprintUuid` 均正确。
- U3 保持 primitiveId=`a4ac519b9dddd20f`、坐标 `(330,330)`、rotation=0；EP33 坐标 `(380,225)`，无 pin 0，共 33 个引脚。符号保存后 U3 自动同步，未重放器件。
- 最终网表与 R20 相比只有 GND 的 `U3-0 → U3-33`，92 个器件记录和所有其它网络逐引脚不变；L30 输入/栅极网络、PA_OUT、PA2_OUT、PA2_VGG 均通过。
- 证据：`eda-work/case3_r21_finalize_symbol.json`、`eda-work/case3_r21_symbol_source_diff.json`、`eda-work/case3_r21_bind_positional.json`、`eda-work/case3_r21_reopen_verify.json`、`eda-work/case3_r21_online_reopen.net`、`eda-work/case3_r21_netcheck_final.json`。

## R22：P22 残线与 P23 移动断线修复（2026-12-12）

- 原因：P23 器件被移动后导线未跟随，造成 PA_OUT 输入、L30、栅极、偏置、漏极馈电、输出和多处接地的真实断点；P22 另有无连接漂浮残线。
- 未改器件、位号、取值和用户当前布局，只重建导线。最终拓扑保持：`PA_OUT → C56 → C57/C58 输入并联节点 → L30 串联 → Q_PA2 栅极`；R30=51Ω 接 PA2_VGG；`7V2 → FB4 → 7V2_PA → L32 → 漏极`；`漏极 → L31 → C61 节点 → C62 → PA2_OUT`。
- 匿名信号节点使用单根多段导线带分支；独立共端点短线和长线压中点均不能作为导通依据。P22 的 `(310,525)`、`(255,570)` 分别承载 `Q3-1/R6-1`、`R5-1/P3V3` 共点连接，已保留 5 单位短回路线，禁止误删。
- P22 清除的 6 根残线：`03855e301384d432`、`235905eeda2c0228`、`bf97de2e609206b1`、`48e8a0313fdfa5dd`、`2ff2cfe442284736`、`e23e8a1927b3e370`。
- 在线保存并关闭重开后：P22 保持 25 个器件、29 根导线；P23 保持 23 个器件、25 根导线。ERC 无 error；P22/P23 所有器件引脚均有网络，42/42 项联合逐脚审计通过，P21 未改。
- 证据：`eda-work/repair_final_online_reopen.json`、`eda-work/repair_final_online_reopen.net`、`eda-work/repair_r2_p23_audit.json`；审计脚本 `eda-work/repair_r2_p23_audit.py`。
- 最终截图：`eda-work/repair_P22_final.png`、`eda-work/repair_P23_final.png`，已核对链路连续，无断线、跨接及明显文字重叠。

## 提交范围

仅暂存本轮 `eda-work/repair_*` 脚本、网表、核对结果、截图和进度记录；不暂存 `eda-work/eda_local.py`，不纳入其它无关历史临时文件。
