# 原理图操作说明

命令均在解压后的 lceda-schematic 目录运行。所有 clean 子命令均为离线操作，不会写 EDA。多次试排用不同目录，避免误取旧图。

## 1　输入

[recipe.json](../examples/gpt-tps/recipe.json) 是完整例子。先写板名 board、准确的 schematicName、位号和立创 C 编号。board 为英文数字短名，可以包含下划线或连字符。器件还可带 block 表示所属功能。pitch 为列距和行距，默认 [90,100]，单位 10 mil，取 5 的正整数倍，不小于 20。

有了选型先生成待查询列表。真实 C 编号、实际网表和图框需对应当前设计。示例中的 C 编号和数值仅用于示例电路。

```powershell
python -X utf8 canonical/clean.py parts --recipe recipe.json --out lookups
$cli = (Get-Command lceda-pro).Source
& $cli session list | Out-String
```

把已核对的目标会话 ID 填入 $sid。在 EDA 打开目标原理图页。以下步骤读取器件库和本页图框，不需要清页。

```powershell
$sid = '填入当前会话ID'
python -X utf8 canonical/device_tool.py inspect --method lib --parts lookups/parts.json --out symbols.json --cli "$cli" --session "$sid" > inspect.log
if ($LASTEXITCODE -ne 0) { throw "查看 inspect.log" }
python -X utf8 canonical/frame_tool.py inspect --out page.json --png-out page.png --cli "$cli" --session "$sid"
```

核对 symbols.json 中每个 devices[位号].local 的 pins、pinRot、pinName、body 及料号。对照目标页 identity 和原理图名称。补齐 recipe 的 nets、rows。不能用预览猜几何或让模型编造测量凭证。库返回多义或缺脚时，解决料号映射后再继续。

## 2　离线候选

按 [电路核查说明](design-review.md) 先运行 `python -X utf8 canonical/clean.py check --recipe recipe.json --inspect symbols.json`，若有阻塞则先查原因并修正。

```powershell
python -X utf8 canonical/clean.py draw --recipe recipe.json --inspect symbols.json --frame page.json --out design-01 --tune
python -X utf8 canonical/plan_tool.py validate --plan design-01/plan.json --strict-frame
```

已有未布线计划可只写 rows、pitch、globalNets 等到 grid.json。保留目标网表和几何，直接走 route。仅做离线演练可运行下方 19 器件测试。此旧夹具某些 C 编号对应了不同标称值，元件名称和角色也有不匹配，仅验证几何和连通性。不能拿来采购或投板。

```powershell
python -X utf8 canonical/clean.py route --plan examples/dcdc-quality/input.json --grid examples/dcdc-quality/grid.json --attempts 3 --tune --out dcdc-01
```

- --tune 先保持行列、旋转和网络，尝试原间距、行距加 10、列距加 10、两者加 15、两者减 10。成功后 selected-input.json 可替换原 recipe 或 grid 直接复现。去掉 --tune 可固定间距。
- RC28.1 在每轮寻路前检查本体、引脚与图框、禁放区。全部等距候选都触发 LAYOUT_OUTSIDE_FRAME 时，自动按实测尺寸适配一次。--fit 直接执行这一步，优先于 --tune。两者都要求有 rows。回放 selected-input.json 时保留 axes，并去掉 --fit 和 --tune。axes 是从首列、首行起算的两组递增偏移，覆盖 pitch。手工重排请删掉 axes。
- ROUTE_NO_PORT 在预留端口阶段触发。简报给出 blockers 和 example。完整坐标及来源见 trials[].diagnostics.candidates，图框冲突见 trials[].violations。先按 [故障对照](../examples/dense/README.md) 处理，再调主干。
- 每组间距在最多 1 至 6 个确定性策略中择优，默认 4。可用 --attempts 1 快速试排，再用默认策略定稿。--max-crossings N 是选填的交叉上限。超限只输出诊断。比较跨线、折角、短线段、总长度和网段组数，代价越小越好。
- globalNets 内的同名公共网可以分段。railGroups 形如 [["U1.1","C6.1"],["J1.1","C1.1","U1.10","U1.11","U1.12"]]。每一组内连续布线，不同组用同名网络连接。组内不得混网。没有列入 globalNets 的多脚信号网不主动切分。
- OFFLINE_OK 表示原有离线绘图检查通过。另看 designReview.status，电路缺项会使最终产品状态降级。查看 report.json、preview.svg、plan.json。图形是简化符号，预估文字和实际字形可能不同。旧 plan 的 audit 只检查原有数据，未生成草稿文字的计划不含新版文字定位检查。
- 失败时看 trials 中首个对应器件。PIN_SET_MISMATCH 核对库脚号，ROUTE_NO_PORT 在该脚朝向留一格，TEXT_NO_SPACE 拉开器件间距，LAYOUT_SPREAD 将相关器件移回同一块，CROSSING_BUDGET 先调整行列和共用主干。每轮只改一个影响因素。别删除检查项，别把不同地网改成同名来消除冲突。
- 保留 plan.json 和原始 recipe。新图不需要再开 --autoroute。旧 --autoroute 仍用于兼容原执行器的无线计划，不会生成同样的排版。

## 3　联机写入

此段只用于已授权的空白页。先在 EDA 确认 Board 已关联该页和 PCB。图框文件来自同页实测，且未修改。核实目标、选型和所有阻塞项。备份用户原工程。不得对已有内容的页面试跑。

```powershell
python -X utf8 canonical/run_eda.py --plan design-01/plan.json --cli "$cli" --session "$sid" --out run-01 --new-blank
```

首次使用 --new-blank 和空输出目录。新版 tree-v1 的清页阶段只检查空白，不执行删除。旧模式有实际删除能力，务必区分。出现超时先只读检查现场和检查点。继续相同计划使用同一 run-01，去掉 --new-blank，不要以重画替代修复。旧版检查点不跨版本复用。

最终核对 gate_summary.json 的 productStatus 和各板目录下的 result.json、gate.json、final_readback.json、截图。逐脚比对网表、NC、位号和器件数，检查 DRC 明细和文字位置。电路功能、电流与温升仍需电气复核和实测。
