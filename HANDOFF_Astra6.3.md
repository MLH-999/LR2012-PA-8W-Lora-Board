# 交接文档：LR2012+PA（8W）射频模块 → GPT Astra6.3

> 交接日期：2026-12-13 17:30
> 交接人：Kimi（K3.1 Pro），接手人：GPT Astra6.3
> 重要：**用户已删除主板（电源板/充电板）全部工作，只保留射频模块**。主板相关的
> tests/case5_mainboard、tests/case7_mainboard_pcb、docs/IP2326_datasheet.pdf 等
> 均为历史记录，不要在其基础上续做。当前唯一有效工程 = 嘉立创EDA「LR2012一级原理图」。

---

> **任何 AI 画/改原理图前必读**：`docs/schematic-style/SKILL.md`（原理图布线/网络标签
> 排版规范，含 3 张用户认可的正确示例图 assets/）。该文件同时是 Kimi Work 的常驻技能
> `lceda-schematic-style`，Kimi 画原理图时会强制加载。

## 1. 项目背景与目标

- 用途：AI 硬件设计比赛（规则：在 AI 帮助下画出一款板子，不限题目）。
- 产品定位：手持大功率 LoRa 发射机的**射频模块**部分。用户另有主板计划（12V 锂电 +
  TYPE-C 充电 + STM32F103C8T6），**主板不在当前工作范围**，模块只需按半孔接口对外。
- 射频指标：470～490MHz 频段，两级 PA：
  - 一级：HTL7G06S009P @3.6V，IDQ≈200mA，输出约 27dBm（0.5W）
  - 二级：HTL7G06S009P @7.2V，IDQ≈200mA，输出约 39dBm（8W）
- 供电来源（由后续主板提供，模块上不画电源芯片）：P3V3（芯片用）、3V6（一级 PA）、
  7V2（二级 PA，峰值约 1.85A，设计按 ≥4A）。SPI/BUSY/NRESET/DIO 控制口全部直连半孔。
- 用户已拿到 LR2012 样片。8W 仅用于比赛演示（频谱仪+衰减器），日常实用档位是去掉
  二级 PA 的 1W 版本——模块设计已按"两级同源使能"兼容这一裁剪。

## 2. 仓库结构（github.com/MLH-999/LR2012-PA-8W-Lora-Board）

```
docs/                        规格书、参考设计、AI 工作规范、截图证据
  AI_硬件设计工作规范.md      ★ 全部铁律，先读
  LR20xx_Datasheet.pdf       LR2012 主芯片规格书（电源脚位见 31~36/127/233 页）
  HTL7G06S009P_datasheet.pdf PA 规格书（7.2V 应用图、SOT-89、RθJC=6.5°C/W）
  SKY13330-397LF_datasheet.pdf 射频开关
  LR2012_eval_module_sch_layout.pdf  官方 490MHz 评估板（ANT_LF SubGHz 页是电源参考）
  LR2012RF1XGS1_..._BOM.xlsx  官方评估板 BOM
  lceda-layout-skill/        ★ PCB 布线规范（用户指定，GitHub staystrongluo-eng 克隆）
  p2x_*.png                  各页定稿截图
tests/
  case2_stage1_pa/           一级 PA 任务书 + 进度 + 上家自审
  case3_stage2_pa/           二级 PA 进度（含最终链路、器件清单、逐网验收表）★
  case4_pcb_layout/          PCB 评审方案 V1 + 用户批准 + 布局进度 ★★ 当前工作重点
  case5_mainboard/ case7_mainboard_pcb/  【已废弃】主板历史，勿续做
eda-work/                    所有 EDA 操作脚本、网表、审计 JSON（证据链）
  eda_local.py               CLI 包装器（见第 6 节）
  case4_*                    PCB 板框/半孔/布局/叠层/DRC 全部证据
delivery_package/LR2012+PA-8W/  资料归档（BOM、规格书、流程、供货证据）
LR2012_8W射频模块_PCB设计检查与实测进度表_工作版.xlsx  用户对照测试用的检查表
review_inputs/case4_approval.txt  用户对 PCB 方案的批准原文
```

## 3. 原理图定稿状态（冻结，未经用户许可不得改连接）

工程：嘉立创EDA「LR2012一级原理图」，三页：
- **P21**：LR2012 主体（U3，QFN32+EP33）、32MHz 晶振 Y2、电源磁珠/去耦、
  射频开关 U4=SKY13330（RF1=天线、RF2=TX、RF3=RX）、RX 链、ANT 链、J1~J4 半孔。
