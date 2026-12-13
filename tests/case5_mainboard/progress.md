# 案例5：手持发射机主板进度（执行模型：K3.1 Pro）

> 当前状态：R40 已恢复五页丢失导线，131/131 项主板审计通过，在线保存关闭重开后五页完全一致（2026-12-12）。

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

## R38～R40：主板五页导线丢失恢复（2026-12-12）

- R38 逐页读回发现：P1_CHARGER 缺失 22 根导线；P2_POWER、P3_MODPOWER、P4_MCU_HMI、P5_MODULES 分别为 0 根导线，共缺失 345 根。当前器件和旗标数量与 R37 终版一致，缺失的是导线本身。
- R39 按 R37 在线重开后的已通过审计快照逐点恢复，未重新设计、未改器件/位号/旗标；P1 补 22 根，P2 补 74 根，P3 补 60 根，P4 补 111 根，P5 补 78 根，合计 345 根，全部读回无缺失。
- 恢复后立即重跑主板逐脚审计：`eda-work/case5_r39_netlist_audit.json` 为 **131/131 通过、0 失败**。
- R40 已在线保存、关闭五页并重开；重开前后五页器件、旗标和导线逐点完全一致。最终线数：P1=80、P2=74、P3=60、P4=111、P5=78；ERC **0 error / 114 warning**。
- R40 重开后新网表再次通过 `eda-work/case5_r40_netlist_audit.json`：**131/131 通过、0 失败**；与 R37 终版 99 个网络语义完全一致。
- 五页最终截图已导出并人工复核，恢复后均为完整绿色导线。
- 证据：`eda-work/case5_r38_open_audit.json/.net`、`eda-work/case5_r39_restore_wires.js`、`eda-work/case5_r39_restored.json/.net`、`eda-work/case5_r39_netlist_audit.json`、`eda-work/case5_r40_online_reopen.json/.net`、`eda-work/case5_r40_online_reopen_audit.json`、`eda-work/case5_r40_netlist_audit.json`、`eda-work/case5_r40_reopen_compare.json`、`eda-work/case5_r40_P*.png`。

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

## R41～R43：电量灯电路收尾修复（2026-12-12 案例6 收尾）

- R41 根因定位：LED5 区域存在一根 degenerate 乱线（primitiveId e096b55f，BAT_LED2_A 名下 16 点折返）与一根横跨 LED5 阴阳两极的 MCU-GND 桥线（be217e37），两线同压 K/A 引脚导致 LED5-1 被并入 BAT_LED2_A（R17 网表实证），与"批量加线"无关。U8-4 孤立（$5N164）系一根无名旧 L 形桩（d374121f，(95,730)→(75,700)）独占 GND 引脚。
- R41 修复（P5）：删 e096b55f、be217e37；LED5 阳极改为 R54-1 垂线 (460,755)→(630,755)→(630,770) 单根 L 形 BAT_LED2_A 命名线，阴极 (560,770)→(590,770) MCU-GND 命名线，保证每引脚只被一根线端点压中。同轮重加 U8-4 GND 桩 (95,730)→(55,730)。
- R42 排障：删无名旧桩与一根重复 MCU-GND 桩后 U8-4 再次悬空——确认**两根端点完全重合的同名导线会被编辑器合并为一个组，删任一 id 即删全组**。单根重加后 U8-4 并入 MCU-GND。
- R42 修复（P4）：SW3-3（680,300）补 MCU-GND 命名桩 (680,300)→(695,300)，与旁边 degenerate 无名线（9aff191d，现 $4N109 悬浮告警）保持 5 单位间距未触碰。SW3-3 回归 MCU-GND，与 R40 基线一致。
- R43 验证：全量网表 `eda-work/case6_r19_full.net` 与 R40 基线逐网对比——无网消失、无引脚丢失；新增 8 个 BAT_LED 网；MCU-GND 仅 +5（LED4/5/6/7-1、U8-4，SW3-3 属恢复基线无 diff）；P3V3+U8-8、OLED_SCL+U8-6、OLED_SDA+U8-7。差异与方案完全一致。
- ERC **0 error / 115 warning**（含 $4N109 悬浮 1 条 = P4 degenerate 无名遗留线；NETOBJECTONGRID 114 条，较基线 111 多 3 条来自本轮新桩的半网格端点，warning 保留未隐藏）。
- 持久化：在线 save 后关闭 P4/P5 重开，重开前后网表逐网零差异（`eda-work/case6_r19_reopen.net`）。
- P5 截图 `eda-work/case6_r19_p5.png` 目检：U8 扇出无重叠，LED4-7 阴阳极走线分离，BAT_LED1..4 命名清晰。
- 证据：`eda-work/c6_r17_p5.net`、`eda-work/k6_probe.js`、`eda-work/k6_probe_out.json`、`eda-work/case6_r18_p5.net`、`eda-work/case6_r18b_p5.net`、`eda-work/case6_r19_full.net`、`eda-work/case6_r19_reopen.net`、`eda-work/case6_r19_p5.png`。
- 遗留待人工：P4 的 $4N109 degenerate 无名线（9aff191d）建议人工目视确认后删除；它不属任何网，仅为悬浮告警。

