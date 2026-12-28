# RC27 历史记录，仅供旧接口排查

其中的命令、测试状态和写入步骤已过时。使用 RC28 时从根目录 SKILL.md 开始。

# canonical/ — 立创 EDA 原理图生成执行器 · **试用版 EXECUTOR_VERSION 3.27.3-rc27-geometry-hardgate**

> **状态（2026-12-19，rc27.3 geometry-hardgate）**：仍是 **rc 试用版**，不是稳定一键出图工具。真机最后一次是 **rc9** 的 19 器件 Boost 全流程：final gate **PARTIAL**；其后 rc10–rc21 全部**只有离线/Mock 验证**（EDA 会话已被清理）。rc16 elecaudit 实测抓出 rc9 的 D1(SS34) 接反（电气意图错，未重画）。
> 已知未修：rot90/270 标签锚点未实测；设计ator/value/pin 文字未建模（`text_issues` 只覆盖 net-label 文字）；`DeviceInspectorCompat` / 写回失败 5 类 + 一次局部恢复 / `00-failure-baseline/`；会话超时后的恢复；y-down 旧 plan 迁移工具。

## 最新变更（按时间倒序：rc27.3 → rc8；更早说明见文末）

| 版本 | 一句话 |
|---|---|
| **v3.27.3-rc27-geometry-hardgate** | **Codex 方案 P0/P1 落地**：统一 `lib/geometry_engine.py` 几何碰撞/安全间距硬 gate（body 重叠/边缘接触/间距不足、导线穿体/近引脚/近 keepout/出界、label 文字压线/压器件、flag 碰撞、不同网端点接触/重叠/近距都硬阻断；同网 T 分支与引脚连接合法；正交 X 交叉只记 notice，不算错误；空间网格桶索引）；`plancheck` 输出 `GEOM_*` blocking issues；`gate` 新增 `geometry_clearance_pass`；文字碰撞由 warning 改 **HARD FAIL**（`lint_zero` / `text_bbox_overlap_zero`）；新增 `lib/autoroute.py` 正交连续布线（默认 opt-in `--autoroute` / cfg.autoRoute：布局后按 targetNetlist 布树、避障、可复现，DCDC 示例 39 线/47 标签被替换/0 error/62 合法交叉，validate 0、simulate 0 diff、FakeEda gate PASS）。测试 v3273 33 项；全量 27 suite 全绿 |
| **v3.27.2-rc27-reviewfix** | Kimi 复核修复：电气/布局审核收紧 |
| **v3.27.0-rc27** | 网名规范（P4b）：`NETNAME_SINGLETON`（单脚自定义网名）、`NETNAME_SIMILAR`（GND+PGND 等相似地网名，除非有隔离）、`NETNAME_LONG`（长网名 → 文字更宽）——非阻塞 warnings（`stats.netnameWarnings` + `plan_tool validate` 打印）；elecaudit 地脚别名扩到 VEE/SGND/GNDA/GNDD/0V；碰撞 fix 提示补“缩短网名”。测试 v327(10) |
| **v3.26.0-rc26** | **回退修复 rc24 补桩 ONENETNAME×7**：补桩导线**不带网名**（`net=None` 纯导线），网名仍由原 addNetLabel 给；`labels_match_plan` 接受 stub 锚点（`label_repairs`/`stubMatched`）；`_label_repair` 记录锚点到 ck.labelRepairs。测试 v326(6) |
| **v3.25.0-rc25** | `DESIGNATOR_NONSTANDARD`：位号必须 `标准前缀+数字`（R1/C3/BT1/TP1/U1/Q1/J1/F1/L1…）；RA/RB/Rb/RST/Rf/R/R1A → 报错+BLOCKED；`plan_tool.py rename-designators` 一键重命名（RA→R8、RB→R9…）并同步 parts/labels/nc/pins/bodies/pinRot/pinNames/targetNetlist/blocks/batches；boost fixture 已改标准位号（D_TVS_IN→D2、C_IN1→C1…）。测试 v325(10) |
| **v3.24.0-rc24** | rc23 真机 3 条：① final 回读缺 label → **自动补 30 长命名导线桩**并重读重判一次（`05_label_repair`）；② `drc_zero` 风格降级只看**电气检查**（netlist/nc/electrical_review），不再被 label/截图连累；③ fast 模式 `batch_screenshots_exist` 非阻塞。测试 v324(9) |
| **v3.23.0-rc23** | **预碰撞把导线长度算进去**：`textmodel.wire_issues`（导线全长 vs 标签文字框 / 器件本体 → `WIRE_TEXT_OVERLAP` / `WIRE_BODY_OVERLAP`，validate 里 `wireCollisionWarnings` 非阻塞）；`autoplace.footprint` 纳入挂在本器件引脚上的导线；`move_wires=True` 可带线一起移动（wire 跨两个器件则 BLOCKED）|
| **v3.22.0-rc22** | **默认快跑**：`checkMode=final`（不做原子检查；全部写完只在 final 读回做 DRC/lint/netlist/gate）、`blockAtoms=true`（每块 1 原子）、预检空隙 ×1.2（gap 36 / margin 14.4）；**文字碰撞不再阻塞**（仅文本 lint / text overlap → warnings）；f407 mock invokes **132→42**、fullDrc **12→1**、gate PASS。测试 v322(7)+v322b(4) |
| **v3.21.0-rc21** | **attr 归一化提前到首个 block DRC 之前**（`attrBeforeBlockDrc` 默认 true；place→nc→attr→atoms+blockDRC→final）；preview 标签改用 per-rot lead & 真实 net 文字（去掉 `[ref.pin]` 假后缀）；`test_v321_attr_order.py`(6) |
| v3.20.0-rc20 | 效率：FAST 模式 `blockAtoms`（每块 1 原子；Boost 19→6 atoms；f407 mock invokes 132→64）；`--block-atoms`；`test_v320_block_atoms.py`(8) |
| v3.19.0-rc19 | 合并 kimi layoutfix：`max_row_width=900`、`PAGE_CAPACITY_EXCEEDED`、执行器 `prepare_effective_plan` 强制布局预检、`meta.autoplace`；`test_v3161_layout_preflight.py`(10) |
| **v3.18.0-rc18** | attr 阶段去 N+1：per-part `sch_PrimitiveAttribute.getAll(c.id)` ×2 轮 → 整页 `getAll()` 1 次/轮 + 兜底；`changed==0` 时跳过 save/wait；返回/日志 `timing`。测试 `test_v318_attr_perf.py`（8 项）。**未在真机复测**（会话已被清理） |
| v3.17.0-rc17 | 修正 rc16 corrected plan 仍带旧 y-down keepout 的错（预览把标题栏画到了右上角）→ 重排计划 + 默认 validate 也校验 measurement↔keepout 一致；`test_v317_preview_keepout.py`（4 项） |
| v3.16.0-rc16 | 电气语义审核 `elecaudit`（pinName：LED/二极管极性、2 脚同网 POSSIBLE_DEVICE_SHORT、GND/NC/EN 引脚角色、TEMP 接地备注）+ gate 验收拆分为 DRAWING/NETLIST/ELECTRICAL_REVIEW/VISUAL；**实测抓出 rc9 boost 的 D1 接反** |
| v3.15.0-rc15 | 修 Y 轴方向（EDA API y 向上；PNG 需翻转）+ 标题栏测量改为自适应且 fail-closed（不合理→BLOCKED，绝不假 VERIFIED）；rc9 旧 plan 现被 `BODY_KEEPOUT/TEXT_KEEPOUT` 拦下（28 issues）；新测试 `test_v315_yaxis_frame.py` |
| v3.14.0-rc14 | rc13 补变更记录 + 新测试 `tests/test_v313_drcclass_shots.py`（8 项）；README 顶部重写 |
| v3.13.0-rc13 | `DRC_COUNT_MISMATCH`（total≠items）在 netlist 通过时归 WARNING；`allshots`=checkpoint shots ∪ `shots/*.png` |
| v3.10.0-rc12 | `DrcClassifier`：FATAL / INTERMEDIATE_EXPECTED / WARNING / UNKNOWN；仅 warning → `PASS_WITH_WARNINGS`（不写 drc_zero/COMPLETE）|
| v3.9.0-rc11 | 锚点同源：`lead_for(plan, rot)` 贯穿 gate/textmodel/frame/offline；rot0 文字框实测方向（向右）|
| v3.8.0-rc10 | 锚点按真机读回逐方向：rot0→pin+10、rot180→pin+30（`lib/anchor_model.py`）|
| v3.7.1-rc9 | autoplace 网格对齐（修 NETOBJECTONGRID）|
| v3.7.0-rc8 | `plan_tool autoplace`：实测安全区内确定性排布、留 ≥gap 间距、避标题栏（先定位再布线）|
| v3.6.0-rc7 | 标题栏按**本页实测**（PNG 像素测量）→ 硬闸门；真机写入前 strict 校验，未实测/夹具 → `FRAME_NOT_VERIFIED` 0 写入 |

完整小节在文末（v3.14 → v3.9，以及靠前的 v3.7 → v3.6）；评审记录见 `../REVIEW-评审记录.md`。

## v3.7.1（rc9）— autoplace 网格对齐（NETOBJECTONGRID 修复）

- 真机验证暴露：shelf 排布坐标未对齐原理图网格 → EDA DRC NETOBJECTONGRID（中间态不允许）→ block DRC 失败。
- 修复：utoplace(... grid=5.0) 把每个器件**中心** snap 到 5 单位网格（bbox 随之对齐），pins/30 长标签引线 anchor 全部落在网格上（Boost 19 器件实测：off-grid pins 0）；alidate 0 issue。
- 测试 	est_v37_autoplace.py 加 W7：all pin/anchor coordinates on the 5 grid。

## v3.7（rc8）— 放置前先选位置：utoplace（实测安全区内确定性排布，留间距、避标题栏）

- plan_tool.py autoplace --plan p.json --out p2.json [--gap 30] [--margin 12] [--row-gap N]：把每个器件的**整个占位**（body + pin 条 + 30 长标签引线 + 预测标签文字框）在实测 pageBounds 内按 shelf 行排布；keepout（实测标题栏）四周再留 --margin；任意两个占位间距 ≥ --gap → 器件不重叠、不压字、不出框。
- 只在**布线前**运行（plan 有 wires → BLOCKED，不静默改线）；同步移动 parts/pins/bodies（labels 由 pin 决定、自动跟随），重算 planHash 并重新 validate；放不下 → BLOCKED（exit 2），不缩放、不删器件。
- lib/autoplace.py（ootprint()、utoplace()）；测试 	ests/test_v37_autoplace.py（19 器件全部在实测安全区内、避开 TITLE_BLOCK、占位最小间距 ≥30、0 overlap、有 wire → BLOCKED、gap 太大 → BLOCKED）。
- EXECUTOR_VERSION = 3.7.0-rc8。

## v3.6（rc7）— 标题栏禁放：必须“本页实测”，写入前硬拦（用户反馈 BT1/C2 压标题栏）

> 反馈：真实运行把 BT1/C2 压进右下角标题栏 —— 因为 plan 里用的是**通用 A4 测试夹具**的 keepout（[1243,1008,1643,1158]，1655×1170 的页），而这页实际是 **1170×825**，真实标题栏约 **[459,634,1170,825]** → validate 从未看到重叠。

