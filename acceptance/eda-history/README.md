# TPS63020 多模型实测记录

[参赛首页](../../README.md) · [17 张原图](../20261229-model-gallery/README.md) · [同板摆位实验](../model-comparison/README.md) · [复验脚本](verify_history.py)

## 四组实测记录

点击图片放大。时间采用原始图注。图中 PASS 与 FAIL 记录当次任务的完成情况，不直接换算成通过的厂商数。

| **GPT · Astra 6.3** · 17 分钟 | **Step-5** · 52 分钟 |
|:---|:---|
| [<img src="../20261229-model-gallery/images/astra-63-pass.png" width="370" alt="GPT · Astra 6.3 实测原图">](../20261229-model-gallery/images/astra-63-pass.png) | [<img src="../20261229-model-gallery/images/step5-pass.png" width="370" alt="Step-5 实测原图">](../20261229-model-gallery/images/step5-pass.png) |
| **完成 · 无 Skill 对照**<br>39 个引脚的网络一致，PCB 回读 0 项 DRC、0 飞线。 [核对数据](data/gpt.json) | **人工修正后完成**<br>4 套自动布线各有 21 项 DRC。修正后 0 项，41 个焊盘核对一致。 [核对数据](data/step5.json) |

| **GLM5.3 Flash** · 3 小时 30 分 | **Mini M3 Flash** · 2 小时 25 分 |
|:---|:---|
| [<img src="../20261229-model-gallery/images/glm53-fail.png" width="370" alt="GLM5.3 Flash 实测原图">](../20261229-model-gallery/images/glm53-fail.png) | [<img src="../20261229-model-gallery/images/mini-m3-fail.png" width="370" alt="Mini M3 Flash 实测原图">](../20261229-model-gallery/images/mini-m3-fail.png) |
| **中止 · PCB 未完成**<br>原理图约 2.5 小时，PCB 离线验证约 1 小时后人工停止。 | **中止 · PCB 未完成**<br>原理图约 2 小时，随后重复执行 25 分钟。5 次 PCB 预检均未通过。 [核对数据](data/m31.json) |

### GPT 与 Step-5 的检查范围

- **GPT · Astra 6.3**　图上工程名为 GPT-TPS，文件名标明 Astra 6.3。图注记录未用 Skill。直接核对 12 月 19 日工程的原理图网表、PCB 网表与焊盘回读，共 13 件、7 个网络、39 个引脚。原工程的 67 条直线和 23 个过孔与回读吻合。这里使用初版，后续 RC30 和 RC30.1 是另两次迭代。
- **Step-5**　14 件板采用编辑器原生流程。4 个候选虽均为 0 飞线，但各有 21 项 DRC。报告保留了人工修正过程。末次快照为 0 飞线、0 项 DRC，复核了 41 个焊盘的位号、脚号与网络。

### GLM5.3 Flash 的两次任务

| 记录 | 证据和结论 |
|---|---|
| GLM 单独测试 | [原图](../20261229-model-gallery/images/glm53-fail.png)显示原理图已画出，PCB 离线验证期间人工叫停。未认定通过。 |
| GLM 与 HY 接力 | [工作记录](data/stages.json)显示 12 月 23 日 03:03，GLM5.3 Flash 在 job02-hy4 的 layout-07 完成离线布线和审核，线长 111.304 mm。10:07 至 10:08，HY4 Flash 完成回读与归档核对，文件摘要以 cc4f027c 开头。[查看工程数据](data/hy-revision.json) |

### Mini M3 Flash 的停止位置

图注称 Mini M3 Flash，图框和本地工程为 M3-1-FLASH。[原理图检查](data/stages.json)通过后，5 次 PCB 预检均被拦截。首轮为 U1 朝向限制，后续为焊盘间距不足。末次 C4.1 与 R1.2 相距 0.068 mm。[查看 5 次预检输入与原因](data/m31.json)。

## 历史工程的走线复核

8 份历史工程的走线和过孔与编辑器回读相符。下图选取六份布线文件。

[![六份 TPS63020 走线记录](routes.png)](routes.png)

## 评委可以验证什么

同一套 R3 检查代码读取原工程的规则、摆位、走线、过孔和当时保存的编辑器回读。每份工程独立核对。下表的 8 份工程均有 13 件、39 个焊盘、8 个网络，对应快照为 PCB DRC 0、飞线 0。总线长和最小间距取自重新计算的布线几何。

