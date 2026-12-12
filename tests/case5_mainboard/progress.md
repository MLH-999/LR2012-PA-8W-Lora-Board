# 案例5：手持发射机主板进度（执行模型：K3.1 Pro）

## 范围与边界

- 主板：3S 锂电池、Type-C / IP2326、两路 TPS62933F、3.3V LDO、STM32F103C8T6、人机接口、左右同脚序射频模块接口。
- 射频工程 P21/P22/P23 和射频 PCB 完全只读；旧充电板未改；本案例没有绘制主板 PCB。
- 在线工程：`Handheld_Mainboard` / `SCH_Handheld_Mainboard`，项目 UUID `5da3c7180c2b4eb09df36a0045f82e65`。

## 已完成原理图

- [x] P1_CHARGER：继承 3S 充电/保护电路；R4=90.9K（约 1A），R6=NC（12.6V）；Type-C 使用 TYPE-C-31-M-12 / C165948；CC1/CC2 各 5.1K 下拉，DP/DM 与 IP2326 对应连接。
- [x] P2_POWER：3A 贴片保险丝、SMAJ15A、两路 TPS62933FDRLR、3.3V TLV75533PDBVR；7V2 反馈 80.0K/10.0K，3V6 反馈 35.0K/10.0K；功率电感、输入输出、BST/SS 电容已配置。
- [x] P3_MODPOWER：左右 7V2/3V6 共四路独立 AO4407A 高边开关，每路独立 S8050 下拉、栅极上拉和基极电阻；BAT_ADC、VBUS_SENSE 分压及滤波完成。
- [x] P4_MCU_HMI：STM32F103C8T6、8MHz HSE、复位/BOOT、SWD/UART、OLED、PTT/UP/DOWN、状态 LED 和测试点完成。最终证据：`eda-work/case5_r23_mcu_final.json/.net`、`case5_r23_P4_MCU_HMI.png`。
- [x] P5_MODULES：左 J1/J2/J3/J4 + J12，右 J8/J9/J10/J11 + J13；C43～C50 本地去耦；SPI 共享，NSS/BUSY/NRESET/DIO5～8 与模块电源各自独立；ANT_L/ANT_R 完全独立。
- [x] P5 修复后最终证据：`eda-work/case5_r31_power_shorts_fixed.json/.net`。四路 MOD 电源误并入地的缺陷已修复，修复后 ERC error=0。

## 接口最终选型

- J1/J2/J8/J9：`Header1X8 / C9900008949`，`CONN-SMD_8P-P2.00_C9900008949`；这是 2.00mm 模块接口封装占位，商品接口无有效产品，最终焊接/连接器装配方式仍需用户定夺。
- J3/J4/J10/J11：`PH-2P立贴 / C64658`，`CONN-SMD_PH2.0-1X2PW`，间距 2.00mm；没有误用 1.25mm 的 Header1X2。
- J12/J13：广濑 `U.FL-R-SMT-1(10) / C88373`；2 脚为中心信号，1/3 脚接地。
- 8P 的 11/12 机械脚、2P 的 3/4 机械脚均接 `MCU-GND`。

## 在线保存与最终验证

- P1～P4 已有最终 PNG 截图；充电页继承 off-grid、ATTRMATCHCODE 等警告，Type-C SBU1/SBU2 为有意悬空。
- `eda-work/case5_r37_online_reopen.py/.js/.json/.net`：在线保存后关闭五页并重开项目，重开前后逐页比较器件、旗标、导线及其他图元，五页全部一致。
- 重开后数量：147 个器件、99 个网络；P1～P5 器件数分别为 42/31/26/30/18。
- `eda-work/case5_r29_audit.py` 已对**重开后新导出的** `case5_r37_online_reopen.net` 重跑，结果 `eda-work/case5_r29_netlist_audit.json`：**131/131 项通过，0 项失败**。
- 最终 ERC：**0 error / 114 warning**；警告保留，未宣称 warning-free。
- `eda-work/case5_r37_online_reopen_audit.json`：P5 器件同原点、旗标同原点、器件与旗标同原点冲突均为 0。
- 视觉限制：P5 PNG 导出接口两次 `REQUEST_TIMEOUT`，系统 `PIL.ImageGrab` 亦失败；没有最终 P5 视觉截图。坐标自动检查不替代人工视觉审查，该项保留为待人工关闭。

## BOM 与供货核查

- 交付：`tests/case5_mainboard/LR2012_Handheld_Mainboard_BOM_供货核查.xlsx`。
- 数据源：`eda-work/case5_mainboard_lcsc_supply.json`，LCSC 商品详情接口，抓取时间 2026-12-12 14:56（Asia/Shanghai）；共 53 个原绑定/候选料号，49 个接口核验成功。
- 采购汇总共 56 组（不含 R3/R6=NC）：28 组 EDA 已绑定、24 组候选未回写、4 组未选型。
- 采购状态：40 组有库存、6 组缺货、2 组停产、4 组未选型、4 组商品接口未核验。
- 四组未选型：R9=0.5Ω/0603；C3/C4=22µF/0603（3S 电池侧，需核实 ≥25V 与 DC Bias）；R24=35.0K/0603；C15/C16=22µF/1206/25V X7R。
- STM32F103C8T6 / C8734 本次库存仅 87pcs；100 套及以上不能按本次库存直接采购。
- 充电 NTC 未关闭：R5=51K 禁用温度检测配置与 R17 真实电池 NTC 不能同时作为两种方案依赖，量产前必须确定唯一装配方案。
- 当前结论：**不满足完整量产采购**。候选料号未回写 EDA，缺货/停产/未选型/接口未核验和 NTC 均未关闭。
- 工作簿含：核查汇总、147 位号明细、采购 BOM、1/10/100/1000 套公式成本、LCSC 阶梯价格、风险与未决。
- 成本汇总只包括具有效价格的主板物料，含最小起订/包装增量，不是整机成本；未包含射频模块、电池、OLED、结构件、PCB、贴装和测试。
- Excel 验证：原文件保留公式；重算副本 `verify=pass`、0 error，四档汇总与独立 Python QA 完全一致。原始 QA 见 `eda-work/case5_bom_summary.json`。重算副本只用于验证，不作为交付。

## 后续必须关闭

1. 用户人工检查 P5 最终视觉布局；完成主板 PCB 后另做 DRC、电源完整性、热和 EMC 验证。
2. 决定模块焊盘/连接器装配方式，处理 4 个接口未核验组及全部缺货/停产料。
3. 完成四组未选型和候选参数确认，回写 EDA 后再生成正式采购 BOM。
4. 关闭充电 NTC 方案；完成固件双模块 TX 互斥、PTT 超时、低压禁止 TX 与上电时序。
5. 8W 演示仅接频谱仪/功率计并经过足额衰减器或假负载；1W 日常版本仍需核对当地频段、占空比和法规。
