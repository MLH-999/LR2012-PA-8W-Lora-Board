# frame-gate-demo — 30 秒试一下 v3.2 的图框硬闸门 / fit-layout / 画图前预览

> 全部离线，不需要 EDA；plan 里带的是 TEST 图框夹具（fixtures/frame/frame-A4-test.json，evidenceLevel=TEST_FIXTURE，非真实页测量值）。
> 这些是「故意做坏」的示例：`bad-*` 用于看 validate 如何拦截、fit-layout 如何最小平移修好；`impossible-bodies.json` 用于看装不下时 BLOCKED。

在 `canonical/` 目录下运行：

```powershell
# 1) 看坏 plan 被哪些真实几何检查拦住
python plan_tool.py validate --plan ..\examples\frame-gate-demo\bad-titleblock.json
#    -> BODY_KEEPOUT / PIN_KEEPOUT / LABEL_KEEPOUT / FLAG_KEEPOUT ... (7 issues)

# 2) 最小整体平移修好它（只平移坐标，不动网表/旋转/相对位置；hash 重算）
python plan_tool.py fit-layout --plan ..\examples\frame-gate-demo\bad-titleblock.json --out ..\examples\frame-gate-demo\fitted-titleblock.json --report ..\examples\frame-gate-demo\fit-report-titleblock.json
#    -> shift: dx 0, dy -72 ; 然后 validate 应为 0 issues

# 3) 画图前预览（安全区 + 标题栏 keepout + 器件/引脚/导线/标签引线/GND flag + 碰撞红色高亮）
python plan_tool.py render --plan ..\examples\frame-gate-demo\fitted-titleblock.json --out ..\examples\frame-gate-demo\fitted-titleblock-preview.png --svg ..\examples\frame-gate-demo\fitted-titleblock-preview.svg
python plan_tool.py render --plan ..\examples\frame-gate-demo\bad-titleblock.json --out ..\examples\frame-gate-demo\bad-titleblock-preview.png --view content
#    -> 看 PNG：bad 有红色高亮；fitted 全部在 keepout 上方且 frame issues=0

# 4) 右侧越界（整体 +1500）：validate 报 *_OUT_OF_BOUNDS；fit 后 shift dx=-117, dy=0
python plan_tool.py fit-layout --plan ..\examples\frame-gate-demo\bad-shift-right.json --out ..\examples\frame-gate-demo\fitted-shift-right.json --report ..\examples\frame-gate-demo\fit-report-shift-right.json

# 5) 装不下（内容跨度 1665 > 安全区宽 1631）：fit-layout 必须 BLOCKED（exit 2），不缩放、不删器件
python plan_tool.py fit-layout --plan ..\examples\frame-gate-demo\impossible-bodies.json --out ..\examples\frame-gate-demo\should-not-exist.json
$LASTEXITCODE   # -> 2
```

## 它检查什么（真实几何，不是只查中心）

- `bodies` 矩形 vs `pageBounds` / `keepouts` → `BODY_OUT_OF_BOUNDS` / `BODY_KEEPOUT`
- `pins`（anchor + `pinRot`，30 长 × 半宽 6 的 pin 条）→ `PIN_OUT_OF_BOUNDS` / `PIN_KEEPOUT`
- `wires` 每段 → `WIRE_OUT_OF_BOUNDS` / `WIRE_KEEPOUT`
- `labels` 的 addNetLabel 30 长自动引线 → `LABEL_OUT_OF_BOUNDS` / `LABEL_KEEPOUT`
- `flags` 的 GND flag 框 `[x-10,y,x+10,y+19]` → `FLAG_OUT_OF_BOUNDS` / `FLAG_KEEPOUT`
- 契约：`PAGE_BOUNDS_MISSING` / `FRAME_NOT_VERIFIED` / `FRAME_EVIDENCE_MISSING|MISMATCH` / `KEEPOUTS_INVALID|UNVERIFIED`

## 别忘了

- 真实页面先用只读 `python frame_tool.py inspect --session <id> --out frame-evidence.json`。官方 API 拿不到标题栏矩形时会返回 `FRAME_GEOMETRY_UNVERIFIED` → BLOCKED（**不要**用 A4 模板猜）；这时 plan 不能过 validate。
- `run_eda.py` 在第一次 EDA invoke 之前会再 validate 一次：非法 plan → `PLAN_INVALID`，invoke 0 / write 0。
- 真实执行只在你另行授权的空白页；单次 fresh + 每功能块最多 1 次局部修复，失败即停，不整页重画。