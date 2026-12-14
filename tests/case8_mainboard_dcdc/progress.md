# 案例8：主板单页图 · DCDC 3.6V 供电区域（P24_MAINBOARD）

日期：2026-12-14　执行：Kimi（case8）　状态：**已完成，ERC error=0，网表逐脚核对通过**

## 任务
在「LR2012一级原理图」工程新建单页主板图（不分五页，按功能分区扩展），本案例完成第一个区域：DCDC 3.6V 供电。P21/P22/P23 只读未动。

## 新增页面
- P24_MAINBOARD（uuid 45a2954c3a21517d），A4 横向，页码 4

## BOM（DCDC 区域）
| 位号 | 型号 | 值/参数 | 封装 | 立创编号 |
|---|---|---|---|---|
| U5 | TPS62933FDRLR | 3.8~30V 降 0.8~22V 3A，2.2MHz | SOT-583 | C5219272 |
| L40 | APSWPA5040S4R7MTF | 4.7µH 3A(Isat 3.5A) | 5040 | C5363753 |
| C80/C81 | — | 10µF/25V X7R | 1206 | — |
| C82 | — | 100nF/50V | 0805 | — |
| C83/C84 | — | 22µF/16V X7R | 1206 | — |
| C85 | — | 100nF/50V | 0805 | — |
| C86 | — | 100nF/50V（BST自举） | 0805 | — |
| C87 | — | 33nF/50V（SS软启动） | 0805 | — |
| R40 | — | 35.0K 1% | — | — |
| R41 | — | 10.0K 1% | — | — |

反馈公式：3.6V = 0.8 × (1 + 35K/10K)。RT 悬空 = 默认 500kHz（规格书允许）。

## 拓扑（网表命名）
- BAT_SYS（输入，来自电池系统）：U5.VIN、U5.EN（短接使能）、C80/C81/C82 上端
- GND：U5.GND、全部去耦电容下端、R41 下端（9 个 GND 旗标）
- SW_3V6：U5.SW → L40.pin1，C86 下端
- BST_3V6：U5.BST → C86 上端
- SS_3V6：U5.SS → C87 上端
- 3V6：L40.pin2 → C83/C84/C85 上端、R40 上端
- FB_3V6：U5.FB ← R40/R41 中点

## 验证结果（证据在 eda-work/）
- 网表：case8_final11.net（getNetlistFile('Protel2')，JSON 格式，pinInfoMap 逐脚核对，12 器件全部正确）
- ERC：error=0；P24 仅余 NETOBJECTONGRID×19（未对齐网格，外观类）+ CHECKFLOATPIN×1（RT 悬空，设计使然）；SHOWDANDLING×2 与 ATTRMATCHCODE×2 均在 P21/P23，属历史遗留
- 截图：case8_p24_final11.png（getPngFile 返回 ZIP，含 4 页 PNG，取 P24 页）
- 过程脚本：case8_r1_place_dcdc.js … case8_r10_atomic.js（r10 为最终原子化重建）

## 本轮踩坑记录（重要，后续区域直接照做）
1. **Source 添加的导线线段之间不导通**：端点完全重合也不行；只有"引脚/旗标↔导线端点"导通。→ 每个网络用一条折线干线（line 多顶点），引脚直接压干线端点/折点；支线末端无法压干线时必须给支线挂网络标签，靠网名合并。
2. **导线不能有任何重叠**（哪怕部分重合），否则 EDA 会自动把重叠线融合成"巨线"，可能穿过器件引脚造成短路假象。移动器件后旧支线必须删干净再补。
3. 画布 sch_PrimitiveWire.getAll() / sch_PrimitiveAttribute.getAll() / sch_PrimitiveText.getAll() 返回 Promise，必须 await；折线的 line 字段是逐段展开的点列（相邻段端点重复出现），匹配时要去重。
4. sch_SourcePrimitiveAttribute 的删除方法是 removeNetLabel（不是 remove）。
5. 箭头函数简写体内不能用 await（V8 报"missing ) after argument list"），异步辅助函数要写 async function。
6. addNetLabel 的标签渲染：文字右对齐、锚点在导线上方；短支线标签会盖住引脚编号，必要时应改竖直支线或调整锚点。
7. 对连接器引擎反复做增量外科手术会导致"导线组"索引错乱（同名网络冲突、标签串线）。**一次到位：一个区域一个原子脚本，先全删后全建，同脚本内 waitForAllDocsConsistent + 网表自检。**

## 假设与遗留
- 输入网络名沿用主板电源树旧方案 BAT_SYS（12V 电池→DCDC 的级联细节待电池节数裁决后定稿）
- RT 悬空按默认频率；如需精确 500kHz 外接电阻，等用户确认后再加
- **保存提醒**：以上均在无头会话画布完成，历史项目证明 API 保存不等于云端落盘。请用户在 GUI 打开工程确认后手动 Ctrl+S。
- 未 commit（遵循"有明确里程碑再推送"的指令）

## 2026-12-14 第二轮：P24 标签可读性整改 + EN 物理断连修复（K3.1 Pro）
- 证据：netlist_p24_r4.json（30 脚逐脚与 case8_final11.net 基线 ALL MATCH）、截图 eda-work/p24_final_labels/、fix_en_trunk.js
- 改动：BAT_SYS 标签移至干线中段 (290,415)，删除 U5 左侧压引脚名的竖排 BAT_SYS；SW/BST/SS/3V6 标签全部挪到空区；SS 支路 drop 从 x=590 改到 x=570 腾空间
- **重大发现**：U5.EN（2 脚）此前只靠支线标签与干线"网名合并"成网，物理上没接通（线-线端点不导通）。已重建干线为多顶点折线 [250,415→485,415→485,425]，VIN(485,415) 为折点、EN(485,425) 为终点，真正物理连通；删除造假支线
- ERC error=0；已在用户在线会话 save=true
- 新增坑入档：网名合并会掩盖物理断连（两份规范文档 13.2/6.2 已增补）；网表导出偶发返回空 {}，需重试等待（≥3s）