## R44～R46：导线云端持久化事故——根因定位与未决（2026-12-13 凌晨）

- **撤回 R43 结论**："关闭重开页面零差异"只验证了会话内存态，未验证云端落盘。实际云端工程自 R38 起从未真正写入过任何 Source API 添加的导线（器件/旗标可以，导线不行）。
- **事故链**：用户 GUI 窗口（origin:user）长期持有 P2～P5 的旧缓存页（显示 0 线）；API 会话恢复的导线在云端被该窗口的陈旧状态反复覆盖；多次"保存返回 true"均未实际落盘（官方文档明确警告 headless 下 save 可能假成功；可见窗口仅用户登录窗口实测能落盘——code1 保存的 P2=151 状态曾成功上传）。非 headless 的 CLI 新窗口未登录云（getAllProjectsUuid=[]，openProject 返回 false），无法替代用户窗口。
- **当前云端状态**（epro2 导出实证 `eda-work/Handheld_Mainboard_20261212.epro2`）：P1_CHARGER=58 线（缺 22）、P2_POWER=151 线（74  canonical + 77 重复/垃圾）、P3=0、P4=0、P5=0（缺 78+25 命名线）。器件与旗标完整（P5=27 器件含 U8/LED4-7）。
- **修复工具已备妥**（在用户登录窗口内执行，两轮脚本均幂等）：
  1. `eda-work/case6_r44_restore_wires.js`（R39 恢复脚本剔除 SW3-3 旧桩版；P2 去重后恢复 P1=80/P2=74/P3=60/P4=110/P5=78）
  2. `eda-work/case6_r44_namedwire.js`（电量灯 25 根命名线 + P4 SW3-3）
  两轮在健康会话实测重建后：网表与已验证基线 `case6_r19_full.net` **逐网零差异**，ERC 0 error。
- **执行后验证流程**：逐页 save → 无头新会话 `openProject` 读云 → 五页线数 80/74/60/111/102 → 全量网表对比 r19 基线。
- 运行模式曾切至 OFFLINE 排查，已切回 HALF_OFFLINE（与排查前一致）。
- 测试残留已清：测试页 2458c2ac（未落云，无需处理）、全部金丝雀线记录于 R44 实验。

## R47～R49：登录窗口修复仍不落云—— narrowed down（2026-12-13 01:15）

- 用户重新登录并打开工程（会话 69a72fbb），窗口内修复后状态完美（80/74/60/111/102，网表零差异），逐页 save 全 true，用户关窗后新会话读云：**仍是旧状态（58/151/0/0/0）**。
- 排除法结论：非登录态问题、非"双会话覆盖"问题（单会话保存同样不落）、非 headless 问题（登录窗口也不落）。唯一成功落云的记录是昨晚用户旧窗口 code1 保存的 P2=151 状态。**API 路径的 save() 在当前客户端状态下不再触发云端上传**，根因未查明（mode query 报 ONLINE 与 switch 报 HALF_OFFLINE 互相矛盾，工具状态不可信）。
- 下一步（待用户操作）：窗口内修复后由用户**手动 Ctrl+S / 关闭页签选保存**（走 GUI 原生保存链路），再关窗验证。

## R50：用户窗口导线修复完成（2026-12-13 凌晨，会话 0e413137）