| 工程标识与数据 | 原工具 | 板框 mm | 线长 mm | 最小间距 mm | 过孔 | 工程 SHA-256 前缀 |
|---|---|---|---:|---:|---:|---|
| [Gemini Helium](data/gemini.json) | RC30.2 | 30 × 20 | 106.104 | 0.1600 | 6 | 5d61f185 |
| [DeepSeek V4.1 Flash 1214](data/deepseek.json) | RC30.2 | 30 × 20 | 108.539 | 0.1565 | 4 | f78b319d |
| [HY4 Flash](data/hy-flash.json) | RC30.2 | 30 × 20 | 118.337 | 0.1650 | 4 | 5975731c |
| [HY4 TEST02](data/hy-test02.json) | RC30.2 | 30 × 20 | 114.055 | 0.1680 | 4 | b96474d2 |
| [HY4 job02](data/hy-job02.json) | RC30.2 | 30 × 20 | 112.417 | 0.1651 | 3 | aa83791c |
| [GLM5.3 Flash 与 HY4 接力](data/hy-revision.json) | RC30.2 | 30 × 20 | 111.304 | 0.1650 | 5 | cc4f027c |
| [MiMo V2.6 Pro](data/mimo.json) | RC30.2 | 30 × 20 | 119.079 | 0.1724 | 8 | 18f23839 |
| [Qwen4-MAX](data/qwen.json) | RC30.1 | 38.1 × 19.05 | 119.239 | 0.1622 | 10 | 0658dbca |

参赛者补充的本次测试耗时为 Qwen4-MAX 1 小时 20 分、MiMo V2.6 Pro 2 小时。

**读表提示**　其中三份为 HY 系列交付，另有一份由 GLM 与 HY 接力完成。各项目的板框、器件约束、重试和修正过程有差异。表格按工程计数，不能把 8 行换算为 8 家厂商，也不按线长排名。模型标识来自项目名、过程报告或客户端记录。赛事对同版本、同组样例及厂商去重的要求见[活动页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)。

### Gemini 一例如何追溯

[原图](../20261229-model-gallery/images/gemini-heilum-pass.png)文件名沿用 Heilum 拼写，工程目录及最终文件名使用 Helium。初始锁定基板 `screen-03/board.json` 摘要以 `c858aff7` 开头，最终归档 `Gemini-Helium-RC30.2-FINAL.epro2` 以 `5d61f185` 开头。二者对应不同阶段。[过程记录](data/history.json)保留了 layout-01 至 layout-11 共 36 套摆位，1 套预检被拦截，35 次试布中 1 次通过。原理图检查保留 PASS_WITH_WARNINGS。最终 PCB 有 68 段走线和 6 个过孔。

### 不能只看最终的 0 飞线

- [DeepSeek 与 HY 的早期复开记录](data/history.json)中，原理图线组曾分别从 17 组和 16 组变成 0 组。表中使用后续交付文件。复验 PCB 不会消除原理图历史问题。
- [Kimi K3.2 Flash 进阶](../20261228-kimi-r3/README.md) 的 R3 样板为 95.726 mm、7 个过孔，复开快照匹配。另有一份早期 Kimi 备份记录了 78 条 LINE、4 个过孔，和[32 分钟截图](../20261229-model-gallery/images/kimi-32-pass.png)都单独保留，未合并成一次运行。

## 还保留了哪些模型的测试

[素材图集](../20261229-model-gallery/README.md)共 17 张原图，其中 10 张电源板截图按原文件名标记为 7 张 PASS、3 张 FAIL。另有 [Mini M4 器件位于板框外](../20261229-model-gallery/images/mini-m4-fail.png)、555、STM32 和其他电源原理图记录。

## 离线复验

在仓库根目录运行，建议 Python 3.12。依赖装好后无需登录账号或联网。

~~~sh
python -m pip install -r tools/lceda-r3/requirements.txt
python acceptance/eda-history/verify_history.py
~~~

单项复验使用 `--case gpt`、`--case step5`、`--case glm` 或 `--case mini-m3`。其中 glm 核对接力任务，单独中止的记录只核对原图。

单看 Gemini 可运行 `python acceptance/eda-history/verify_history.py --case gemini`。预期显示 `106.104 mm`、`6 vias` 和 `snapshot MATCH + archive copper MATCH`。全量检查会核对 17 张原图的摘要，在内存副本中模拟错网、删除过孔、DRC 错误和飞线，并检查四种异常均被拦截。结束标记为 `HISTORY_MATCH | release BLOCKED`。复现失败案例符合预期时，复验可以成功。

**核验范围**　[数据](data/)仅公开本次复验所用的工程字段，移除了账户、工程 ID 和本机路径。8 份布线记录的 source 字段保存原文件摘要。[校验表](checksums.json)另对公开 JSON 按排序键和紧凑格式计算摘要。脚本先核对布线与回读，再用归档中独立提取的铜线和过孔替换快照中的这两项进行第二次核对。几何比较允许编辑器拆分或合并共线路段。历史 DRC 和飞线来自保存的快照，本次未调用模型、重开云工程或重新执行编辑器 DRC。结果不覆盖 LR2012 整板或实物验收。