**v3.6 改动**
- rame_tool.py inspect 自动测量：只读 API 探测 → 用 sch_ManufactureData.getPngFile(2200) 导出本页 PNG → 红色外框/标题栏外框像素测量 → 线性映射到官方 sheetBBox → pageBounds（sheetBBox 内缩 20）+ TITLE_BLOCK keepout；输出 evidenceLevel: REAL_PAGE_PNG_MEASUREMENT、erifiedOnRealPage: true、measurement{exportPixelSize,outerFramePixel,titleBlockOutlinePixel,sheetBBoxOfficial,titleBlockRectLogical,pageBoundsLogical,method}，planFieldsProduced 可直接写进 plan。测量失败 → FRAME_GEOMETRY_UNVERIFIED（仍 BLOCKED）。rame_tool.py measure --png --sheet-bbox 可离线复算。
- plancheck.validate_plan(plan, strict_frame=True)（real-EDA 用）：rameEvidence.evidenceLevel 必须是 REAL_PAGE_PNG_MEASUREMENT / REAL_READONLY_PROBE 且 erifiedOnRealPage===true；measurement.titleBlockRectLogical/pageBoundsLogical 必须与 plan 的 keepout/pageBounds 一致（±1）；否则 FRAME_EVIDENCE_TEST_FIXTURE / FRAME_EVIDENCE_NOT_MEASURED / FRAME_EVIDENCE_MEASUREMENT_MISSING / FRAME_EVIDENCE_MEASUREMENT_MISMATCH 直接失败。**TEST_FIXTURE 在真机上=失败**（离线/Mock 仍可用夹具）。
-
un_eda.BoardRun.run()：**非 mock（真实 EDA）在第一次 invoke 之前**跑 strict validate → 不通过 → FRAME_NOT_VERIFIED，**0 invoke / 0 写入**（不进入清页、不写第一颗器件）。
- plan_tool.py validate --strict-frame；plan_tool.py frame apply-evidence --plan p --evidence ev.json 把实测证据写进 plan（pageBounds/keepouts/evidence），重算 hash 并 strict 复验。
- 既有的 bodies/pins/wires/labels(30 长引线)/GND flag/文字框 (BODY_/PIN_/WIRE_/LABEL_/FLAG_/TEXT_ * _KEEPOUT、LABEL_TEXT_OVERLAP、TEXT_BODY_OVERLAP、LABEL_THROUGH_SELF_BODY) 继续对**实测 keepout** 生效。
- 新测试 	ests/test_v36_titleblock_gate.py（17 项）：真实页 PNG 测量（标题栏 459.4/634.3/1170/825）、strict 拒夹具、测得的 plan 过 strict、改 pageBounds/keepout/删 TITLE_BLOCK → mismatch、器件进标题栏 → BODY_KEEPOUT+TEXT_KEEPOUT、真机型 run 遇夹具 → FRAME_NOT_VERIFIED 0 invoke、CLI apply-evidence / --strict-frame。
- EXECUTOR_VERSION = 3.6.0-rc7。

## v3.4（rc5）— 原子任务的同网依赖修复（M3F/HY4F 反馈第 1 优先项）

> 反馈原话：R2 原子因一侧带命名线被提前执行，其 `VOUT_PRE` 导轨片段属于后面的 C7–C11 → 触发失败，恢复 12 分 47 秒。
> 根因：原子顺序只看 kind/prio（rail / 带命名线 / 带标签 / 其他）+ 首次出现；**没有按网络依赖**。

**修复（`lib/atomic.py::wire_components` + `run_eda._execute_atom.write_side`）**
- `atomic.net_component_wires(plan)`：按几何连通（端点落到别的导线 ≤0.05，双向）求**导线同一网络分量**。
- 原子某一侧写入**带命名（net 非空）导线**时 → 在**同一次原子写入**里补齐它所属的**整条同网导线分量**（“整条命名网络先建完”）；补齐的导线按 `atomItems`（8）分块。后续本来拥有这些导线的原子遇到 `coveredBy` 会 **skip**（幂等、不重复写、不重排 side1→side2、不改检查）。
- 开关：`limits['netBackbone']`（默认 **true**；`config.batchLimits.netBackbone`）；设为 false 可复现旧行为（A/B / 回归对照，见 `tests/test_v34_net_dependency.py` D14）。
- 实测（mock，f407）：`HSE_00` 原来只写 `w0`（XI 命名线）、`w1` 属 `HSE_02`；现在同一次写 `w0,w1`。`DECOUPLING_00` 原来只写 `w36`（3V3），现在 2 个 chunk 写完整 `w36..w51`（16 根）。tps：`VIN_INPUT_01` 写全 `w0..w4`、`SW_VOUT_00` 写全 `w19..w24`、`FEEDBACK_00` 写全 `w29,w30,w31`。
- 计数：f407 invokes **131→132**（+1 chunk）、writes 81→82；原子仍 37、fullDrc 仍 12、截图仍 24；gate PASS / 网表 / readback 计数不变。tps invokes 仍 77。`netBackboneExtraWires`：f407 16、tps 13。
- 回归：`tests/test_v34_net_dependency.py`（18 项）：分量计算、旧顺序缺口（HSE_00 有 w0 无 w1 / DECOUPLING_00 有 w36 无 w37..51）、修复后同一次写全、无重复写（每根导线恰好 created 一次）、旧行为开关对照、tps 同型、版本 bump。

**未做（仍需真机验证/下一轮）**：按网络**批量 `create()` 合并多段线**（第 2 优先项，需授权空白页验 `line` 回读兼容）；`addNetLabel` 右侧锚点/30 长度（rot 0/90）仅对称假设（已标 TEXT_METRICS_UNVERIFIED）；官方标题栏矩形 / 实页 PNG 测量证据流程。`EXECUTOR_VERSION = 3.4.0-rc5`。

## v3.3（rc4）— 对照 M3F/HY4F 反馈后的新版任务书补齐（先读这一节）

> v3.2（rc3）只覆盖了 14:50 旧版任务书；16:01 更新后的任务书新增 4 类要求，v3.2 缺。v3.3 补上：

**A0 页面预检快速失败（`PAGE_NOT_READY`）** — `lib/jsgen.py`
- `pageState()` 明确读实际 projectUuid / pageUuid / `getDocumentReadyState(PAGEID)`；`openPagePrecheck()`：不符或 notLoaded → **最多 1 次** `openDocument`（必要时 1 次 openProject）→ 短有界等待 8×400ms → 仍 not ready → `PAGE_NOT_READY`（不再 14×openProject / 12×openDocument、不重启会话）。
- `00_open` 返回 `{ok,code,precheck}{expected,before,after,reopenAttempts,waitedMs,elapsedMs,action}`；`run_eda` 立即 `_fail('PAGE_NOT_READY')`、写 `page_precheck.json`、**0 写入**、失败交付；失败后再 fresh → `POLICY_STOP`。
- 其它 stage 的 `openPage()` 只做快检；不 ready 抛 PAGE_NOT_READY（→ StageFailure PAGE_NOT_READY）。

**§0 状态口径 + 每次交付 `result.json` / `DELIVERY.md`** — `run_eda.py`
- `COMPLETE`（gate PASS）/ `COMPLETE_WITH_BLOCKED`（PASS_WITH_BLOCKED）/ `PARTIAL`（有块完成但失败）/ `FAILED`（无完成块）；`gate.json.productStatus`、`gate_summary.productStatus`+`counts`。
- 每 run 在 `<out>/<board>/result.json`：`status, freshAttempts, localRepairs, completedBlocks, failedBlocks[{block,code,refs}], completeProductCount, blockedCompleteCount, partialProductCount, failedProductCount, artifacts, ...`；并写 `DELIVERY.md`。成功/失败都写；`PARTIAL/FAILED` 保留现场。

**A3 `compact-layout`（解决 M3.1F 过度分散）** — `lib/compact.py` + `plan_tool.py compact-layout`
```bash
python plan_tool.py compact-layout --plan bad.json --out fitted.json --report r.json \
    [--part-gap 20] [--block-gap 30] [--grid 10] [--max-occupancy 0.60] [--anchor BLOCK] [--preview-prefix P]
```
- **整块刚性平移**：按 `blocks` 归属（parts/wires/flags/labels 全部归属；wire 端点触到多个块的 pin → `CROSS_BLOCK_WIRE` → BLOCKED），锚块（默认器件最多的块，可 `--anchor`）不动；其余块在 pageBounds 的 grid 上搜索使外层 bbox 面积最小的可行块框（避开 keepout、block-gap、part-gap）。
- 输出 before/after 占用率（parts envelope bbox / pageBounds area）、`blockShifts`、wire 总长对比、`planHashRecomputed`、`netlistUnchanged`、`blockAttribution`；`--preview-prefix` 生成 before/after PNG+SVG。
- 不缩放、不删器件；约束不满足 / validate 不过 → **BLOCKED（exit 2）**。f407/tps 有跨块直连 wire → BLOCKED（不硬压）。

**A4 文字框模型（提前拦截 LBL-LBL / 文字压器件 / 文字压标题栏 / inward pin）** — `lib/textmodel.py`
- 用真实 rc2 readback 的 31 个标签文本框标定：`W=Σ perCharWidth[c]`（残差 0.0）、高 5.1、anchor=lead end（pin+30*dir）、方向规则（180/270 观测；0/90 对称假设）。**f407 12/12 计划标签的预测框 == 真实回读框**。
- 新增错误码：`LABEL_TEXT_OVERLAP`（标签↔标签文字）、`TEXT_BODY_OVERLAP`（长网名文字压器件）、`TEXT_KEEPOUT`（文字压标题栏）、`TEXT_OUT_OF_BOUNDS`、`LABEL_THROUGH_SELF_BODY`（inward pin：引线/文字框穿自身 body）。
- `fit-layout` 也把标签文字框纳入可行域（只靠图形能过、文字压 keepout → 会多平移）。
- **位号/Value 精确位置由 EDA 按符号库放 → 不硬判**，如实 `TEXT_METRICS_UNVERIFIED`（`stats.textMetrics.unverified`）；未观测字符 / rot0·90 标签也标 UNVERIFIED；final `textaudit.text_overlaps` 未改，仍是第二闸门。
- 非标准符号/inward pin：`LABEL_THROUGH_SELF_BODY` 提前失败；仅“未穿 body 但库 rotation 与真实不符”的情形需授权 scratch 实测（未验证）。
- `render` 画出预测标签文字框（紫框；文字碰撞红框）。

**版本**：`EXECUTOR_VERSION = 3.3.0-rc4`；旧 3.2.0-rc3 / 3.1.0-rc2 checkpoint 均不复用（epoch mismatch → STATE_CONFLICT, 0 invoke）。


> **用户入口在上一级 `START_HERE.md`**：用户只下达一句电路任务；本目录文档是 AI 的包内执行规范，无需用户复制。

> **状态：v3.2.0-rc3（release candidate）**。本轮只做了离线 / mock 验证，**没有重跑真实 EDA**（旧 v3.0.0 的 F407/TPS 真实 fresh 仍是旧版图纸证据，不能当 rc1 的真机证据）。
> 其他 LLM 可以开始试用；**未验证**：新电路真实 EDA 重放、任意电路/任意模型泛化、真实 EDA 上的原子任务时序。

## v3.2（rc3）这一轮改了什么（先读）

> 两个已复现问题一起修：① 网络标签阶段慢（重复整页读 / 重复 openPage / 逐原子截图）；
> ② 器件出图框 / 压右下角标题栏（`pageBounds` 原先可选、标题栏无 keepout）。
> **不减少检查、不改 gate、不缩 bodies、不删边界约束**；`lib/gate.py`、`lib/localcheck.py` 的判定规则未变（只修了 SHORT_CONFLICT 报错消息的格式化崩溃）。

**A. 图框 / 标题栏禁放硬闸门（plan 强制字段，不是可选）**

```json
"pageBounds": [x0, y0, x1, y1],
"keepouts": [{"id": "TITLE_BLOCK", "rect": [x0,y0,x1,y1], "reason": "右下角标题栏禁放"}],
"frameVerified": true,
"frameEvidence": {"projectUuid": "...", "pageUuid": "...", "source": "...", "evidenceLevel": "TEST_FIXTURE | REAL_READONLY_PROBE", "extraKeepoutsChecked": true}
```

