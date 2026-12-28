> RC30 联用版请优先看包根目录 START_HERE.md 及 RC30.md。下文保留旧版用例和接口背景。新增 TPS63020 部分拓扑检查、完整工程核对、丝印与铜区回读要求见新版手册。

# 立创 EDA 原理图助手　3.28.2 RC28.2

把整个 `lceda-schematic` 目录交给支持本地脚本的智能体。技能入口是 [SKILL.md](SKILL.md)。只看样图请打开 [GPT-TPS 预览](examples/gpt-tps/preview.svg)。无需 API 密钥。模型需要能够运行 Python 并读取本地文件。

[密集引脚、图框越界和双路电源的六张实测对照图](examples/dense/README.md) · [能力边界](KNOWN_LIMITS.md)

新版加入 [电路完整性预检与最终状态检查](references/design-review.md)。保留原有绘图接口，执行器更新为 3.28.2-review。新版 --tune 会跳过越界间距，必要时自动适配。若需保留所有空白通道，请用固定间距。

## 给模型的指令

> 按 lceda-schematic 的 SKILL.md 画原理图。核对实测符号与逐脚网表，先交一份 recipe。运行 clean.py check，核对配置、保护和外围。遇到 ELEC_INCOMPLETE 给出引脚、原因和数据手册依据，修正后复查。主芯片居中，同类器件对齐。用 clean.py draw --tune 试排。只根据简报修正行列，保留网络和 NC。给我 SVG、交叉数和未验证项。先离线，不改已有工程。

## 本地试跑

在本目录用 Python 3.9 或更新版本运行。Pillow 用于图像及图框检查。Node.js 用于测试生成的写入代码，普通离线试排不依赖它。

```powershell
python -m pip install -r canonical/requirements.txt
python -X utf8 canonical/clean.py demo --out demo-01 --max-crossings 0
python -X utf8 canonical/clean.py audit --plan demo-01/plan.json
```

打开 `demo-01/preview.svg` 目检，再看 `report.json`。重复试排使用新目录。正式设计从 [操作说明](references/workflow.md) 开始。目标已布线时先 audit。原理图线宽、交叉和长度仅用于读图，PCB 功率回路需要另做布局。

## 怎么画得整齐

- 先找芯片的引脚群，再定输入输出位置。示例按实测符号将 VIN 放右侧、VOUT 放左侧，电感跨接在下方，反馈分压器贴近 FB。
- 并联电容同向成排，供电和回流各用一条主干。分支点明确画点。异网交叉不画点。不同的地网保留不同名称。
- 将器件排成行列，脚本统一算方向、拐角、网名和位号。用 `--tune` 自动比较最多五组间距。反馈、时钟等关键网络保持连续。公共网分段仍需逐段核对网名。
- 只给模型加载 [短入口](SKILL.md)、当前输入与报错摘要。无需将旧手册、完整日志和所有候选装进上下文。

## 离线复测

| 案例 | 交叉 | 折角 | 短线段 | 总长度（绘图单位） |
|---|---:|---:|---:|---:|
| GPT-TPS，13 件，默认间距 | 0 | 25 | 0 | 3250 |
| DCDC，19 件，原布局和兼容布线 | 62 | 107 | 17 | 6264 |
| 同一网表，重排行列及新版布线 | 5 | 57 | 0 | 4270 |
| 同一行列，加自动试间距 | 4 | 51 | 0 | 3945 |

数据来自两个固定样例。DCDC 的变化包含布局、公共网分段与布线策略的共同作用。图形示意见 [试排预览](examples/dcdc-quality/preview.svg)。该历史样例有器件信息矛盾，只验证制图。相关限制见 [已知边界](KNOWN_LIMITS.md)。测试范围见 [验证记录](references/verification.md)。