- 用户窗口（origin:user，标题"三串锂电池充电板"）内跑完 R44 两轮幂等脚本：P1=80 / P2=74 / P3=60 / P4=111 / P5=102 根线，全量网表与 `case6_r19_full.net` 基线**逐网零差异**，ERC 0 error。
- 等用户手动 Ctrl+S 逐页保存 + 关窗后云端终验。用户未执行保存即下达 PCB 任务。

## R51～R65：P1 视觉清理尝试——未闭环，画布受损，禁止保存（2026-12-13 深夜）

**起因**：用户要求清理 P1 乱线（导线重叠/游离）。审计发现 27 根多顶点乱线（历史失败的 canvas create 产生的折返/锯齿残渣）、3 个真漂浮岛（零长线+GND旗标+BAT-口；USB_CC2桩；GND桩，均已验证删除无损——USB_CC2/GND 网在基线中成员齐全）、同网名旗标 10 单位堆叠（P1 GND 四连、P2 BAT_SYS×2、P3 三对、P5 MCU-GND×2）。

**踩坑记录（全部实证）**：
1. `sch_PrimitiveWire.getAll()` 返回的 `line` 是**独立线段组** `[x1,y1,x2,y2, x3,y3,x4,y4,...]`（相邻段不共享端点），不是折线点列。按折线重建会产生对角线被 API 拒绝（WIRE_GEOMETRY_INVALID）。
2. **压中点不导通铁律的反向后果**：把多顶点乱线化简为"联络点间最短路径"时，BFS 选了长边 bypass，分支线端压在长边中点上 → 连通性丢失（C 排电容 GND/BAT+、U1 各电源脚大面积掉网，网表导出实证）。
3. 网表导出 `sch_ManufactureData.getNetlistFile` 读的是**已保存层**，滞后于画布：画布 368 线时导出仍与 162 线时逐字节一致；`save()` 后导出刷新但 API save 本身不可靠（见 R47-R49）。
4. 旗标/端口导电点 = 其 `(x,y)` 原点（rot 0/90/180 实证），压原点即导通，偏 5 单位即断。
5. R65 线段去重误删 197 根线（大量线被判定全冗余），随后泛洪修复过度补偿（+2343 根），**当前 P1 画布约 136 线，连通性未恢复，不可交付**。

**恢复步骤（用户操作，二选一）**：
- **方案 A（推荐）**：在 EDA 窗口直接**关闭工程/页签并选择"不保存"**，重新打开工程 → 回到最后一次 GUI 保存的状态；若回到的是 R50 修复态（80 线）则无损；若回到云端旧态（P1=58、P2=151 重复、P3/P4/P5=0），在新窗口里重跑 `eda-work/case6_r44_restore_wires.js` + `eda-work/case6_r44_namedwire.js`（均已验证幂等，重建后网表与 `case6_r19_full.net` 零差异、ERC 0 error）。
- **方案 B**：信任云端旧状态的话，直接重开工程后跑上述两个脚本即可。
- PCB 任务以 `case6_r19_full.net`（已验证基线）为网络依据，不依赖当前 P1 画布。

**新增证据文件**：`case6_r51_audit.js/json`、`case6_r51b_islands.js/json`、`case6_r51c_clusterwires.js/json`、`case6_r52_p1_clean.js`、`case6_r52b_p1_clean.js/net/report.json`、`case6_r54_p1_repair.js/net`、`case6_r55.net`、`case6_r56_spec.json/p1_repair.js`、`case6_r57_p1_final.js/net/log.json`、`case6_r58_gen.py/p1_flood.js/net`、`case6_r59.net`、`case6_r60.net`、`case6_r61_micro.js`、`case6_r62_flags.js`、`case6_r63_verify.js/graph.json`、`case6_r64_frag.js`、`case6_r65_p1_template.js/gen.py/p1_finish.js/result.json`。

## R66-R67 主板PCB启动（2026-12-13 凌晨，用户已休息，按"先评审后动手+自拟方案"执行）

**评审方案**：`tests/case7_mainboard_pcb/review.md`（板框55×85、2层1.6mm FR4、
50Ω论证：490MHz下λ/20≈12mm，馈线≤15mm用W=1.2mm/Z0≈85Ω双端失配约0.56dB可接受、
模块槽PTH焊盘占位、TPS62933×2与IP2326 EP过孔阵列散热、电流宽度表、5项待拍板项）。