- `validate` 新增（真实几何，不只看器件中心）：`PAGE_BOUNDS_MISSING` / `FRAME_NOT_VERIFIED` / `FRAME_EVIDENCE_MISSING|MISMATCH` / `KEEPOUTS_INVALID|UNVERIFIED`；`BODY_OUT_OF_BOUNDS` / `BODY_KEEPOUT`；`PIN_OUT_OF_BOUNDS` / `PIN_KEEPOUT`（pin 条 = anchor + `pinRot` 反方向 30 × 半宽 6）；`WIRE_OUT_OF_BOUNDS` / `WIRE_KEEPOUT`；`LABEL_OUT_OF_BOUNDS` / `LABEL_KEEPOUT`（含 addNetLabel 的 30 长自动引线）；`FLAG_OUT_OF_BOUNDS` / `FLAG_KEEPOUT`（GND flag 框 = [x-10,y,x+10,y+19]）。
- `python frame_tool.py inspect --session <id> --out frame-evidence.json`：只读探测官方 API（页面 titleBlockData + sheet 图框 bbox + 尝试取标题栏矩形）。**拿不到标题栏矩形 → `FRAME_GEOMETRY_UNVERIFIED` → BLOCKED（exit 3），不得用 A4 模板猜**。
- `python plan_tool.py frame apply-fixture --plan p.json --fixture fixtures/frame/frame-A4-test.json`：把**有证据的测试图框夹具**写上（`evidenceLevel=TEST_FIXTURE`、`verifiedOnRealPage=false`；仅示例/测试用）。
- `python plan_tool.py fit-layout --plan bad.json --out fitted.json [--report r.json]`：**最小整体平移**（不动相对位置/旋转/网表/批次），同步 parts/pins/bodies/wires/flags，重算 hash 并重 validate；**装不下 → BLOCKED（exit 2）**，不缩放、不删器件。
- `python plan_tool.py render --plan fitted.json --out preview.png [--svg preview.svg] [--view page|content]`：画图前预览 —— 安全区、标题栏 keepout、器件+位号、引脚条、导线、标签自动引线、GND flags、碰撞红色高亮。**向用户请求真实 EDA 授权前先看预览**。
- `run_eda.py`：`BoardRun.run()` 在**第一次 EDA invoke 之前**先做 `validate_plan`（含图框）；非法 → `PLAN_INVALID`，**写调用 0 / invoke 0**。place 后真实读回保留为第二道闸门（新增 `BODY_KEEPOUT`）。

**B. 网络标签阶段提速（同一 plan 的 A/B；不改目标网表与最终 gate）**

- `readLabels(ws)` 可传入已读 wires；`stateFp(st, ws, l)` 可传入已读 parts/wires/labels；`stage_atom_write` 一次快照（`readParts` 一次；有 wire/label 才读 wires；有 label 才读 labels —— 标签块只把 wires 读 1 次；纯 flag 块 0 次 wires/labels）；写后按本地更新快照算 fp（属性/标签新增项同步进本地状态；纯 flag 块 `fp=null`，由原子检查的**新鲜整页读回**给出）。
- `stage_atom_check`：一次新鲜整页读回 + netlist，`stateFp(st,ws,labs)` 复用；把写步 fp 作为 `EXPECTFP` 比对（`fpChanged`）——**页面被外部改动时 fp 不同 → 用新鲜快照重新校验，旧缓存不能假过**。**常规原子截图取消**（`png:null`）；保留 place 截图、**功能块完成截图（新增 block_drc shot）**、最终导出；**失败诊断截图**由 `stage_diag_shot`（只在本地检查失败后）生成。
- `openPage()` 快速路径：当前 project/page 已匹配且 `ready` → 直接返回（不再 openProject/openDocument 和固定 sleep）；慢路径原样保留。各阶段 `openPage()` 后的固定 sleep 去掉（正确性屏障 save / waitForAllDocsConsistent / 真实读回 保留）。
- **独立 label-only 任务合并**：同一功能块内的 label-only 原子合并成一个写入批 + 一次局部检查，每批 ≤ `atomItems`（默认 8）个标签；f407：40 → **37** 个原子（SWD 3→1=5 标签、PWR_IN 2→1=2 标签）；每个标签仍逐项读回/对账，失败定位到 `item` + `refPin`；两脚器件 side1→side2 顺序不动；续跑幂等 skip。
- `stage_atom_write/check` 的读调用数、`shot()` 次数、`sleep()` 字面量与 mock 对照见 `../19-…/deliverables/perf/perf-compare.md`。

**C. 执行策略（本轮起生效）：「单次 fresh + 每功能块最多一次局部修复」**

- `BoardRun.limits['maxRepairsPerBlock']=1`（`--max-repairs-per-block`）；本地检查失败 → 该块做 **1 次局部修复**（幂等重发该原子的写入 + 重查一次）；仍失败 → 诊断截图 + 1 次诊断 DRC → **停止**。
- 同一 out 目录 + 同 page + 同 planHash 已有失败的 fresh 记录时，再次 `--fresh --allow-clear` → `POLICY_STOP`（**0 invoke**）：不得整页删除重画 / 反复刷 PASS；只能离线修 plan 或换用户新授权的空白页。记录在 `run_policy.json`。
- **不得**并行多标签/多 AI 写同一页面（策略与文档明示）。
- `EXECUTOR_VERSION` bump 到 `3.2.0-rc3`；旧 `3.1.0-rc2` checkpoint 不复用（epoch mismatch → STATE_CONFLICT，0 invoke）。
- 交付分类：**成品 / 带问题完成 / 半成品** 分开计数；半成品保留但不算成品；`result.json` + `DELIVERY.md` 见交付目录。

> 真实 EDA A/B：**未授权、未执行**（仅离线 + FakeEda Mock）。真实执行只用用户另行授权的空白页；现有问题页只作负例、不修改。

## 0. 其他 AI 从这里开始（最短路径，rc2 统一流程）

```
用户需求
  → LLM 查资料、选型、写核心器件说明书（device_tool.py spec-init → 填 → spec-check；device-spec/1）
  → 工具验证真实 LCSC 料号（device_tool.py check-lcsc / plan_tool.py check-parts）
  → 工具读取符号几何（device_tool.py inspect / plan_tool.py inspect-devices）
  → prepare 生成 plan（plan_tool.py prepare：pins/bodies/pinRot + 自动批次 + 重算 hash）
  → 再次 spec-check 复核说明书（几何生成后的硬要求）
  → validate 全部通过（plan_tool.py validate）
  → 用户授权空白页（run_eda.py --fresh --allow-clear）
  → 执行器画原理图（原子任务 → 分层 DRC → 最终闸门）
  → PCB 沙盒读取外围归属与布局意图（plan_tool.py pcb-intent → pcb-intent/1）
```

```powershell
# 0) 环境：Python 3.11 + Pillow；立创EDA 专业版 + 一个活着的 lceda-pro 会话（只有 inspect/执行 才需要）
cd canonical

# 1) 拿一个最小可校验示例，先跑离线校验（不需要 EDA、不需要 LLM）
python run_offline.py --plan plan.example.json --out out_example

# 2) 电气意图 plan（parts+blocks+targetNetlist+nc+wires/labels/flags；pins/bodies/pinRot 先不填）
python plan_tool.py init --board myboard --out ..\myboard-plan.json

# 3) 器件 inspect：拿真实几何（只读库 API；库不足且用户授权时才用 scratch 空白页）
python plan_tool.py inspect-devices --plan ..\myboard-plan.json --out ..\geom.json
#    或：python device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out ..\geom.json

# 4) prepare：把几何写回 plan（按 x/y/rot 转换）+ 自动生成 place/route 批 + 重算 planHash
python plan_tool.py prepare --plan ..\myboard-plan.json --geometry ..\geom.json

# 5) 几何生成后的说明书复核（prepare 前的校验不能替代；有 issues 不得执行）
python device_tool.py spec-check --spec ..\device-spec.json --plan ..\myboard-plan.json

# 6) validate（有错会给出 字段路径 + code + 修法）
python plan_tool.py validate --plan ..\myboard-plan.json

# 7) 通过后，用户确认空白页与清页权限 → 真机执行（只在这一步需要 EDA 会话）
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard --fresh --allow-clear
#    之后重放同一 plan（不带 --fresh）只续跑；已完成阶段 0 次 EDA invoke
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard

# 7) 读结果：<out>/<board>/gate.json、perf.json、checkpoint.json、error.json、shots/05_final_export.png
```

**读什么**：`LLM_GUIDE.md`（怎么生成合法 plan + 器件几何入口）、`PROMPT.md`（通用提示词）、`plan.schema.json`、`plan.example.json`、`examples/minimal-atomic/`、`examples/device-geometry/`。
**旧样例（兼容入口，不是新电路必需）**：`python run_eda.py --board both --fresh --allow-clear`（f407/tps 样例 plan 在 `plans/`）。

## 1. 两个入口 + 一个工具

| 命令 | 作用 | 退出码 |
|---|---|---|
| `python run_offline.py --plan <plan.json> --out <dir>` | 校验任意 plan：schema/字段、几何、连通性仿真、planHash、atomic 覆盖 | 0 全过；1 有 FAIL |
| `python run_eda.py --plan <plan.json> --session <id> --out <dir> [--fresh --allow-clear] [--timeout s] [--only-final]` | 通用单 plan 执行：原子任务 → 分层 DRC → 最终闸门 | 0 drawing_pass；1 FAIL；2 EDA 不可用 |
| `python plan_tool.py init --board <n> --out <p> [--example]` | 生成模板 / 复制示例（`--example`） | 0 / 1 |
| `python plan_tool.py validate --plan <p> [--json]` | 校验并打印每条 issue：`CODE  字段路径  原因  fix: …` | 0 valid；1 issues |
| `python plan_tool.py hash --plan <p> [--write]` | 重算/写入 `meta.planHash` | 0 |
| `python device_tool.py inspect --ref R1 --lcsc C25804 --x .. --y .. --rot 0 [--out geom.json] [--session ..] [--allow-scratch --scratch-page <uuid>]` | 查器件几何（存在性/name/libraryUuid/footprint + rot0 本地 pins/body/pinRot + 按 x/y/rot 的 plan 坐标） | 0 OK；1 BLOCKED；2 EDA 不可用 |
| `python plan_tool.py inspect-devices --plan <plan.json> --out <geom.json>` | 对 plan 里所有 part 逐个 inspect | 同上 |
| `python plan_tool.py prepare --plan <p> --geometry <geom.json> [--out <p>]`（= `device_tool.py prepare`） | 把几何写回 plan（pins/bodies/pinRot）、自动 place/route 批、**重算 planHash**；BLOCKED 时拒绝合并 | 0 已合并；1 BLOCKED |
| `python device_tool.py check-lcsc --lcsc C25804 [--lcsc ...] [--out r.json]` / `plan_tool.py check-parts --plan <p>` | **真实 LCSC 料号预检**（只读库 API：存在？唯一？name/libraryUuid/footprint） | 0 OK；1 BLOCKED；2 EDA 不可用 |
| `python device_tool.py spec-init --plan <p> --out <spec.json>` | **核心器件说明书**模板（`device-spec/1`，LLM 按 datasheet 填） | 0 |
| `python device_tool.py spec-check --spec <spec.json> [--plan <p>]` | 校验说明书：必填字段/参数来源/引脚功能覆盖/`verified`/与 plan 的 lcsc+blocked 对账 | 0 有效（OK 或 BLOCKED）；1 INVALID |
| `python plan_tool.py pcb-intent --plan <p> [--out intent.json]` | **PCB 沙盒**读的「外围归属 + 布局意图」导出（`pcb-intent/1`） | 0 |
| `python tests/test_executor.py [--quick]` | 离线+mock 回归（不连 EDA） | 0 全过 |

