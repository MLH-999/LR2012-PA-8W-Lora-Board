# 两款模型在同一块 TPS63020 板上，哪些摆位能布通？

[参赛首页](../../README.md) · [统一盲测题面](prompt.txt) · [复验脚本](compare.py) · [逐轮结果](runs/) · [历史截图](../20261229-model-gallery/README.md)

**首轮两款模型各给出 3 套坐标，6 套都未通过封装预检。** 收到各自的修改反馈后，Kimi 有 1 套摆位无需移动器件即可通过离线布线检查。HY 的 9 套原始摆位均未通过完整检查，工具在第二轮和第三轮重排后各找到 1 套可行方案。

这里测的是模型提供坐标后，工具能否按约束完成布局检查和布线。模型只提交位置和角度，所有寻路都由同一份 RC30.2-R3 代码执行。使用历史坐标离线复算，未再次调用模型。**本页不申报两家独立通过，也不据此推算赛事加分。**

其他模型已完成的测试见[历史工程复验](../eda-history/README.md)。这里仅比较两组能放回同一块基板的原始摆位。

## 先看首轮

| 模型与运行环境 | 题面与原始坐标 | 预检 | 三套方案的冲突数 | 原案通过 | 工具重排通过 |
|---|---|---:|---|---:|---:|
| Kimi K3.2 Flash 进阶 · Kimi 桌面版 Work | [题面](../20261228-kimi-r3/fixtures/round1/question.txt) · [坐标](../20261228-kimi-r3/fixtures/round1/answers.json) | 0/3 | [14、14、20](runs/kimi1/raw/screen.json) | 0/3 | [2/4](runs/kimi1/report.json) |
| HY4.1 Flash · WorkBuddy | [题面](hy/round1/question.txt) · [坐标](hy/round1/answers.json) | 0/3 | [51、46、51](runs/hy1/raw/screen.json) | 0/3 | [0/4](runs/hy1/report.json) |

首轮题面中的任务编号和预告的工具修订号不同，去掉这两处后文本一致。两款模型的坐标均重新放入同一份公开基板。冲突数按每套摆位的封装检查记录统计。原案在预检被拦截时，实际寻路次数为 0。Kimi 首轮的辅助优选只保留 C1、C2 的中心，两件都旋转过，另外 8 件移动了位置。

## 再看收到反馈后的变化

两次会话收到的失败详情和预算提示不同。下表展示各自的改版过程。第三轮仅 HY 有记录，各轮结果不能用来做模型排名。

| 模型与轮次 | 本轮输入 | 原案预检 | 原案寻路次数 | 原案通过 | 工具重排通过 | 入选方案的总线长与过孔 |
|---|---|---:|---:|---:|---:|---|
| Kimi 第 2 轮 | [反馈](../20261228-kimi-r3/fixtures/round2/question.txt) · [坐标](../20261228-kimi-r3/fixtures/round2/answers.json) | 3/3 | 9 | [1/3](runs/kimi2/raw/trials.json) | 未触发 | [原案 95.726 mm · 7 个](runs/kimi2/raw/route.json) |
| HY 第 2 轮 | [反馈](hy/round2/question.txt) · [坐标](hy/round2/answers.json) | 3/3 | 9 | [0/3](runs/hy2/raw/trials.json) | [1/4](runs/hy2/report.json) | [辅助 102.711 mm · 6 个](runs/hy2/assisted/route.json) |
| HY 第 3 轮 | [反馈](hy/round3/question.txt) · [坐标](hy/round3/answers.json) | 2/3 | 6 | [0/3](runs/hy3/raw/trials.json) | [1/4](runs/hy3/report.json) | [辅助 102.711 mm · 6 个](runs/hy3/assisted/route.json) |

### 为什么预检通过，布线仍会失败？

HY 第二轮第 1 套通过了间距预检，首次试布却超过 VOUT、GND 总长限制，VOUT 窄线段合计 14.487 mm，超过 10 mm 上限。工具保留 L1、C1、C2，调整其余 7 件。重排后 VOUT 窄线段降至 [4.6 mm](runs/hy2/assisted/quality.json)。图中三个深色器件始终锁定。

![HY 第二轮原始摆位和工具辅助重排的坐标示意图](hy-revision.png)

## 怎样复现

在仓库根目录运行。实测环境为 Python 3.12.14、NumPy 2.6.0、Shapely 2.2.0。依赖装好后无需联网、EDA 客户端或模型账号。

~~~sh
python -m pip install numpy==2.6.0 shapely==2.2.0 Pillow==13.0.0
python acceptance/model-comparison/test_compare.py
python acceptance/model-comparison/compare.py --out output/compare-01
~~~

换新输出目录可重复运行。预期 7 项测试通过，五行依次选中 assisted、NONE、raw、assisted、assisted，最后打印 `REPLAY_MATCH | release BLOCKED`。打开 `summary.json` 看版本、环境、输入摘要和逐轮结果。复现成功包括准确重现失败，制板放行仍为 BLOCKED。

- **固定输入**　[基板](../20261228-kimi-r3/fixtures/board.json)为 30 × 20 mm，J1、J2、U1 锁定。使用同一份[规则](../20261228-kimi-r3/fixtures/policy.json)和[工具源码](../../tools/lceda-r3/lceda-pcb/scripts/)。[校验清单](inputs.json)按 LF 换行计算 SHA-256。
- **相同预算**　每轮 3 套原案，每套最多寻路 4 次。先检查封装、成列、距离，再检查连通、间距、线长、窄线和位号。分母按摆位数计算，一套重试多次仅计一次。原案全部失败后才尝试最多 4 套重排，允许整列转向。未放宽规则。
- **核验边界**　[预期结果](expected.json)保存原案、重排、每次试布和优选走线的核对摘要。两款模型名称依照当时客户端记录。原始工程标识已去除。只有 [Kimi 的特定样板](../20261228-kimi-r3/README.md)另有编辑器复开记录。上述离线结果不代表 LR2012 的整板 DRC、DFM 或实物性能。

## 新增厂商时如何保持题目一致

1. 每个模型开空白会话，只发 [prompt.txt](prompt.txt) 全文，保持工具版本、封装、预算与轮次一致。题面已包含两轮实测中暴露的封装外形和线长约束，不含答案。历史数据与这批新题分组展示。
2. 保存界面上的厂商、完整模型版本、宿主、日期及首条原始回复。保留失败记录。只把坐标 JSON 交给脚本，遇到格式错误也保存原件，不手改坐标。下列参数换成实际信息。
3. 运行后归档原始回复、题面、运行命令、输出目录和去除账号信息的来源截图。第三方复验通过后，再按厂商去重。多款模型或多次尝试均不能重复计算同一厂商。

~~~sh
python acceptance/model-comparison/compare.py --new answer.json --vendor "厂商" --model "完整模型与版本" --host "客户端与模式" --out output/vendor-01
~~~

| 输出 | 含义 |
|---|---|
| RAW_PASS | 至少一套原始坐标通过，工具没有改摆位 |
| ASSISTED_ONLY | 只有工具调整后通过 |
| NO_ROUTE | 原案和重排均未找到合格路线 |
| ERROR | 输入、环境或复验异常，查看 summary.json |

后面三种状态均返回非零。脚本记录用户填写的身份信息，无法验证服务端模型身份。若 `matchesHistoricalAnswer` 非空，需核查是否复用了已有答案。只有重新使用相同版本、同组样例且保留可复现记录的结果，才列入厂商兼容性申报候选。最终认定以[官方规则](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)及评审为准。