- **P22**：一级 PA（Q1=HTL7G06S009P @3V6）+ 输入/输出匹配 + PA_EN 使能
  （8050+2301P，DIO7 同源互锁）。25 个器件。
- **P23**：二级 PA（Q_PA2 @7V2）+ 匹配 + PA2_VGG 分压偏置 + 7V2 馈电。23 个器件。

最终验证（2026-12-12，全部在线保存+关闭重开核对过）：
- ERC error=0、fatalError=0；92 个器件、51~52 个网络逐脚一致；位号无重复。
- 关键网表（详见 tests/case3_stage2_pa/progress.md 的"最终逐网验收"表）：
  - `PA_OUT = C43-1 + C48-2 + C56-1`（一级输出→二级输入）
  - `PA2_OUT = C62-2 + U4-11`（二级输出→开关 RF2）
  - `PA_EN = R23-1 + Q3-3 + C49-1 + C50-1 + C51-1 + R31-1`（两级+开关同源）
  - `7V2 = J2-3 + FB4-1`；`7V2_PA = FB4-2 + C63/64/65 + L32-1`
  - `PA2_VGG = R31-2 + R32-2 + C66/67/68 + R30-1`（分压 1.00k/2.87k → VGG≈2.447V）
- 最终网表证据：`eda-work/case3_r21_online_reopen.net`、
  `eda-work/repair_final_online_reopen.net`（R22 修复后）、
  `eda-work/repair_final_online_reopen.json`（42/42 项审计通过）。
- P22 有两处**刻意保留的共点短回路线**：(310,525)=Q3-1/R6-1、
  (255,570)=R5-1/P3V3，禁止当残线删除。

### 原理图已知遗留（不阻塞 PCB，打样时注意）
1. Y2 晶振只标"32MHz-3225"，采购型号负载电容 CL 未核实 → C19/C20=12pF 待按实际
   晶体确认。
2. L31=18nH（LQW18AN18NG80D，C1330613）、L32=47nH/4.4A（XR1111SQ-47NJLC，
   C42418211）是按规格书绕线几何 Wheeler 公式换算的标准值，**不是规格书原值**，
   打样必须重新调匹配并测温。
3. SKY13330 在 39dBm 输入时距 40dBm 绝对最大额定仅 1dB 裕量；原理图已挂风险备注，
   演示时限制连续满功率。
4. 规格书微带等效 nH 方块**不是实体器件**，图上只有长度备注：输入 3/5/2/4mm、
   栅偏 2mm、漏极 3+3/5/4mm、7V2_PA→L32=20mm、L32→漏极=4mm。PCB 布线要按这些
   长度约束走线。

## 4. PCB 现状（当前主战场，只完成了布局，未布线）

PCB：`PCB1 / d20fcd23e9f4b231`（同一工程内）。
用户已批准的方案（review_inputs/case4_approval.txt，commit 8939f36）：
- 板框 **42.0×32.0mm**，四角 1mm 倒角；四层板，目标成品厚 1.6mm，
  叠构 JLC04161H-3313（L1-L2 介质 0.21mm）。
- **20 个半孔**（不是 8 个！）：J1/J2 各 8 在底边（x=6…20 / 22…36mm，组内 2.00mm
  间距，y=0），J3/J4 各 2 在顶边（J4=(6,32)/(8,32) 左 GND 对，J3=(34,32)/(36,32)
  右 ANT 对）。孔径 0.65mm、圆形焊盘外径 1.0mm、孔心压板框。
  半孔网络：J1=GND/P3V3/BUSY/NSS/SCK/MOSI/MISO/NRESET；
  J2=GND/3V6/7V2/DIO5/DIO6/DIO7/DIO8/GND；J3=ANT/GND；J4=GND/GND。
  丝印网络名已加。
- RF 微带 50Ω 线宽 **0.38mm**（H=0.21/Er=4.3/1oz 计算值，证据
  eda-work/case4_impedance_review.json；若实际生产叠构变了必须重算）。
- 布局：importChanges 导入 92 器件后删掉 J1~J4 连接器封装，改用手动半孔 →
  当前 **88 个实体封装 + 20 独立半孔**。全部手动布局完成，封装重叠=0，
  52 个 0402 器件相邻焊盘净距全部 ≥0.5mm（最小 C2–L2=0.53086mm）。
  在线保存+关闭重开验证通过，坐标零丢失。
  证据：`eda-work/case4_r11_layout_audit.json`、`case4_r17_online_reopen.json`。