- `--board {f407,tps,both}` 是**旧样例兼容入口**（用 `plans/` 里的样例）；新电路用 `--plan`，**不需要改 `config.json.boards`**。
- `--fresh` 单独**不会**清页：必须同时 `--allow-clear`（明确授权）。清页前还会校验「实际打开的项目/页 UUID == plan 的 `projectUuid`/`pageUuid`」，不符或读不到 → `STATE_CONFLICT`，不写不清。
- 不带 `--fresh`：只续跑；状态不明 → `STATE_CONFLICT`，不自动清空。
- `--out` 每个 run 一个目录（`<out>/<board>/`：`checkpoint.json`、`run.log`、`shots/`、`final_readback.json`、`gate.json`、`perf.json`、失败时 `error.json`/`diagnostic_*.json`）。不会覆盖 plan/canonical。
- 会话/CLI 路径：`--session` / `LCEDA_SESSION` / `config.json.sessionId`；`--cli` / `LCEDA_CLI` / `config.json.cli`（**发布包 config.json 里 cli/sessionId 为空**，必须由调用方提供）。

## 2. v3.1 的 4 个机制（对照任务书 P0-A）

### 2.1 器件连接原子任务（`lib/atomic.py`）

不再「全部 wires → 全部 flags → 全部 labels」。每个 route block 被确定性拆成**原子任务**（纯 plan 推导，无 LLM）：

| 原子类型 | 规则 | 例子（F407 / TPS） |
|---|---|---|
| `device2`（两脚器件） | 该器件两侧的必要连接（导线 + 该引脚上的标签 + 导线末端的地符号）合成**一个 stage**；先 side1 再 side2；两脚都写完才做**一次**回读/检查 → **一个检查点** | F407 C13：side1=w0（U1.12→C13.1），side2=w4+flag（C13.2→GND）；TPS C1：side1=w1（C1.1→VIN rail），side2=w6（C1.2→GND rail） |
| `ic-net`（多脚 IC 的功能组） | 该 IC 的引脚按**目标网络**分组（电源/地/接口组）；只含不落在两脚器件上的那些导线 | F407 `U1 3V3 组`（7 条 VDD 线）、`U1 GND 组`（5 条 VSS 线）；TPS `U1 VIN_12V 组`、`U1 EN 组` |
| `label-net` | 同一 net 的标签成对写（如 SWIO 的 U1.72 + J1.2） | F407 SWD `标签 SWIO`（2 个标签） |
| `rail` / `flag` | 不触引脚的干线导线按几何连通分组；孤立地符号单独成组 | F407 DECOUPLING `rail 0`（3V3 干线）、TPS `input GND rail` |

- **排序 = 依赖顺序**：`rail` → 带命名导线的原子（网络名提供者，如 TPS `w11 net=EN`）→ 标签原子 → 其余；同优先级按 plan 首次出现顺序。这样每个原子检查时，它要连的网名/干线已经存在。
- 两脚器件的「桥接线」（同时接两个两脚器件，如 F407 w17 R3.2→D1.1）**属于两个器件原子**（各自两侧都完整）；执行时幂等去重（已覆盖导线 skip）。
- 单次 invoke 图元上限 `batchLimits.atomItems = 8`；原子某侧超过 8 项时拆成**同一 stage 内的多个子步骤**（`/s0`、`/s1` 内的多个 chunk），不会在两侧之间插 DRC 或 LLM。
- **失败语义**：side1 写入失败（`fails` 非空）→ 立即 `ATOM_SIDE_FAILED`，**不写 side2**；超时 → 只读探测对账 → 幂等重发（见 §2.4）；全部侧写完后才做本地检查 → 通过才 `_record_stage`（**一个原子 = 一个检查点**）。
- 覆盖守恒：每个 wire/flag/label 至少属于一个原子（桥接线可属两个），原子内不重复；`tests` 有断言（F407 40 个原子 / TPS 22 个原子；`wires 65/33, flags 18/7, labels 12/0` 全覆盖）。

### 2.2 分层 DRC / lint（`lib/localcheck.py` + `run_eda.py`）

| 层 | 检查内容 | 全量 DRC？ |
|---|---|---|
| place 子批 | 只回读：位号/坐标/旋转 vs plan、引脚坐标 vs plan、**几何**（本体重叠 / 越界 `pageBounds` / 重复） | ❌ 不调用 DRC |
| 原子任务完成 | 本原子受影响引脚：EDA 网表 == targetNetlist；**局部连通性 + 意外短接**（对回读做几何 union-find 仿真，比较每个受影响引脚的仿真网络）；几何 lint（零长、重复段、不同网重叠、导线穿引脚、悬空端点） | ❌ 不调用 DRC |
| 功能块完成 `03_blockdrc_<block>` | 一次完整 DRC + lint + 本块受影响引脚全量网表 | ✅ **每块 1 次** |
| 整页完成 `05_final_read` | 全量网表 / DRC / lint / NC / 属性 / 文字 / 截图 / `getPngFile` 导出；**无白名单** | ✅ 1 次 |
| 异常诊断 | 原子本地检查失败 → 追加 **1 次**诊断 DRC（`diag:<stage>`），写 `diagnostic_<stage>.json`（含触发原因），然后失败停止 | 仅异常 |

**完整 DRC 调用次数**（无异常）：F407 = 11 块 + final = **12**（v3.0.0：54）；TPS = 7 块 + final = **8**（v3.0.0：25）。`perf.json.counters.fullDrcCalls / fullDrcTriggerStages` 记录。

**中间态精确限定**（`localcheck.classify_intermediate`）：块完成时只允许
- DRC `CHECKFLOATPIN` / `SHOWDANDLING` / `SHOWFLOATING`，且其 primitives 里的**位号必须属于尚未完成的 block**（属已完成 block → 失败）；
- DRC `ATTRMATCHCODE` 与 lint `TXT-SYM`：**仅当属性阶段尚未执行**（`attrs_done=False`）；
- 任何其它规则 / 已完成 block 的报错 / 计数对不上 → `DRC_LINT_FAIL` 立即失败。
块级检查与最终 gate **不使用** route-only 白名单；最终 DRC=0、lint=0 才过。

### 2.3 固定等待

- 去掉了逐对象 `sleep(40~150ms)` 循环：写入后只在 `save → waitForAllDocsConsistent` 之后统一回读（API 返回 + 文档一致性判断）。
- 仍保留的等待（有原因、有上限）：`openPage()` 的项目/文档就绪轮询（最多 14×1.5s + 12×0.4s，EDA 异步打开）；`waitForDocumentReady`；`shot()` 的 zoom 后 0.8s 渲染；`sleep(100~150ms)` 在 save 后给文档一致性的余量；超时恢复等待 `4s + 4s×no_progress`（有界，≤2 次无进展即停）。

### 2.4 超时恢复协议

`REQUEST_TIMEOUT`（`UNKNOWN_OR_STILL_RUNNING`）→ 等 4s/8s → 只读 `00_open` 探测 → 状态指纹 `fp` 变了（有进展）→ 重发同一幂等子步骤（已写项 skip）→ 最多 8 次“有进展的超时”；`fp` 连续 2 次不变 → `EDA_TIMEOUT_NO_PROGRESS`（`error.json`，退出 1）；**超时绝不记 done**；`partial` 记录实际 `fp` 供下次续跑。

### 2.5 perf.json（`04-调用次数与性能统计` 有 mock 样例）

```
counters: edaWriteInvokes / edaReadInvokes / totalInvokes
          fullDrcCalls / fullDrcTriggerStages[]
          atomicTaskCount / atomicTaskDone / checkpointCount
          closeOpenCount / timeoutCount / recoveryCount / skippedStages
          llmCallsDuringReplay   (= lib.llmguard.LlmGuard.count(); architecture guard, never called)
wall: totalWall / placeWall / routeWall / blockCheckWall / ncAttrWall / finalWall / clearWall
evidence: "mock/fake-eda" | "real-eda"    ← mock 秒数不得当真机数据用
```
`closeOpenCount`：完整 close→open 只发生在 `01_clear_finalize`、`05_final_read`（各 +1）；普通 place/原子/块级检查不关不开。

### 2.6 器件几何入口（rc2 新增：`device_tool.py` / `lib/devicegeom.py` / `lib/deviceprobe.py`）

**目标**：新器件（新电路）的引脚坐标、本体尺寸、引脚方向**由程序从器件库/授权 scratch 页获取**，LLM 不许猜。

| 步骤 | 命令 | 说明 |
|---|---|---|
| inspect | `device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out geom.json`<br>`plan_tool.py inspect-devices --plan plan.json --out geom.json` | 对每个 part 返回 `{ok, ref, lcsc, name, libraryUuid, footprint, symbol, local:{pins,body,pinRot}, plan:{pins,bodies,pinRot}, method:'lib'|'scratch'}` |
| 读库 API（优先） | `eda.lib_Device.getByLcscIds(lcsc, undefined, true)` → 唯一性；`dev.association.symbol.{uuid,libraryUuid}` → `eda.lib_Symbol.getGeometry(symbolUuid, libraryUuid)` → `bodyBBox` + `pins[{pinNumber,x,y,rotation,side}]` | **只读**，不碰任何页面。`allowMultiMatch=true`：多个匹配 → `DEVICE_NOT_UNIQUE`（不挑） |
| scratch 回退（仅授权） | `--allow-scratch --scratch-page <空白页 uuid>` | 打开该页 → `sch_SourcePrimitiveComponent.add` 放在 (1000,1000) rot0 → `getAllPinsByPrimitiveId` + `sch_Primitive.getPrimitivesBBox([id])` 回读 → `delete` → 重新打开确认 `parts==0`。**不碰正式原理图页**；非空白页 → `SCRATCH_PAGE_NOT_BLANK`；有残留 → `SCRATCH_CLEANUP_FAILED` |
| prepare | `plan_tool.py prepare --plan p.json --geometry geom.json` | 写 `pins`/`bodies`/`pinRot`（按 part 的 x/y/rot 转换）、自动 `batches.place`（按 block）/`batches.route`（按条目 `batch`）、重算 `meta.planHash`；BLOCKED/`LCSC_MISMATCH`/`GEOMETRY_MISSING_FOR_REF` → 拒绝合并（不写 plan） |

**几何数据模型（`local` = rotation 0 本地帧）**：`pins {pin: [dx,dy]}`（相对符号锚点）、`body [x0,y0,x1,y1]`（相对锚点）、`pinRot {pin: 0|90|180|270}`（朝外方向，0=+x、90=+y、180=-x、270=-y；来自库 `side`（LEFT→180/RIGHT→0/TOP→270/BOTTOM→90）或 `rotation`，都没有 → `PIN_DIRECTION_MISSING`，**不猜**）。
**转换（程序做）**：屏幕坐标 y 向下、顺时针：`rot 0:(dx,dy)`、`90:(-dy,dx)`、`180:(-dx,-dy)`、`270:(dy,-dx)`；`pin_abs=(x+rdx,y+rdy)`；`body` 旋转后取 min/max + (x,y)；`pinRot_abs=(pinRot_local+rot)%360`。
**BLOCKED 码**：`LCSC_MISSING`、`LCSC_NOT_FOUND`、`DEVICE_NOT_UNIQUE`、`GEOMETRY_INCOMPLETE`、`PIN_DIRECTION_MISSING`、`BODY_MISSING`、`SYMBOL_MISSING`、`LIB_GEOMETRY_UNAVAILABLE`、`SCRATCH_NOT_AUTHORISED`、`SCRATCH_PAGE_MISMATCH`、`SCRATCH_PAGE_NOT_BLANK`、`SCRATCH_CLEANUP_FAILED`、`SCRATCH_READ_FAILED`、`LCSC_MISMATCH`、`GEOMETRY_MISSING_FOR_REF`、`ROT_INVALID`。