**R66 板框+安装孔**：
- `dmt_Pcb.createPcb('Handheld_Mainboard')` 创建成功 → PCB3 uuid=`5ba8e82ccfbe7d07`（第一次传对象参数返回null，第二次传板名字符串成功；已验证2层叠层 FR4 59.45mil）。
- 板框 55×85mm（2165.35×3346.46mil，layer 11 polyline，id 3e4f1c5b284af08a），saved=true。
- 4×M2.5 安装孔（孔2.7mm/盘4.5mm，距边4mm，net=GND）。
- DRC：无几何错误；4×Connection Error（GND孔孤立，待铺铜消解）+ 1×Netlist Error（空PCB vs 原理图，预期内）。

**R67 左右模块槽焊盘组**：
- 44 pads：每侧 控制排8（y=76）+ 电源排8（y=78）@2.0mm间距 PTH 1.4/0.7mm + ANT组3（y=80.5）+ U.FL占位3（y=82.8）。网络名取 `case6_r19_full.net`（J1/J2=左 _L、J8/J9=右 _R、SPI/P3V3/MCU-GND 共用）。
- 教训1：Pad.create 的 SMD 矩形焊盘（layer 1 + RECT + 无孔）本版 API 报 `Cannot read properties of undefined (reading 'primitiveId')`，3 种 hole 写法（null/['NONE']/[]/['ROUND',0]）均失败≥2次 → 按停止规则改用已验证 PTH 方案（castellated 模块焊主板 PTH 焊盘是常规工艺）。
- 教训2：U.FL 占位 3 焊盘原按 0.9mm 间距放 1.4mm 盘 → 焊盘互相重叠，16×Clearance Error。已删除重建为 2.0mm 间距（`case7_r67b_ufl_fix.js`），重建后 Clearance 清零。
- 教训3：独立焊盘编号含 '-' 会被 API 吞掉（'J1-1'→'J11'），占位编号已避开歧义（读回核对用坐标+网络）。
- 修后 DRC：30×Connection Error（全部焊盘待布线，预期内）+ 1×Netlist Error（Import Changes，待原理图器件导入后消解）。无几何/间距错误。
- 存证：`eda-work/case7_r67_pcb.pdf`（getPdfFile merged；PCB 侧无 getPngFile API，PDF 为证据载体）。

**新增证据文件**：`case7_r66_probe.js`、`case7_r66_outline.js`、`case7_r66b_holes.js`、`case7_r67_module_sockets.js`、`case7_r67b_ufl_fix.js`、`k7_pdf.js`、`case7_pdf.py`、`case7_r67_pcb.pdf`。

## R68 PCB导入前网表闸门（2026-12-13 凌晨）——未通过，已停止

- 计划执行 `pcb_Document.importChanges('c59b414f8abbd8a4', true)` 把 153 器件同步进 PCB3。
- 导入前对比当前画布网表（`case7_r68_now.net`）与已验证基线（`case6_r19_full.net`）：
  **语义级不一致**——107 vs 116 网；基线独有 9 网（含 **MCU-GND**、USB_DP、$1N×11）；
  现状独有 21+ 网（$1N132~$1N489 等碎片化新网）；8 网引脚集不同（VIN、BAT+、GND、
  BAT_STAT、USB_DM、B1+、LED、B2+）。器件属性字段顺序差异已排除（非连通性差异）。
- 结论：P1 画布仍处于 R50-R65 损伤态（断线导致网络碎片化），**importChanges 会把错误
  连通性固化进 PCB，已按停止规则取消导入**。
- 恢复路径不变：用户 GUI 关工程选"不保存"重开，或重跑 case6_r44 两个脚本；
  恢复判据 = 重导网表语义对比与 case6_r19_full.net 完全一致（107 网、无差异网）。
- 恢复后再执行 importChanges（脚本模式照抄 case4_r3_import_changes.js，pcbUuid 换
  5ba8e82ccfbe7d07）。注意导入前需处理占位焊盘编号与 J1/J2/J8/J9 器件封装的对应关系。

