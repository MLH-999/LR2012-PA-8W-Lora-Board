# TPS63020 多模型实测记录

[参赛首页](../../README.md) · [17 张原图](../20261229-model-gallery/README.md) · [同板摆位实验](../model-comparison/README.md) · [复验脚本](verify_history.py)

这里汇总已做过的原理图和 PCB 设计实验。**8 份历史工程的布线、归档铜线和编辑器回读相符**，另复核了 Kimi R3 样板、Step‑5 的修正记录和一组连续失败的预检。下图选取六份布线文件。每张图按自身板框缩放，蓝色线段位于底层。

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
| [HY4 修订记录](data/hy-revision.json) | RC30.2 | 30 × 20 | 111.304 | 0.1650 | 5 | cc4f027c |
| [MiMo V2.6 Pro](data/mimo.json) | RC30.2 | 30 × 20 | 119.079 | 0.1724 | 8 | 18f23839 |
| [Qwen4-Max](data/qwen.json) | RC30.1 | 38.1 × 19.05 | 119.239 | 0.1622 | 10 | 0658dbca |

**读表提示**　四条 HY 是同系列的不同交付记录。各项目的板框、器件约束、重试和修正过程有差异。表格按工程计数，不能把 8 行换算为 8 家厂商，也不按线长排名。模型标识来自项目名、过程报告或客户端记录。赛事对同版本、同组样例及厂商去重的要求见[活动页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)。

### Gemini 一例如何追溯

[原图](../20261229-model-gallery/images/gemini-heilum-pass.png)文件名沿用 Heilum 拼写，工程目录及最终文件名使用 Helium。初始锁定基板 `screen-03/board.json` 摘要以 `c858aff7` 开头，最终归档 `Gemini-Helium-RC30.2-FINAL.epro2` 以 `5d61f185` 开头。二者对应不同阶段。[过程记录](data/history.json)保留了 layout-01 至 layout-11 共 36 套摆位，1 套预检被拦截，35 次试布中 1 次通过。原理图检查保留 PASS_WITH_WARNINGS。最终 PCB 有 68 段走线和 6 个过孔。

### 不能只看最终的 0 飞线

- [DeepSeek 与 HY 的早期复开记录](data/history.json)中，原理图线组曾分别从 17 组和 16 组变成 0 组。表中使用后续交付文件。复验 PCB 不会消除原理图历史问题。
- [Step‑5](data/step5.json) 使用 14 件板和编辑器原生流程，4 个候选都为 0 飞线、21 项 DRC。报告记录了人工修正。末次快照显示 0 项 DRC、0 飞线，脚本逐一比对了 41 个焊盘的位号、脚号和网络。该案单列。
- [Kimi K3.2 Flash 进阶](../20261228-kimi-r3/README.md) 的 R3 样板为 95.726 mm、7 个过孔，复开快照匹配。另有一份早期 Kimi 备份记录了 78 条 LINE、4 个过孔，和[32 分钟截图](../20261229-model-gallery/images/kimi-32-pass.png)都单独保留，未合并成一次运行。
- [job04-m31flash](data/m31.json) 的 5 次预检均未通过。先遇到 U1 朝向限制，之后出现焊盘间距不足。末次 C4.1 与 R1.2 的间距为 0.068 mm。未依据简称将该任务强行匹配到其他截图。

## 还保留了哪些模型的测试

[素材图集](../20261229-model-gallery/README.md)包含 17 张原图，其中 10 张是电源板设计记录。电源板图中的阶段标记为 7 张 PASS、3 张 FAIL。可直接查看 [Astra 6.3 无 Skill 对照](../20261229-model-gallery/images/astra-63-pass.png)、[GLM5.3 Flash](../20261229-model-gallery/images/glm53-fail.png)、[Mini M3 Flash](../20261229-model-gallery/images/mini-m3-fail.png)、[Mini M4](../20261229-model-gallery/images/mini-m4-fail.png)。这些图保留原标记。目前未逐一对应到同版完整工程。图集还包含 555、STM32 和其他电源原理图。

## 离线复验

在仓库根目录运行，建议 Python 3.12。依赖装好后无需登录账号或联网。

~~~sh
python -m pip install -r tools/lceda-r3/requirements.txt
python acceptance/eda-history/verify_history.py
~~~

单看 Gemini 可运行 `python acceptance/eda-history/verify_history.py --case gemini`。预期显示 `106.104 mm`、`6 vias` 和 `snapshot MATCH + archive copper MATCH`。全量检查会核对 17 张原图的摘要，在内存副本中模拟错网、删除过孔、DRC 错误和飞线，并检查四种异常均被拦截。结束标记为 `HISTORY_MATCH | release BLOCKED`。复现失败案例符合预期时，复验可以成功。

**核验范围**　[数据](data/)仅公开本次复验所用的工程字段，移除了账户、工程 ID 和本机路径。每份 source 保存原文件摘要。[校验表](checksums.json)另对公开 JSON 按排序键和紧凑格式计算摘要。脚本先核对布线与回读，再用归档中独立提取的铜线和过孔替换快照中的这两项进行第二次核对。几何比较允许编辑器拆分或合并共线路段。历史 DRC 和飞线来自保存的快照，本次未调用模型、重开云工程或重新执行编辑器 DRC。结果不覆盖 LR2012 整板或实物验收。