### 2.7 rc2 另两项：真实料号预检 + 核心器件说明书 + PCB 沙盒意图

- **真实 LCSC 料号预检**：`device_tool.py check-lcsc` / `plan_tool.py check-parts`（只读库 API；`LCSC_FORMAT_INVALID` / `LCSC_NOT_FOUND` / `DEVICE_NOT_UNIQUE` / `LCSC_MISSING` → BLOCKED；多匹配不挑）。
- **核心器件说明书** `device-spec/1`（`device_spec.schema.json`、`device_spec.example.json`、`examples/device-spec/`）：`device_tool.py spec-init` 出模板 → LLM 按 datasheet 填 → `spec-check [--plan]`（`SPEC_*` 精确路径；`verified:false` 必须 `blocked[]`；spec blocked id 必须也在 `plan.blocked`）。
- **PCB 沙盒** `pcb-intent/1`（`PCB_SANDBOX_INTERFACE.md`、`examples/pcb-intent/`）：plan 可选 `layoutIntent`（`LAYOUT_INTENT_*` 校验）；`plan_tool.py pcb-intent` 导出 `groups[]`（外围归属：block/refs/role/placement/priority/notes）+ `parts[]`（block/nets/layout）+ `constraints[]` + `sourcePlanHash`。**只是意图，不是 PCB 布局**；本轮不做 PCB 自动布局。

## 3. 页面安全（P0-B）

`00_open` 只读返回 `identity = {projectUuid, pageUuid, pageName, schematicName}`（`eda.dmt_Project.getCurrentProjectInfo()` + `eda.dmt_Schematic.getCurrentSchematicPageInfo()`）。
写任何东西之前：`projectUuid` 与 `pageUuid` 必须与 plan 完全一致，否则 `STATE_CONFLICT`；identity 读不到 → `STATE_CONFLICT`（fail-closed）。
`--fresh` 无 `--allow-clear` → `CLEAR_NOT_ALLOWED`（**0 次 EDA invoke**，连 out 目录都不建）。
非 fresh 且 checkpoint 的 `planHash/executorVersion` 不匹配 → `STATE_CONFLICT`（不再自动清空）。无 checkpoint 的非 fresh → `STATE_CONFLICT`。

## 4. 错误码（`error.json` / `gate_summary.errorCodes`）

`PLAN_INVALID`、`STATE_CONFLICT`、`CLEAR_NOT_ALLOWED`、`CLI_USAGE`、`EDA_CLI_MISSING`、`EDA_UNAVAILABLE`（退出 2）、`EDA_TIMEOUT_NO_PROGRESS`、`ATOM_SIDE_FAILED`、`ATOM_CHECK_FAILED`、`NETLIST_DIFF`、`DRC_LINT_FAIL`、`PLACE_GEOMETRY_FAIL`、`EXECUTION_FAIL`、`SCREENSHOT_FAIL`。

## 5. 目录

```
run_offline.py  run_eda.py  plan_tool.py  device_tool.py  config.json  requirements.txt
device_spec.schema.json  device_spec.example.json  PCB_SANDBOX_INTERFACE.md
plan.schema.json  plan.example.json  LLM_GUIDE.md  PROMPT.md  README.md
plans/f407.json  plans/tps.json (+ .sha256)   inputs/ (TPS 计算/文档/手册)   checker/index.js
examples/{minimal-atomic,device-geometry,device-spec,pcb-intent}/   examples/minimal-atomic/plan.json + README.md
lib/{atomic,localcheck,plancheck,gate,offline,textaudit,jsgen,eda,llmguard,devicegeom,deviceprobe}.py
```
依赖：Python 3.11 + **Pillow**（`pip install -r requirements.txt`）；真机执行另需 lceda-pro 会话。核心脚本无网络、无 LLM SDK、无 API Key（`tests` 16a 静态扫描）。

## 6. 已知限制（摘要，详见 `../05-已知限制.md`）

- **新电路真实 EDA 未验证**；rc1 的全部通过项是离线 + FakeEda mock。
- 原子分组与排序完全由 plan 推导：若 plan 的导线/标签几何让某原子的网名来自**更晚**的原子（依赖顺序没被排序规则覆盖），本地检查会 `ATOM_CHECK_FAILED` 并给 `diagnostic_*.json` —— 这是 fail-closed 的设计（不会假通过），遇到时按 `LLM_GUIDE.md` 调整 plan（让命名导线/标签先出现，或把该连接并入同一 route block）。
- 多脚 IC 的功能组按「目标网络」分组，不识别“电源/去耦/接口”的语义（plan 里的 block 划分就是功能组）。
- 真实 EDA 的 `getPngFile`、DRC primitives 文本格式等只在 v3.0.0 的真机上验证过；v3.1 的解析路径（`readDrc` items、`readLint` findings refs）需真机复验。
- TPS 7 项选型 BLOCKED 保留；任意电路/任意模型泛化未验证。













## v3.27.3-rc27-geometry-hardgate — Codex 方案：统一几何硬 gate + 正交连续布线

> 基线 = v3.27.2-rc27-reviewfix（Kimi 复核修复版）。仅离线 / FakeEda Mock，**未真机验证**。
> 用户要求：不能有器件之间、器件/导线/文字/标签/引脚之间的重叠、边缘碰撞或距离过近；合法连接不能误报。

### 新增模块
- **`lib/geometry_engine.py`**：统一几何审计（硬 gate）。几何模型 = 矩形（body/keepout/pageBounds/label 文字框/flag 框）+ 线段（wire 折线、label 自动引线）+ 点（pin）。
  - 先用 union-find 按 offline.simulate 的接触规则把 wire / label / flag / pin 分电气组（只有单一网名且同组的接触才是合法同网接触；名字冲突组不再当合法）。
  - 硬错误：`BODY_EDGE_COLLISION`（gap=0 边缘接触/重叠）、`BODY_CLEARANCE`（gap < minBodyGap 默认 5）、`WIRE_BODY_COLLISION`、`WIRE_BODY_CLEARANCE`、`WIRE_PIN_COLLISION`、`WIRE_KEEPOUT_CLEARANCE`、`WIRE_OUT_OF_BOUNDS`、`WIRE_WIRE_COLLISION`（不同网端点接触/重叠/近距）、`TEXT_WIRE_CLEARANCE`、`TEXT_TEXT_OVERLAP`、`TEXT_BODY_OVERLAP`、`FLAG_BODY_COLLISION`、`FLAG_FLAG_COLLISION`。
  - 合法：同网 T 分支 / 引脚接点；不同网**正交 X 交叉**（无节点）→ 记 `notices`（`WIRE_CROSSING`，quality 计数），不是错误（原理图约定：不连通）。
  - 每个 issue 带 `objects`、`xy`、`nets`、`message`、`suggestion`；阈值可配：`minBodyGap`、`minWireClearance`、`minWireTextClearance`、`edgeMargin`、`textOverlapMin`；body 用网格桶空间索引。
- **`lib/clearance.py`**：更薄的几何距离库（`proper_crossing` 等），由 geometry_engine 使用。
- **`lib/autoroute.py`**：正交连续布线（opt-in）。
  - 输入 wire-less plan；按 targetNetlist 每个多 pin 网做树式布线（A* on 5-unit grid，转向惩罚、确定性），端点用 pin 外侧 connector，障碍 = body+clearance、keepout、所有 pin、剩余 label 引线/文字框、其它网导线；同网可 T 接。
  - 布线成功后删掉被布线网络的每 pin labels（它们由实际导线取代），重建 batches.route，写 meta.autoroute；失败 fail-closed：`ROUTE_FAILED` / `ROUTE_NO_PORT` / `ROUTE_CLEARANCE_FAILED` / `ROUTE_CONNECTIVITY_FAILED` / `ROUTE_VALIDATION_FAILED`。
  - 允许不同网导线**正交 X 交叉**（线过 node、直行、不拐弯、不在端点/connector），对应原理图的 no-junction crossover；同网导线自然连通。
  - `run_eda.py`: `--autoroute` / cfg.autoRoute（默认 OFF）；在 `prepare_effective_plan` 的紧凑布局**之后**运行（用最终 pin 位置）；保存 `autoroute-report.json`；FakeEda.plan 同步 effective plan（mock 才能写线）。
  - 实测（FakeEda，紧凑后的 DCDC）：39 根线、47 labels removed、0 validate issues、simulate 0 diff/0 conflict、geometry 0 error、62 处合法 X 交叉、~0.4 s（离线）。端到端 scattered DCDC → compact → autoroute → gate PASS（19 checks）。
- **`plancheck`**：geometry_engine 的每个 issue 变为 `GEOM_<CODE>` blocking issue（path `geometry`，fix 带 objects/xy/nets），不再只是 warning。
- **`gate.py`**：新增 `geometry_clearance_pass` check；**文字碰撞硬 gate**：`lint_zero` 不再放过纯文字 lint（原 v3.22 warning-only 撤销），`text_bbox_overlap_zero` 不再恒 True（真实 readback texts 重叠即 FAIL；readback 没有 texts 也 FAIL：无法证明零重叠）。acceptance 加 `GEOMETRY_PASS`；return 加 `geometryEngine`。
- **遗留夹具的真实碰撞修复**（不带 grandfather 例外）：f407 wire12 (NRST) 横向段 y=390→396（避开 SWCK 标签文字框）；tps flag6 + wire25 起点 x=870→880（原来与 flag5 重叠 20）。同步更新 plans/ f407/tps planHash、plans_v3_hashes.json、delivered readback fixtures（wire line / flag 坐标 / checkpoint planHash）。netlist / pin / 连通性未改。
- 行为语义变化（明确）：v3.22 "文字碰撞仅 warning" 被撤销（用户的新要求优先）；`test_v322b_collision_lenient.py` 的 T1 断言改为新语义；G12 gate.py hash 期望更新。

### 测试（离线 / FakeEda；全量见 logs/rc273/）
- 新 `tests/test_v3273_geometry_engine.py` 20 项（G1–G20）：body 重叠/边缘接触/间距不足、导线穿体、近引脚、端点接触、同网 T 合法、正交 X 合法(notice)、不同网重叠/近距、keepout、边界、文字压线/压器件、plancheck 的 GEOM_ 集成、gate geometry + 文字 hard gate。
- 新 `tests/test_v3273_autoroute.py` 13 项（A1–A13）：ROUTED、validate 0、simulate 0 diff/conflict、geometry 0 error + 62 notices、正交、确定性、ROUTE_NOT_NEEDED、opt-in、FakeEda 端到端 gate PASS。
- 全量 27 suite 全绿（旧 25 suite + 2 新）。

### 未做 / 未验证
- 真机 EDA 未验证（无活 session、无真实页面授权）：真实 555 / DCDC 前后对比、实际 EDA 渲染文字（designator/value/pin 文字是 EDA 库放的）都 NOT_RUN。
- 真实元件编号/参数文字的碰撞只能 final readback 后由 `text_bbox_overlap_zero` 硬挡；plan 阶段只能算 net-label 文字框。
- 线宽字段 plan 没有 → clearance 是纯几何单位（未做线宽感知）。
- 内层布局：沿用 reviewfix 的 block 内无线/无 flag 整理；未再写新优化器。
- 自动修复/自动重试未做（失败即 BLOCKED，报告在 geometry_engine/gate）。
- 未做 R-tree（用网格桶；规模大未测）。

## v3.27.2-rc27-reviewfix（RC27 稳定版前置修复 A–E，基于 rc27 非 FAST 基线）

> 基线 = **v3.27.0-rc27**（非 FAST；**不含** rc28 的 `--fast`）。本轮按 RC27 稳定版前置修复任务书 A–E 五项；
> 不要求写“核心器件说明书”/device-spec。仅离线 / FakeEda Mock，**未真机验证**。