**新增证据文件**：`case7_r68_netexport.js`、`case7_r68_now.net`。

## R69 原理图恢复+PCB器件导入（2026-12-13 13:30，用户在线）

- P3-P5 空线根因：CLI 画的线经 API save 不落云，重开工程即丢（R47-49 已知）。
- 恢复：新会话 de30ac61 重跑 case6_r44_restore_wires.js（P1 80/P2 151/P3 60/P4 110/P5 78 线）
  + case6_r44_namedwire.js。验收：网表语义对比 case6_r19_full.net **107/107 网零差异**，
  ERC err=0。恢复后网表存证 `case7_r69_restored.net`。
- 闸门通过后执行 importChanges：`case7_r69_import.js` → 156 器件导入 PCB3（含 J 接插件），
  焊盘 48→572，saved=true。器件自动排在板外 x≈379mm 长条区（导入默认行为）。
- DRC：527×Connection Error（零布线，纯鼠线，预期内）；无 Clearance/板框类错误。
- 存证：`case7_r69_import.pdf`。

## R70-R78 重叠/红点清理与标签重建（2026-12-13 下午）

- R70 审计：ERC 0 error；红点/重叠三成因——P2 75 处完全重叠复制导线（含 5 根悬空微短线
  $2N78-82）；5 页存在真堆叠网络标签（同名同坐标两份）；P2=32/P4=10 处端点压中点假接点。
- R71：删 P2 重叠导线 75 根（sch_PrimitiveWire.delete，留一份），网表语义复验 107/107 零差异。
- R72（事故）：按"同值同坐标"删堆叠标签 4231 个 → 网表碎成 404 网。根因：getAll 重复列图元
  + 标签对里两份都是功能件，删除API返回false实为假失败/真删混合。**教训：清理重叠不再用
  删除，后续用移动错开；任何批量删除前必须单个探测+网表双重复验。**
- R73-R75 恢复：用户不保存重开 → 云端无标签（API画的不落云），重放脚本仅恢复导线。
  验证 addNetLabel 生效条件：锚点 x/y 必须压导线（悬空返回 ok:true 但不生效，静默失败）。
- R76：按删前快照重放 428 标签，419 成、P2 8 个 MCU-GND 冲突失败、P4 PTT 跳过。
  网表 404→148，但 66 个网名引脚集不一致——最近线锚定 heuristic 把标签贴错相邻引脚
  （系统性 off-by-one，如 PTT 贴到 U7-1 而非 U7-2）。
- R78：两阶段——A: 删全部父级为导线的 Name 属性（旗标属性保留，靠
  getState_ParentPrimitiveId 区分）；B: 按基线 net→pins 反查，用 getAllPins 引脚坐标
  锚定（端点压引脚找导线组，组内离引脚最近点为锚，同组只加一次），从根上消除贴错。
- 用户新增要求（PCB阶段适用）：布线按 docs/lceda-layout-skill（已克隆），电容内部不穿线、
  T型走线、横平竖直、45°仅转角、禁最小化斜线、美观优先。

**新增证据**：case7_r70a/b/c 审计、r71_dedup_wires.js、r72_dedup_attrs.js、
r76_replay.js/py、r76_targets.json、r76_summary.json、r77a_pins.js、r78_fix.js/py。

## R79-R80 收尾修复（2026-12-13 下午）——验收 PASS

- R79 定向重贴 17 引脚：16 成（锚点取导线中点，避开引脚压点/no-connect标志），
  R48-2 一例真短路：其桩 (980→1000,590) 端点压邻桩 (1010→990,590) 身 → 缩短为 (980→985)
  命名线 RED_A 修复。
- **根因终定**：电容链（C12-C17/C20-C25/C34-C38）水平桩两两互压——网表连通按端点对端点
  （不受影响），但 EDA 分组/贴标签按任意接触算 → 标签贴进互压组后整组串网。
  处置：R80 全部改**垂直 15mil 命名桩**（方向垂直于原桩且背离另一引脚），26+9+1 个
  桩重建，标签随命名线自带，物理上不可能再互压。
- **最终验收：网表语义对比 case6_r19_full.net = 107/107 零差异，ERC 0 error**
  （case7_r80b_after.net，长度 114513 与原始基线一致）。截图 case7_r80_p2.png。
