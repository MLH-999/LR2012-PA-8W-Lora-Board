# RC28.2 密集符号与多路电源复测

**仅验证绘图。两张 LM5175 的 designReview 均应为 BLOCKED。其余示例为 NO_PROFILE。** 见 [核查说明](../../references/design-review.md)。

2026-12-20 · Windows · Python 3.12.14 · 离线图框 TEST_FIXTURE

本次检查四组设计的六张图，均通过几何校验和离线连通性回放。验证包括逐脚目标网络、NC 列表、短路与断路。点击表中图名看 SVG。器件图形为简化示意。未核实这些电路的选型和功能，未写入真实工程或运行真实 EDA DRC。不要直接用于制板。

| 图与输入 | 器件 | 引脚映射 / NC | 实体线 | 交叉 | 拐角 |
|---|---:|---:|---:|---:|---:|
| [RT6150B 原行列自动适配](rt6150b/input.svg) | 13 | 37 / 1 | 49 | 16 | 50 |
| [RT6150B 重新分组](rt6150b/layout.svg) | 13 | 37 / 1 | 44 | 7 | 38 |
| [LM5175 原行列自动适配](lm5175/input.svg) | 21 | 73 / 4 | 82 | 74 | 101 |
| [LM5175 重新分组](lm5175/layout.svg) | 21 | 73 / 4 | 76 | 25 | 68 |
| [双路 TPS62933F 重建](dual-rebuilt/layout.svg) | 36 | 84 / 2 | 95 | 10 | 50 |
| [单路 TPS62933F](single/layout.svg) | 18 | 42 / 1 | 43 | 2 | 43 |

## 怎样判断该改哪里

1. 先看符号坐标。四组图的 U1 第 1、2 脚中心在原理图上均相差 10 个绘图单位。PCB 封装间距不能代替该测量。单路成功样例本身就能排除“10 单位必然失败”的说法。
2. 再看图框。RT6150B 保存稿中 U1 本体顶端为 865，图框上界为 805。有 4 个器件本体越界，另有 3 个压到标题栏。LM5175 保存稿中有 10 个器件本体越界，Q1.1 的 y 为 1040。两份输入的五组等距排版均不满足图框。这里仅分析最后保存稿，无法据此断言更早全部尝试的原因。
3. 看端口。ROUTE_NO_PORT 出现在预留端口时，此时尚未开始主干寻路。同网预留允许复用。看 report.json 中 trials 的 diagnostics，counts 是拦截原因统计，candidates 记录每个候选点的首个拦截原因、坐标和来源。空列表时检查 pinXY 和 bounds。BODY 或 PIN_STEM 就沿引脚朝向腾出空间，RESERVED_NET 就查看 source 指出的其他网络，LABEL 检查单脚网标，KEEPOUT 检查禁放区。举例，回归测试把 RT6150B 的器件挤到一排，L1.1 的 25 个候选点全被 U1 本体及其安全边界挡住。
4. 再看可读性。自动适配保留器件的相对行列与旋转。重新分组是另写的 layout.json，同时试了更多布线策略，表中改善不能全部归功于自动适配。对照两份 JSON 学习如何把外围移到对应脚的一侧，给两个桥臂分别留走线空间。LM5175 仍有 25 处交叉，VISNS、COMP、ISNSN、ISNSP 在输入中各只有一个端点，必须另外核实电气意图。
5. 双路原始 recipe 已被单路覆盖。这里只用保留的 36 个符号几何与单路网络重建双路测试。两路上下分区，共享 VIN 和 GND，独立的信号网加通道后缀。此结果不能证明原双路 C5.1 失败已修复。未引入按脚数强制切网或自动添加旗标的逻辑。

## 复现

在技能根目录运行。每次换一个新输出目录。第一条跑六张图并核对网表与交叉预算。第二条仅复现 LM5175 越界后自动适配的过程。

```powershell
python -X utf8 examples/dense/replay.py --out dense-check-01
python -X utf8 canonical/clean.py draw --recipe examples/dense/lm5175/input.json --inspect examples/dense/lm5175/inspect.json --frame examples/dense/frame.json --tune --attempts 1 --out lm-fit-01
```

input.json 保留原始排布与网表，示例名和图框标识已替换。两组 input 使用 --tune --attempts 1，两组手工重排的 layout 用固定间距和 --attempts 6。双路用固定间距和 --attempts 2，单路用 --tune --attempts 6。replay.py 另按表中交叉数设置上限。输出中的 selected-input.json 包含实际行列及可选的 axes。复现时使用同一份符号、图框和策略次数，去掉 --tune 与 --fit。若需要手动增删行列请同时移除 axes。

新旧版都使用默认 5 单位布线网格和 5 单位净距。图框预检失败的间距只记一条 trial，因此 trial 编号会变化。失败报告中 violations 会列出越界或压入禁放区的本体与引脚。FIT_CAPACITY 表示保留当前行列次序与预留间隔后空间不足，可以合并稀疏行列或拆分功能块。适配不会自动换页，也无法保证避开任意内部禁放区。

30 组离线回归脚本共 606 项检查通过，其中 9 项为本次新增。测试覆盖旧版整体平移、兼容性、离线仿真和本次故障诊断。完整分项见 [回归摘要](tests.md)。