### A. BOARD_REQUIRED（写前，0 写入）
- `jsgen.stage_open` 的同一个只读 `00_open` 返回 `boardCheck`（`dmt_Project.getCurrentProjectInfo()` 的 Board/PCB：Board 必须包含本页 `pageUuid` 且 `board.pcb` 有 uuid/name）；不新增 invoke。
- `BoardRun.run()` 在 page identity 校验后、clear/place 之前：不 ok → `BOARD_REQUIRED`（消息含“请先创建 PCB，并在原理图与 PCB 之间建立 Board 关联；未写入任何器件。”）；`reason=NO_BOARD/NO_PCB/PAGE_NOT_IN_BOARD`；读失败 `BOARD_PRECHECK_UNAVAILABLE`（fail-closed）。
- 证据：`board_precheck.json`、`error.json`、`result.json`（artifacts、boardPrecheck）、`perf.json`（edaWriteInvokes=0、totalInvokes=1）。写前失败不写 run_policy、不消耗 single-fresh；补好 Board 后同一 out/plan 可重试。

### B. 供电角色图 + LED 极性（`lib/elecaudit.py`）
- `build_role_graph(plan)`：`GROUND / SUPPLY / OPEN_DRAIN_SINK / SWITCH_NODE / UNKNOWN`，`evidence`、`resistances`、按内容签名缓存（`role_graph_stats()`）。`audit()` 结果多 `netRoles` / `roleGraph` / `unverified`。
- SUPPLY 直接供电轨名 + **只经普通两脚电阻 R<n> 传播**（C/D/Q/IC 不传播）；`VIN_5V→R5→CHGL`、`R6→STBL→D3.A`、`CHRG/STDBY` pinName→OPEN_DRAIN_SINK；去掉 R5→CHGL UNKNOWN、D2 UNVERIFIED（非硬编码）。
- LED A在SUPPLY & K∈{SINK,GROUND} → POLARITY_OK；A在SINK、K在SUPPLY → POLARITY_REVERSED；否则 POLARITY_UNVERIFIED（不猜）。即使 K=GND，A=UNKNOWN 也只能 UNVERIFIED；仅凭 pinName 推断开漏仅限本 RC 明确支持的 CHRG/STDBY，INT/IRQ/ALERT 等保持 UNKNOWN。
- `gate.py`：unverified 加入 `selection_blocked` 的 `ELEC_POLARITY_UNVERIFIED:<ref>` → gate PASS_WITH_BLOCKED → productStatus COMPLETE_WITH_BLOCKED；状态优先级 blocked 先于 warnings。`plancheck` 不再把 POLARITY_UNVERIFIED 当 issue（`stats.elecUnverified` 保留）；`plan_tool validate` 非阻塞打印。

### C. 入口文档
- 新增根 `START_HERE.md`（一句话示例/环境准备/Board 前置/fast 与 strict/输出证据/4 个 productStatus/4 个错误码/RC 边界；并写明不支持 `--fast`、默认 fast 即 checkMode=final+blockAtoms）。`README.md` 入口引用修正为包根；`PROMPT.md`、`LLM_GUIDE.md` 顶部注明 device-spec 可选 + Board 前置。

### D. 测试
- 最终全量：25 套件、542 PASS / 0 FAIL；其中 RC26 旧 483 项全部执行，新增及 reviewfix 反例共 59 项。
- `test_v327_board_supply.py` 29 项、`test_v327_block_compact.py` 20 项；RC9 的两项标签回归证据自包含在 `tests/fixtures/readback/rc9/`，不再跳过。
- 旧 555 测试 fixtures 自包含在 `tests/fixtures/supply/`。

### E. 功能块紧凑布局默认门禁（`lib/layout_compact.py`）
- `run_eda.prepare_effective_plan()` 默认改走 `layout_compact.prepare()`（不再因为 `plan.wires` 非空或 meta.autoplace PLACED 跳过；仅受信任执行配置 `cfg.autoPlace=False` 保留兼容出口；`meta.layoutMode='manual'` 不得绕过紧凑门禁）。
- 默认阈值：`maxLayoutEnvelopeRatio=0.75`、`maxBlockGap=120`、`maxNearGap=120`、`minBlockGap=16`、`minPartGap=12`、`grid=10`；不静默调大。
- `maxBlockGap` 语义：**每个 block 到最近其它 block 包络的 Chebyshev 间距的最大值**（不是两两所有 block 的最大距离，也不是器件总面积比）。
- 主芯片锚点：含 U<n>（引脚最多）的 block 优先；块顺序先按 block id / layoutIntent role / purpose 的关键词分类（输入→主功率/主控→反馈/控制→输出→指示），无关键词按 targetNetlist 共享网络的 BFS 跳数推导；仍无法确定 → BLOCK_COMPACT_FAILED（BLOCK_ORDER_UNKNOWN）。
- 放置：确定性有界网格搜索（每 block ≤30000、每 part ≤5000 candidates）；锚点就近优先，兼顾整体包络和流方向。`layoutIntent.parts[].near` 是逐器件/逐引脚硬门禁，跨块候选同样按实际几何检查，不再只是软评分。
- 无线且无旗标时先围绕块锚点做**块内器件平移**，再做整块刚体平移；带线或有旗标时只允许可证明安全的整块刚体移动。所有块内和块间位移均记录；不缩放、不改旋转/位号/网表。已满足全部阈值（含 near）的 plan 不移动、不改 hash。
- `plan.wires` 非空也整理；块内有导线一起刚体移动。跨块导线返回 `CROSS_BLOCK_WIRE`；其它归属问题 `BLOCK_COMPACT_FAILED`；压缩后仍超阈值 `MAX_LAYOUT_SPREAD`（写前 fail closed，不照样出图）。
- 运行后 `<out>/<board>/layout-quality.json`（也同步到 autoplace-report.json）：blocks、envelopeRatio、maxBlockGap、nearIntents/nearIntentViolations、before/after、internalCompaction、blockShifts、crossBlockWires 和 checks。成功紧凑时 meta.autoplace.status=PLACED + mode=block-compact。
- 最旧 `autoplace.autoplace()` 行为保持（老 W5 等测试仍是 wires→BLOCKED）；`layout_compact` 是默认新入口，块刚体仍不可行时才用原 shelf autoplace 作最后兜底（且必须同样过质量阈值）。

## v3.27.0（rc27）— 网名规范检查（P4b）

- `plancheck.netname_issues(plan)`（**非阻塞 warnings**，进 `stats.netnameWarnings` / `netnameWarningDetail`；`plan_tool validate` 打印 `NETNAME WARNINGS (n, non-blocking): …`）：
  * `NETNAME_SINGLETON`：某网名全板只接 1 个脚（如 `PGND` 只接 `Q1.6`）→ 提示可能是笔误/多余，建议用标准网名；
  * `NETNAME_SIMILAR`：同板出现多个地类网名（`GND`/`PGND`/`AGND`/`DGND`/`SGND`…）→ 提示合并成 `GND`（除非有磁珠/0Ω/net-tie 的隔离意图）；
  * `NETNAME_LONG`：网名 >10 字符 → 文字框更宽、碰撞风险更大，建议缩短（如 `VIN_5V`→`VIN5`）。
- `elecaudit.GROUND_PINS` 扩：加 `VEE / GNDA / GNDD / SGND / 0V`（地类别名 pinName 不在接地网 → `GROUND_PIN_NOT_GROUND`）。
- `textmodel` 的碰撞 fix 提示写明 “shorten the net name (shorter text = narrower box)”。
- 注：这些是**提示型**检查（你反馈里是“提示/建议”），不拦 validate（boost fixture 0 warnings；`plan.example.json` 的 `SIG` 单脚网络会给出 1 条 NETNAME_SINGLETON）。要改成 BLOCKED 说一声。
- 新测试 `tests/test_v327_netname.py`（10 项）。回归 **398 PASS / 0 FAIL**。仍未真机验证。

## v3.26.0（rc26）— 回退修复：补桩不要带网名（ONENETNAME×7 致命）

- 问题：rc24 的 `_label_stub_repair()` 给缺失 label 补的 30 长导线**也带网名**；同一网络本来已有 addNetLabel 的网名 → EDA 报 `ONENETNAME`（一网多名）×7 → 分类器 UNKNOWN → FATAL。修一个 bug 引入更严重 bug。
- 选项 A（已采用，最小改动）：
  * `stage_label_stub`：当 `stub.net` 为 None → `eda.sch_PrimitiveWire.create([x1,y1,x2,y2])`（**纯导线，不带 net**）；只有 net 非空才传第二参数；
  * `_label_stub_repair`：`stubs.append({... "net": None ... "planNet": lab["net"]})` —— 只补一根从引脚到锚点的裸导线，不引入第二个网名；
  * `labels_match_plan` 口径：接受 stub 锚点——final gate 传 `shots["label_repairs"]`（来自 `self.ck["labelRepairs"]`，每条 {net,ref,pin,x,y}）；候选锚点命中 + 该 label 有对应 stub 记录 → 记为 `stubMatched`（detail 显示 `stubMatched=N`）；
  * stub 长度仍是 30（与原 addNetLabel 引线总长口径一致，wire_total_length_match 不变）。
- 测试 `tests/test_v326_stub_noname.py`（6 项）：删一个回读 label → labels_match_plan FAIL；带 stub 锚点记录 → PASS（stubMatched=1）；错 record 不通过；jsgen net=None 走无网名分支；run_eda 源码检查；版本。
- 回归 **388 PASS / 0 FAIL**。仍未真机验证（会话已清理）。

### 未做（本轮只做了回退修复）
- 预放置“标签文字框级”避让三层（器件内部标签自查 / 引线错开 / 全局文字框两两）：未实现。注：当前 `textmodel` 文字框高 5.1、BT1 两脚锚点差 10 → 按现有框模型查不出重叠；要抓 BT1 这类需要先有该符号的真实文字框高度（readback 标定），否则只能靠启发式阈值，容易误伤 U1 相邻引脚。

## v3.25.0（rc25）— 位号规范 `DESIGNATOR_NONSTANDARD` + 一键重命名

- `plancheck.designator_problem(ref)`：`^[A-Za-z]+[0-9]+$` 且前缀属于 `STANDARD_DESIGNATOR_PREFIXES`（BT/TP/LED/SW/FB/RN/RP/RV/VR/R/C/D/U/Q/J/F/L/X/Y/K/S/M）→ 否则 `DESIGNATOR_NONSTANDARD`；
  - 拒绝：`RA`、`RB`、`Rb`、`RST`、`Rf`（无数字后缀或自创前缀）、`R`（无数字）、`R1A`（尾随字母）→ validate 报错、**plan BLOCKED**（run_eda 预检 PLAN_INVALID，0 写入）；
  - 接受：`R1`、`C3`、`BT1`、`TP2`、`U1`、`Q1`、`J1`、`F1`、`L1`、`D2`、`LED1`、`SW1` …；
- `plan_tool.py rename-designators --plan p.json [--out p2.json] [--report r.json]`：对非标准位号一键重命名——前缀取标准前缀（RA→R、RB→R、RST→R、Rf→R），编号取该前缀现有最大号+1（R1..R7 存在时 RA→R8、RB→R9）；无匹配前缀回退 `U`；
  同步更新：`parts[].ref`、`labels[].ref`、`nc`（ref.pin）、`pins`/`bodies`/`pinNames` 键、`pinRot` 键、`targetNetlist` 键、`blocks[].refs`、`batches.place[].refs`；重算 planHash 并重新 validate；无需改名 → `NOTHING_TO_RENAME`（exit 0）。
