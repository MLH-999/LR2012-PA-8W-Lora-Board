# compact-demo — block-aware compaction (offline, no EDA)

`scattered-example.json` = the minimal example with the SIG block (R1) thrown +300,+250 (over-scattered).
Run from `canonical/`:

```powershell
python plan_tool.py compact-layout --plan ..\examples\compact-demo\scattered-example.json --out ..\examples\compact-demo\compacted.json --report ..\examples\compact-demo\report.json --preview-prefix ..\examples\compact-demo\cmp
python plan_tool.py validate --plan ..\examples\compact-demo\compacted.json
python plan_tool.py render --plan ..\examples\compact-demo\compacted.json --out ..\examples\compact-demo\after.png --view content
```

- occupancy (parts envelope bbox / pageBounds area): **0.09598 -> 0.00867**; SIG block rigidly translated by (dx,dy)=(-190,-330); anchor block POWER stays (0,0).
- Only rigid **whole-block** translations: wires/flags/labels move with their block -> connectivity kept; no scaling, no part deletion.
- constraints: `--part-gap` (default 20), `--block-gap` (30), `--grid` (10), `--max-occupancy` (0.60), `--anchor BLOCK`; if they cannot be met -> **BLOCKED (exit 2)**.
- f407/tps have wires that touch pins of two blocks (e.g. decoupling caps wired to U1) -> compact-layout returns **BLOCKED (CROSS_BLOCK_WIRE)** instead of breaking wiring. Never force-compress.