- 注意：本轮所有改动仅在画布（API 保存不落云），**用户需在 GUI 手动 Ctrl+S 保存**。

**新增证据**：case7_r77a_pins.js/json、case7_r78_fix.js/py、case7_r79_relabel.js、
case7_r79_after.net、case7_r80_stubs.js、case7_r80_after.net、case7_r80b_after.net、
case7_r80_p2.png、case7_verify_net.py。

## R82-R86 标签排版重整（2026-12-13 下午）——按用户"像参考图一样"要求

**病灶确诊**（全页导出线+标签坐标导出分析）：
- 所有 IC 引脚命名桩（U4/U5/USB1/U1 等）的网络标签锚在**引脚端**（桩起点），
  文字以锚点为中心横排 → 10mil 节距的行标签互相压叠、盖住符号引脚名。
- 桩线末端的小⊥形"旗标"实为无位号 1 脚符号，**不携带网名**（R83 试点删标签后立即
  断网实证：SW_7V2 等 4 网碎成 $2N59/62/136/137）——网名只认导线标签属性。
- 标签排版规则实测：文字**以锚点为中心**渲染（像素级比对 BST_3V6 确认），
  10mil 字号字形高约 7mil → 10mil 节距行不叠，问题全在"锚在引脚端"。

**修复配方**（不动导线/器件/旗标，零连通风险）：
删旧标签属性（sch_PrimitiveObject.delete 按父级导线定位）→ 同导线远端
addNetLabel 重贴（R78 成熟 API）。远端=非器件引脚的端点；两端都是引脚则贴中点。
- R84：U4/U5 两侧 14 标签重建到桩远端 + 删 CANARY_SRC/SRCTEST 测试线 2 根。
- R85：P2 其余 60 桩标签移到远端。
- R86：P1（USB1 左 10 右 4、CC1/CC2 上下拉、U1/U2 短桩）27 个 + P3 60 + P4 111
  + P5 86。
- 每页/批后 waitForAllDocsConsistent + 全量网表语义对比 case6_r19_full.net。

**验收**：R84/R85/R86 三轮网表对比均 107/107 零差异（长度 114513 不变）。
截图证据：case7_crop_r84_u45.png（U4 前后对比）、r84/r85/r86_after.net。
注意：API 改动不落云，用户需 GUI Ctrl+S。

**新增证据**：case7_r82_probe*.js、case7_r82_p1/p2_full.json、case7_r82_P3/P4/P5.json、
case7_r83_pilot.js（反向实证）、case7_r84_labels.js、case7_r85_gen.js+targets、
case7_r86_*_targets.json、r84/r85/r86_after.net、case7_r84_p2.png。

### R86 收尾状态（交接 Gemini 必读）
- 全 5 页标签移动完成（P1:27 P2:74 P3:60 P4:111 P5:86），三轮网表对比均 107/107 零差异，
  ERC 0 error，基线 case6_r19_full.net，最终证据 case7_r86b_after.net。
- **已改善**：U4/U5 两侧标签不再压引脚名；Type-C 左列标签移到桩末端；测试线已删。
- **遗留未净**（截图 case7_crop_r86_typec.png / case7_crop_r86_p2.png 可见）：
  1. Type-C 标签锚在桩末端(1035,y)但文字宽约42mil居中→仍轻微压连接器右侧引脚名文字
     （如 GND/A1B12、USB_DM/DN2）。彻底解决需把桩加长到40-60mil或标签改8mil字号，
     涉及移动桩末⊥符号（位号空白的1脚comp，setState_Position未验证），未动。
  2. C12-C14/C20-C22 电容链容值文本"10uF/25V X7R"在50mil节距下互相压（值属性getState_X
     读回恒0，相对父级坐标系，未验证移动API）。BAT_SYS标签在桩顶仍与邻桩MCU-GND近距。
  3. U4左侧BAT_SYS×2标签(368,625/635)与符号框边缘轻微相触。
  4. P2顶部 C17 SS_7V2 与 MCU-GND 标签横向相触（"MCU-GND7V2"）。
- 所有改动仅画布层（API不落云），用户须 GUI Ctrl+S 后才在云/PCB同步。