- 测试夹具同步：Boost fixture 的 `D_TVS_IN/D_TVS_OUT/C_IN1/C_IN2/C_IN3/C_OUT1..4/R_FB1/R_FB2` 已用本工具改为 `D2/D3/C1/C2/C3/C4/C5/C6/C7/R3/R4`（validate 0 issue）。
- 新测试 `tests/test_v325_designator.py`（10 项）：标准/非标准位号判定、带 RA/RB 的 plan 被 `DESIGNATOR_NONSTANDARD` 拦、rename 映射 RA→R8/RB→R9、CLI 端到端（targetNetlist/labels/pins/bodies/pinRot/pinNames/nc/blocks/batches 全同步、hash 重算、计数不变、no-op）。
- 回归 **382 PASS / 0 FAIL**。仍未真机验证。

## v3.24.0（rc24）— rc23 真机反馈（555 板）三条修复

### #1 `labels_match_plan`：final 回读缺 label → 自动补导线桩
- `_missing_labels(rb)`：按 `anchor_model` 候选锚点逐个核 plan label，回读里找不到 → 记为 missing。
- `_label_stub_repair(missing)`：对每个缺的 label，从引脚沿 pinRot 方向画一根 **30 长、带该 net 名的导线桩**（`stage_label_stub`：`eda.sch_PrimitiveWire.create([x1,y1,x2,y2], net)`，save + wait）。
- `_final_gate`：gate 没过且存在 missing labels、且还没修过 → 记 `_label_repair_done` → 调 repair → **再跑一次 final read + gate**（只一次，`05_label_repair` 记进 checkpoint）。修完仍不过 → 如实 FAIL，不再循环。
- 如果其实不是 label 缺失导致 —— 不会触发。

### #2 `drc_zero` 降级条件：只看电气检查
- 旧：`all(c["ok"] for c in checks if c["name"] != "drc_zero")` → 任一非电气项（label 锚点、截图）失败就不降级。
- 新：`_electrical_ok = netlist_diff_zero && nc_list_matches_plan && (electrical_review_pass if present)`；`_warn_only && _electrical_ok` → `drc_zero` check **downgraded=True / ok=True**（detail 写明），gate 仍按其余 checks 定状态。其它非电气失败时 → 整体 FAIL，但 `drc_zero` 不再背锅；全过时 → PASS_WITH_WARNINGS。

### #3 `batch_screenshots_exist`：fast 模式非阻塞
- `run_eda._final_gate` 在 `checkMode=final` 时给 shots 加 `fast_no_block_shots=True`；gate 里该项 → `ok=True`（detail 标 “fast mode: block screenshots not expected -> non-blocking”）。

### 验证
- 新测试 `tests/test_v324_gatefix.py`（9 项）：风格 DRC + 非电气失败仍降级 drc_zero / 整体仍 FAIL / 全过→PASS_WITH_WARNINGS / netlist 失败不降级 / fast 截图非阻塞 / missing-label 检测（rc9 47 标签 0 漏；删 1 个→检出该 GND@J1.A1B12）/ stub JS / repair 调用链存在。
- 回归 **372 PASS / 0 FAIL**。仍未真机验证（giả定会话已被清理）。

## v3.23.0（rc23）— 预碰撞把导线长度算进去

- `lib/textmodel.py::wire_issues(plan)`：对**每条导线（整段长度）**检查它与预测的 net-label 文字框、器件本体是否相交 → `WIRE_TEXT_OVERLAP` / `WIRE_BODY_OVERLAP`（导线两端都在同一器件引脚上时视为合法连接，不报）。
- `plancheck.validate_plan` 把它们计入 `stats.wireCollisionWarnings`（**非阻塞**，用户已定“碰撞可不处理”）；`plan_tool validate` 有则打印一行 `WIRE COLLISION WARNINGS (n, non-blocking)`。
- `autoplace.footprint(plan, ref)` 现在把**挂在该器件引脚上的导线**（bbox 全程）计入占位 → gap/间距计算把导线长度算进去。
- `autoplace(..., move_wires=True)`：可以带着“只属于一个器件”的引脚导线一起平移（wire 端点随引脚同步移动）；若一条导线同时碰两个器件的引脚 → `WIRE_BRIDGES_MULTIPLE_PARTS` BLOCKED。默认 `move_wires=False` 仍是 WIRES_PRESENT BLOCKED（不静默移线）。
- 新测试 `tests/test_v323_wire_length.py`（6 项）。回归 **363 PASS / 0 FAIL**。
- 仍未真机验证。

## v3.22.0（rc22）— 默认快跑：不查原子、全部跑完再查 DRC、空隙 ×1.2、文字碰撞忽略

按用户决定（“不需要碰撞修复 / 不需要原子检查 / 全部跑完再检查 / DRC 一定要全过”）：
- `batchLimits.checkMode` 默认 **`final`**：**不做 atom-check**，也不再有 block DRC 阶段；所有 place→nc→attr→atoms 写完后，只在 `05_final_read` 做一次 readback：DRC / lint / netlist / labels / texts / gate 全量。（`checkMode: "atom"` = 旧的每原子检查 + block DRC；`"block"` = 仅 block DRC。）
- `batchLimits.blockAtoms` 默认 **true**：每功能块 1 个 block-batch 原子。
- 预检空隙 ×1.2：`autoplace` 默认 `gap 30→36`、`margin 12→14.4`（plan_tool autoplace / prepare_effective_plan / config 同步；Boost 19 器件仍 PLACED、validate 0 issue）。
- **文字碰撞不再阻塞**：只含文本类规则（LBL-LBL / LBL-ATTR / ATTR-PIN / LBL-PIN / ATTR-ATTR …）的 lint → `lint_zero` 不失败，记入 `textCollisionWarnings`；回读文字重叠审计 `text_bbox_overlap_zero` → 列表记入 `textOverlapWarnings`，不阻塞。**DRC 没放宽**：`drc_zero` / `drc_classified` / elecaudit 保持原样，非文本 lint（如 NET-OPEN）仍失败。
- 实测（FakeEda f407 mock，默认配置）：**invokes 132 → 42**；**fullDrcCalls 12 → 1**；atoms 37 → 11；gate 仍 PASS（18 项 checks 全绿：netlist_diff_zero / drc_zero / lint_zero / labels_match_plan / nc / text / wires / screenshots…）。
- 新测试 `tests/test_v322_final_mode.py`（7）与 `tests/test_v322b_collision_lenient.py`（4）。旧的行为类测试（executor/v32/v33/v34/v36/v320）显式 pin `checkMode=atom` + `blockAtoms=false` 以保持其原断言含义。
- **仍未真机验证**（会话已清理）。

## v3.21.0（rc21）— attr 归一化前置到首个 block DRC 之前 + 预览标签文字修正

### 1) attr 顺序（field feedback 最高优先）
- 旧顺序 `place → atoms → block DRC → attr`：库默认的 Value 长字符串（如 `贴片电阻_0603_100K_±1%_1/10W`）只有 attr 阶段后才变成 `100k` → block DRC 按长文字报 `LBL-ATTR` / `ATTR-PIN` → 只能放完再挪。
- 新顺序：`place → nc → attr → [atoms + block DRC] → final`；`batchLimits.attrBeforeBlockDrc` 默认 **true**（false 可回旧序）。
- block DRC 的中间态分类器现在用 `attrs_done = 已有 04_attr_* 完成`：若 attr 已跑而 `ATTRMATCHCODE` 仍出现 → 属于 `DRC_ATTRMATCHCODE_AFTER_ATTR`（FAIL，不再被当成允许中间态掩盖）。
- 新测试 `tests/test_v321_attr_order.py`（6 项）：默认顺序 attr 在首个 atom/block DRC 之前；nc 仍在 attr 之前；opt-out 恢复旧序；分类器 attrs_done 语义。

### 2) 预览里“预放置时已经碰到但没报错”
- **原因一**：预览给每个标签画的是 `net [ref.pin]` 注释（比真实 net 文字长很多）→ 看上去互相压，实际 EDA 只画 net 名。已改为**只在真实文字框内画 net 名**。
- **原因二**：预览的标签引线一直用 `frame.label_lead` 默认 **30**（rc9 实测 rot0 只有 +10）→ rot0 的预览锚点/文字框偏 20。已改用 `textmodel.label_anchor`（per-rot 实测 lead）。
- **原因三（仍是缺口）**：`text_issues` 只建模 **net-label 文字**（label↔label、label↔body、label↔keepout、label↔pageBounds、lead 穿自身 body）；**位号/Value（attr）文字、引脚名/号文字没有建模** → `LBL-ATTR` / `ATTR-PIN` 这类碰撞离线 validate 报不出来（只能靠真机 DRC / readback 的 `text_bbox_overlap_zero`）。

### 3) 其它
- README 顶部状态/变更表已更新到 rc21（rc19/rc20 行补上）。

## v3.20.0（rc20）— 效率：FAST 模式 `blockAtoms`（每功能块 1 个原子，不再一器件一原子）

**证据（rc9 真机 run.log / checkpoint）**：19 atoms = 2 个标签批（12.1s / 12.3s）+ **16 个 device2 原子**（各 8.9–12.1s，每个 2 次写 invoke ≈4s + 1 次 check）。合计 atom-write 160s + atom-local 187s；attr 336s（rc18 已修）；place 45s；block-drc 26s；总 785s。

**改法**：`batchLimits.blockAtoms=true`（或 CLI `--block-atoms`）→ `atomic.build_block_atoms(..., block_atoms=True)` 把同一功能块的全部原子（标签批 + 2 脚器件 sides + 走线）**折成 1 个 `block-batch` 原子**：1 次写 invoke（该块全部 items）+ 1 次 local check，block DRC / final DRC 数量不变。
- Boost 19 器件 47 标签：legacy **19 atoms → FAST 6 atoms**（每块 1 个；OUT 块本来就 1 项）。
- f407 FakeEda Mock：**invokes 132 → 64（-51%）**，gate 结果、18 项 checks、12 次 full DRC 完全一致（PASS）。
- 默认 **opt-in**（`blockAtoms:false`）：legacy 回归（37 atoms 等断言）仍全过；建议真机跑加 `--block-atoms`（或 config `batchLimits.blockAtoms:true`）。
- 未改：local_check 仍跑 netlist/连通性仿真/几何；块 DRC 6 次 + final 1 次不变——没有删检查。
- 新测试 `tests/test_v320_block_atoms.py`（8 项）：19→6 atoms、items 全等、f407 132→64 invokes、gate 同 checks、默认 opt-in/CLI。
- 回归：**339 PASS / 0 FAIL**（v32 89/ v33 43/ v34 18/ v36 17/ v37 6/ v313 8/ v315 6/ v316 12/ v317 4/ v318 8/ v3161 10/ v320 8/ executor 110）。
- 仍未真机验证（会话已清理）；rc18 attr + rc20 block-atoms 的实测收益要下次真机 `perf.json` / `attr-timing` 日志确认。

## v3.19.0（rc19）— 合并 kimi v3.16.1-rc16-layoutfix 的布局硬门禁（基于我的 rc18）

来源：`deliverables/rc16-layoutfix/lceda-ai-schematic-kit-v3.16.1-rc16-layoutfix.zip`（基于我 3.16.0-rc16，缺 rc17/rc18）。已把它的布局加固合入 rc18→rc19，**rc19 是两边的超集**：

