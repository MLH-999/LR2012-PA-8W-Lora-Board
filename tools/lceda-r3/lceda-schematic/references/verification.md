# RC28 验证记录

Windows，Python 3.12.14。28 组脚本均正常退出，共计 592 项脚本内检查通过。包含旧版脚本的自检、兼容性和模拟用例，计数按各脚本末尾摘要。本记录不代表真实工程的 DRC 或硬件实测结果。

## 验证了什么

- 对 GPT-TPS 的 13 个符号用本机立创 CLI 只读查询。采用同一个测试图框，与示例缓存得到一致的默认 planHash。回放比对 39 个引脚、7 个网络，0 处交叉、13 处分支、0 段小于 10 个绘图单位的短线。
- DCDC 以 examples/dcdc-quality/input.json 为共同起点，默认兼容布线 62 处交叉。改用 grid.json 和 3 种策略得到 5 处，增加 --tune 得到 4 处。保留 54 条引脚映射和 7 个 NC 标记、布局约束与 FIXTURE_ONLY 限制。该样例不用于电气设计。
- 新增测试覆盖引脚方向、带偏移的坐标、去重与分支、跨线、禁用斜线、几何异常、文字失效、短缺线段、试间距、网表守恒和命令行执行。Node.js 在模拟接口中实际运行生成的导线脚本两次，检查重复执行、网名位置与非空页保护。
- 故意对调 DCDC 的 C7 与 D3 后，诊断给出 C7 距 J1 的实测间隔 185.047，限值 120。超限不交付该图。模拟中的图形依赖简化数据，未验证真实页面表现或低价模型成功率。

## 复现

在解压目录运行以下命令，使用新的目标目录。需要 Node.js 时请将它加入 PATH，否则写入脚本测试将跳过。

```powershell
python -X utf8 tests/test_rc28_clean.py
python -X utf8 canonical/clean.py demo --max-crossings 0 --out trial-tps
python -X utf8 canonical/clean.py route --plan examples/dcdc-quality/input.json --grid examples/dcdc-quality/grid.json --attempts 3 --tune --out trial-dcdc
```

## 各组摘要

| 测试脚本 | 通过项数 |
|---|---:|
| test_device_tool.py | 53 |
| test_executor.py | 111 |
| test_rc28_clean.py | 17 |
| test_rc2_flow.py | 41 |
| test_v313_drcclass_shots.py | 8 |
| test_v315_yaxis_frame.py | 6 |
| test_v3161_layout_preflight.py | 10 |
| test_v316_elecaudit.py | 12 |
| test_v317_preview_keepout.py | 4 |
| test_v318_attr_perf.py | 8 |
| test_v320_block_atoms.py | 8 |
| test_v321_attr_order.py | 7 |
| test_v322_final_mode.py | 7 |
| test_v322b_collision_lenient.py | 4 |
| test_v323_wire_length.py | 6 |
| test_v324_gatefix.py | 9 |
| test_v325_designator.py | 10 |
| test_v326_stub_noname.py | 6 |
| test_v3273_autoroute.py | 13 |
| test_v3273_geometry_engine.py | 20 |
| test_v327_block_compact.py | 20 |
| test_v327_board_supply.py | 29 |
| test_v327_netname.py | 10 |
| test_v32_frame_speed.py | 89 |
| test_v33_feedback.py | 43 |
| test_v34_net_dependency.py | 18 |
| test_v36_titleblock_gate.py | 17 |
| test_v37_autoplace.py | 6 |