### 布线前的 3 个未闭环阻塞项（case4 progress.md R18~R22 节有全文）
1. **物理叠层不达标**：设了 4 铜层（Top/Inner1/Inner2/Bottom，层 ID 1/15/16/2），
   但读回总厚 66.68mil≈1.694mm≠1.6mm，L1-L2 介质也不是 0.21mm。
   CLI 3.1.6 只有 `getStackup` 读、`modifyLayer` 不支持写厚度。
   → 需要用户在 EDA 界面手动设叠层，或找到可写接口；设完必须重核 0.38mm 线宽。
2. **半孔 DRC 例外**：20 个刻意压板框的半孔产生 40 项 Board Outline↔TH Pad 提示。
   只允许加"半孔压框"专用例外，禁止全局放宽板边间距。
3. **Netlist Error 1 项**：J1~J4 连接器封装被独立半孔替代的既定实现，
   需要网表例外或用户批准。238 项 Connection Error 是未布线的正常状态，
   布完线+铺铜后应归零。
- 另外：PCB 截图导出两次空白已按规则停止，`case4_layout_current.png` 是按 API 坐标
  画的验证图不是 EDA 截图，别拿它当截图证据。

### 布线规则（用户批准 + lceda-layout-skill，两者都要遵守）
- 全程手动布线，禁止自动布线；同一操作连续失败 2 次立即停报。
- RF 链 LR2012→Q1→Q_PA2→U4→ANT：0.38mm 等宽、短直、45° 仅用于转角过渡，
  横平竖直为主，不要最小化斜线；电容内部不穿线；T 型走线；美观优先。
- 匹配件一字排开；每颗接地电容独立就近过孔（距焊盘 ≤0.5mm），不共用地孔。
- 两级 PA 输入/输出禁止长距离平行（净距 ≥3W=1.14mm，否则地线+围栏隔离）。
- RF 链两侧地过孔围栏 1.5~2.0mm；L1 RF 线与同层地铜净距 ≥1.15mm。
- 散热：Q1 顶层地铜约 8×10mm+3×5 热过孔；Q_PA2 约 12×14mm+5×7 热过孔
  （Pdiss≈5.33W）；U3 EP33 3×3 热过孔（规格书 238 页 9 孔测试板）；
  U4 EP 中心 1 个 0.25mm 孔+外围 4 个 0.3mm 孔。全部热过孔 0.3mm 孔/0.6mm 盘/
  1.0mm 间距（除注明），接完整地，备注"散热过孔盖油"（DFM 不过则停问用户）。
- 大电流：一级 0.5A 路径 0.8mm；二级 7V2 链 3.0mm 铺铜/宽线，每次换层 8 个 0.3mm
  过孔；去耦顺序从 PA 馈电点向外 100pF→1nF→10µF。
- 执行分段（每轮 DRC+截图+progress.md+commit）：板框布局(已完成)→半孔(已完成)→
  RF 链布线→电源大电流→散热敷铜→Gerber/BOM/DFM 交付。

## 5. 设计决策记录（不要再翻案）

- 一级 PA 拓扑照抄 DreamLnk DL-LLCC68PA-S-470M 量产模块图（用户本人设计复现），
  不照抄规格书 EVB 的微带方块。
- L14=27nH 是**并联对地**匹配件（官方 Switchless 拓扑），PA 输入从 L14 上端节点接出。
- VDCC：U3-12(VDCC1) 经 FB1 磁珠到 U3-26(VDCC2)，不接 3V6；C16=10µF+C17=100nF 保留。
- VBAT 只用 U3-17（P3V3 经 FB2 馈电+C52=470pF+C53=4.7µF）；U3-31/32 按规格书悬空。
- VPAX：U3-13(VPAX1)—FB3—U3-2(VPAX2)，两侧各 2.2µF（C54/C55）对地。
- VR_PA 的 C11=470pF 并在 VR_PA 对地，**不在射频链路上**（用户亲自纠正过）。
- PA_EN 使能=8050+2301P；DIO7 经 10K 串阻后接 20K 对地+100K 到开关 CTRL
  （100K 两端不得被跳线短接——用户亲自修过的错）；2301P 栅极 100K 是串联不是分压。
- 二级栅偏 1.00k/2.87k 分压（VGG≈2.447V）与一级 2.2k/4.3k（VGS≈2.18V）不同是刻意的：
  两级 VDD 不同、目标 IDQ 都约 200mA，用户已问清并认可。
- 级间无衰减器/隔离器（一级 27dBm 直驱二级）；输出隔直 C62=100pF 按 BOM 执行。
- SPI/BUSY/NRESET 不加串联电阻（用户裁决，覆盖官方参考板）。