- `lib/autoplace.py`：`max_row_width=900.0` 每行限宽、超宽自动换行；装不下 → `errorCode=PAGE_CAPACITY_EXCEEDED`（不再只给 NO_ROOM_FOR）；成功后写 `meta.autoplace`（schema/status/gap/margin/grid/maxRowWidth/regions）；
- RC16 历史：`run_eda.py` 首次加入写前 `prepare_effective_plan()` 与容量门禁；当时的 manual 退出和“已有 wires 不动”是旧行为。本轮保留受信任配置 `cfg.autoPlace=false` 的兼容出口，但 `meta.layoutMode="manual"` 不再绕过门禁，带线 plan 也必须安全整理或失败关闭。
- `plan_tool.py autoplace --max-row-width`（默认 900）；
- 新测试 `tests/test_v3161_layout_preflight.py`（kimi 的 10 项，原样合入，全 PASS）：窄限宽多行、行宽 ≤ 上限、容量失败关闭、绕过 autoplace 的 plan 在执行器入口被修、手工模式 opt-out、已有导线保护、右下角 keepout 保持；
- **保留我的 rc17/rc18**（kimi 的 fork 没有这些）：默认 validate 也校验 measurement↔keepout 一致（rc17）、preview 标题栏右下角（rc17）、attr 阶段去 N+1 + timing（rc18）。
- 我的 rc16 elecaudit/acceptance 仍在（kimi fork 同样有）。
- 全部回归：v32 89 / v33 43 / v34 18 / v36 17 / v37 6 / v313 8 / v315 6 / v316 12 / v317 4 / v318 8 / v3161 10 / executor 110 = **331 PASS / 0 FAIL**。
- **仍未真机验证**（会话已被清理）：本轮全部是离线/Mock。

## v3.18.0（rc18）— attr 阶段性能：去掉 N+1 的 per-part getAll，加 timing（field review）

- **证据**：rc9 真机 `run.log`：`04_attr_00 changed=0 skipped=8 → 148.1s`；`04_attr_01 changed=14 → 179.7s`；`04_attr_02 changed=5 → 8.0s`；合计 336s。外部反馈 rc14 每 chunk 168–182s、13 分钟后会话假死。
- 旧 `stage_attr`：每个 ref 两轮 `sch_PrimitiveAttribute.getAll(c.id)`（8 refs = 16 次调用）+ 无条件 `sch_Document.save()` + `waitForAllDocsConsistent()`（哪怕 changed=0）。
- 新 `stage_attr`：
  * **整页 `sch_PrimitiveAttribute.getAll()` 1 次**（读）→ 按 `parentPrimitiveId` 前缀归属到 part（同 stage_nc 的做法）；验证同样只再读 1 次整页；
  * 只有 `if(!at6.length)` 分组没命中该 ref 时才回退 per-part `getAll(c.id)`（兼容旧返回形状）；
  * `changed==0` → **不 save、不 waitForAllDocsConsistent**（记录 `skippedSave:true`）；
  * sleeps 缩短（150/150/100/8 → 80/60/100/4）；
  * 返回并写日志 `timing {readAll, mod, save, wait, verify, fp, total}`，下次变慢可直接定位是哪一步；
  * 仍幂等：重跑同一 attr chunk 时，已归一的 ref 会被 skip（迟到超时后的只读复核也走同一段）。
- 新测试 `tests/test_v318_attr_perf.py`（8 项）：整页 getAll 两次（读+验）、per-part 仅兜底、changed>0 才 save/wait、timing 字段、sleep ≤100ms、旧双轮 per-ref 读取已删。
- **未验证**：真机 EDA 会话已 `SESSION_NOT_FOUND`（被清理），本轮优化**没有真机计时**；预期把每 chunk 的 2×N 次属性读取压到 2 次整页读取 + 0 次 save（no-op chunk）。

## v3.16.0（rc16）— 电气语义审核 `elecaudit` + 验收状态拆分（field review 反馈）

- 新增 `lib/elecaudit.py`：用 **pinName**（来自 device geometry，`plan.pinNames`）做电气审核：
  - `POSSIBLE_DEVICE_SHORT`：任一两脚器件（LED/二极管/电阻/保险丝/电感/电容）两脚在同一网络；
  - `POLARITY_REVERSED`：LED/二极管/整流管/TVS-Zener 按 pinName A/K 与网络角色（GND/SW/rail）判方向；
  - `GROUND_PIN_NOT_GROUND`、`NC_PIN_CONNECTED`（pinName NC 未标 NC / 非 NC 被标 NC 记 note）、`ENABLE_TIED_OFF`、`SUPPLY_PIN_ON_GROUND`；
  - `TEMP_DISABLED` 只作 note（TEMP 接地=关闭温度检测，必须写明）；无 pinNames → `BLOCKED_NO_PIN_NAMES`（不能声称电气审核通过）。
- `plan_tool.py attach-pin-names --plan p --geom geom.json [--out p2]`：把 pinName 写进 plan.pinNames 并跑 elecaudit；`plancheck.validate_plan` 在 plan 带 pinNames 时自动执行（错误 → 校验失败）。
- `gate.evaluate` 增加 `acceptance`：`{DRAWING_PASS, NETLIST_PASS, ELECTRICAL_REVIEW_PASS, VISUAL_PASS, ELECTRICAL_REVIEW_STATUS}`；有 pinNames 时增加 `electrical_review_pass` 检查；无 pinNames 时记 `BLOCKED_NO_PIN_NAMES`（不算通过）。
- **实测抓出的真 bug**：rc9 的 19 器件 Boost plan 里 `D1`（SS34）**接反**：pinName `1=K(阴极)` 接了 SW、`2=A(阳极)` 接了 VOUT（boost 整流管应为 A→SW、K→VOUT）。rc9 `netlist_diff_zero` 通过是因为网表与错误意图一致。修正版 plan：`D1.1→VOUT, D1.2→SW`（已改 `tests/fixtures/frame/boost-plan-rc16-corrected.json`，elecaudit PASS、validate 0 issue）；**rc9 真机页面未重画**。证据 `USB5V_TO_12V_BOOST_RC9_TEST/elecaudit-report-rc16.json`。
- 新测试 `tests/test_v316_elecaudit.py`（12 项）。仍未做：`move_group` 原子移动、隐藏文本（visible=false/@Project Name）过滤、rot90/270、位号/Value 文字预检、attr 批处理、截图预检、DeviceInspectorCompat、写回失败分级/局部恢复。

## v3.15.0（rc15）— Y 轴方向修正 + 标题栏测量 fail-closed（DSF 评审第 1/2 条）

- **实测证据**：rc9 真机导出图 `USB5V_TO_12V_BOOST_RC9_TEST/out/.../shots/05_final_export.png` 显示 plan 中 y=35..310（“y 向下”假设的顶部）的器件实际落在页面**底部**并压进标题栏 → EDA 原理图 API 的 **y 轴向上**（原点左下）。
- `frame_tool.measure_to_logical`：y 轴翻转 `y_api = sheet_y1 − (py − outer_y0)·h/H`；测量出的标题栏（API 坐标）为 **`[459.8, 0.0, 1170.0, 190.4]`**（旧 rc9 的 `[459.8,634.6,1170,825]` 是 y-down 像素坐标，不能直接当 keepout）。`pageBounds` 仍 `[20,20,1150,805]`。
- `frame_tool.measure_from_png` 重写：不再用 A4 调出来的固定相对阈值；在下半区找“**右对齐到右边框**的最长红色水平线”作标题栏顶边 + 验证左侧竖边 ≥70% 覆盖；并做**合理性校验**（宽≥20%W、高≥5%H、面积≥2%页面积）→ 不满足返回 `ok=False` + `TITLE_BLOCK_IMPLAUSIBLE` → `FRAME_GEOMETRY_UNVERIFIED`（**绝不 VERIFIED**）。避免 A2 上误测成 `[2327,1641,2338,1652]` 那种碎片还报 VERIFIED。
- `autoplace` 区域按 y-up 重算：`above`（标题栏顶边之上，全宽）+ `left`（标题栏左侧）；重排后 19 器件 y 210..465，全部在 keepout 之上。
- **验证**：把 rc9 的 plan（旧 y-down 坐标）套上修正后的实测 keepout → `validate` 报 **28 issues**（BODY_KEEPOUT / PIN_KEEPOUT / LABEL_KEEPOUT / TEXT_KEEPOUT）→ 说明该 bug 现在会在写入前被拦。新测试 `tests/test_v315_yaxis_frame.py`（6 项，含“薄片标题栏 → IMPLAUSIBLE”fail-closed）。
- **仍未修**（DSF 评审其余条目）：devicegeom 仍 `side` 优先于 `rotation`；rot90/270 锚点未实测；位号/Value 文字未建模（无预检）；attr 阶段批量/续跑对账；截图能力预检与 getPngFile fallback；autoplace 仍 shelf 横排（非功能分区可读布局）；`DeviceInspectorCompat`、写回失败分级/局部恢复、`00-failure-baseline/`。

## v3.14.0（rc14）— rc13 的变更记录 + 测试补齐（文档不再缺）

- rc13 改动补记：DRC_COUNT_MISMATCH（total≠items）在
etlist_diff_zero 通过时归 WARNING（basis 写明“parsing discrepancy, not electrical; electrical completeness verified by netlist_diff_zero”），netlist 未过时仍 unknown；_final_gate 的 llshots = checkpoint shots ∪ shots/*.png 实际文件（解决 resume/合并后块截图 n=0）；atch_screenshots_exist 阈值仍 ≥3（未降级为 INFO）。
- 新增 	ests/test_v313_drcclass_shots.py（8 项）：style 规则→warning、count mismatch→warning（netlist ok）/unknown（netlist fail）、未识别规则→unknown、CHECKFLOATPIN→fatal、shots 接线、阈值未降、版本。
- 实测数据说明：rc9 inal_readback.json 的 47 个 label 经“最近 pin”归属检查 rot 分布 = {180:27, 0:20}，**没有 rot90/270 样本** → rot90/270 锚点仍无法补测（需授权 scratch 单 pin addNetLabel 实测）。
- EXECUTOR_VERSION = 3.14.0-rc14。

## v3.13.0（rc13）— DRC_COUNT_MISMATCH 与 shots 接线；**（本版当时漏了 README/测试，已由 v3.14.0-rc14 补齐）**

## v3.10.0（rc12）— DrcClassifier（FATAL / INTERMEDIATE_EXPECTED / WARNING / UNKNOWN）

- lib/drcclass.py：classify_final(plan, drc, netlist_ok, attrs_ok)。
  - ATTRMATCHCODE / SHOWDANDLING（EDA 风格/显示诊断）→ **仅当
etlist_diff_zero 已通过**才可归为 WARNING（逐条带 basis）；netlist 不一致 → FATAL。
  - CHECKFLOATPIN / SHOWFLOATING / OBJECTOUTSIDESHEET / 短路开路等 → FATAL。
  - 未识别规则 → UNKNOWN（默认失败，无白名单）。
- gate.evaluate：新增 drc_classified 检查 + warnings / drcClassification；只有 warning 时 → **PASS_WITH_WARNINGS（不是 drc_zero，也不是 COMPLETE）**；drc_zero 仍为 False。
un_eda._board_status 映射 → COMPLETE_WITH_WARNINGS。
- wire_total_length_match 的标签引线长度由 30×N 改为按 nchor_model.lead_for（同源修正）。
- EXECUTOR_VERSION = 3.10.0-rc12。

## v3.9.0（rc11）— 锚点模型“同源”：lead 全链统一 + rot0 文字框实测方向

- lib/anchor_model.py::lead_for(plan, rot)：plan meta.labelLeadByRot（如 {0:10,180:30}）→ 按方向取 lead；无此字段的旧 plan 回退 30（legacy）。
- 	extmodel（anchor/box/self-body）、rame.collect（标签引线）、offline.label_auto_wire 全部改走 lead_for（不再各自写死 30）。
- **rot0 标签文字框方向修正**：从 rc9 inal_readback.json 的 texts 实测 16 个 rot0 框 → 从锚点**向右** [ax, ay, ax+w, ay+h]（之前“对称假设向左”是错的）；置信度 measured-right-of-anchor。
- rc9 plan 加 labelLeadByRot={0:10,180:30} 后 validate：0 issue（text 0 / frame 0）；example/f407/tps 未变仍 0 issue。
- 回归：v32 89、v33 43、v34 18、v37 6、v36 17、executor 110 —— 全 PASS。
- EXECUTOR_VERSION = 3.9.0-rc11。