## 6. EDA 操作环境（血泪经验，务必遵守）

- CLI：`G:/工作/JLCDFMApp-setup-x86_64-3.1.6/lceda-pro/lceda-pro.exe`（3.1.6）
- 驱动：`sys.path.insert(0,'eda-work'); import eda_local`
  `eda_local.SID='<活会话id>'; eda_local.run(code_file=..., args=..., timeout='120000')`
  注意 timeout 是字符串毫秒；脚本顶层 await，**`eda` 是全局对象（不要 require）**，
  结果用顶层 `return {...}` 返回（console.log 拿不到）。
- 会话 ID 每次用户重开工程都会变：先 `lceda-pro session list` 取。
  模块工程当前常见会话标题「LR2012一级原理图」。
- 切页：`eda.dmt_EditorControl.openDocument(uuid)` + **`activateDocument`**（缺了会
  读到上一页！），再 `waitForDocumentReady` + `sch_Document.waitForAllDocsConsistent`。
  页 UUID 以 R78 脚本 pages 表为准（P1_CHARGER=1643c4caa4ecc645 这种 15 位hex，
  少一位会静默切页失败）。
- **API 保存不落云**：所有画布改动必须用户在 GUI Ctrl+S 才真正在线保存。
  验收标准动作 = 请用户保存→关闭重开→再导网表对比。
- 网表：`sch_ManufactureData.getNetlistFile(name,'Protel2')` 的 `f.text()` 是画布实时
  态（行尾 \r\r\n）。语义对比脚本 `eda-work/case7_verify_net.py`（基线
  case6_r19_full.net 是主板的，模块用 case3_r21_online_reopen.net 系列）。
- 连通性铁律：
  - 引脚/旗标/线端必须落在**线段端点或折点**上，压中点不导通。
  - 网表连通按端点对端点，但 EDA 标签分组按任意接触 → **桩线端点压邻桩线身会串网**
    （主板灾难的根因）。新建桩彼此留净距，别互压。
  - 符号 y 坐标对画布镜像；`sch_PrimitiveWire.getAll()` 无参、只读当前打开页。
- 标签：`sch_SourcePrimitiveAttribute.addNetLabel({projectId,schematicName,pageName,
  primitiveId,x,y})`，锚点必须压导线（悬空返回 ok:true 但静默不生效）。
  桩线末端⊥形无位号 1 脚符号**不携带网名**，网名只认导线标签属性。
  命名线 `sch_SourcePrimitiveWire.add({...,line:[[x,y],[x,y]],net})` 一步带标签。
- 器件：Source update 会丢器件库绑定 → 改完必须 ERC 复查 MISSDEVICE；丢了就
  remove+从工程库重放。禁止用 Source update 挪坐标。替换器件注意新符号原点偏移
  （L31/L32 曾偏 0.204），必须读回引脚坐标对齐原导线端点。
- 删除统一用 `sch_PrimitiveObject.delete([ids])`（Attribute.delete/Wire.delete 有假
  失败）。位号放置前自己 `sch_PrimitiveComponent.getAll` 查重，别信自动去重。
- 每 invoke 命名线/标签操作 ≤12 个目标（26 个会超 300s 预算）。
- git 推送：本机 GitHub 直连被墙，须走 mihomo 代理 `127.0.0.1:9674`
  （仓库已配置 http.proxy/https.proxy，端口变了就改 git config）。

## 7. 打样前 Checklist（给 Astra6.3 的下一步）

1. 读 docs/AI_硬件设计工作规范.md + 本文件 + case3/case4 progress.md。
2. 解决第 4 节 3 个阻塞项（叠层、半孔 DRC 例外、网表例外），需要用户配合处直接问。
3. 按第 4 节规则分段手动布线，每轮 DRC+截图+progress.md+commit（commit 注明轮次）。
4. 布线完成后：完整 DRC（除已批准例外）+ DFM + Gerber/BOM/坐标输出 +
   更新 PCB 检查表 xlsx。
5. 打样实测清单（提醒用户）：两级匹配重调、L31/L32 值复核、IDQ 实测（一级/二级均
   目标 200mA）、SKY13330 满功率温升、Q_PA2 壳温（Pdiss≈5.33W）、晶振 CL 核实。
6. 任何规格书没写清的地方：列选项问用户，禁止猜。

---

*本交接基于 commit 9fd0727 及之前全部 progress.md 证据整理。模块原理图定稿验证记录
见 tests/case2/case3，PCB 布局验证见 tests/case4。*
