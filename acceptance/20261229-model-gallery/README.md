# 多模型 EDA 设计过程图集

[返回参赛首页](../../README.md) · [17 张原图的文件名、尺寸和 SHA-256](manifest.json) · [Kimi 两轮坐标与寻路记录](../20261228-kimi-r3/README.md)

[GPT、Step-5、GLM5.3 Flash、Mini M3 Flash 四组实测](../eda-history/README.md#四组实测记录)

**评审入口**　[多模型工程与实测数据](../eda-history/README.md) · [两款模型的同版复验、坐标和失败记录](../model-comparison/README.md)。本图集保留过程截图，图片数量和文件名标记均不用于统计通过的厂商。

点击图片可放大查看。17 张原图中，9 张标为 PASS，8 张标为 FAIL。每张图按来源文件名记一次，图中红字提供了部分运行时间和停止原因。任务、工具设置和停止条件各有差异，耗时仅供查看当次过程。

## 电源板的原理图与 PCB

10 张图中有 7 张标为 PASS、3 张标为 FAIL。可以先看电感和输入、输出电容相对芯片的位置，再看连接器之间的走线路径。Mini M4 的截图同时显示了空板框和框外器件，方便检查摆位结果是否真的落在板内。

| 样例 | 样例 |
|:---|:---|
| [GPT · Astra 6.3 · PASS](images/astra-63-pass.png)<br><br>[<img src="images/astra-63-pass.png" width="295" alt="GPT · Astra 6.3 PASS 截图">](images/astra-63-pass.png)<br>17 分钟，图注注明无 Skill | [DSF 1214 · PASS](images/dsf-1214-pass.png)<br><br>[<img src="images/dsf-1214-pass.png" width="295" alt="DSF 1214 PASS 截图">](images/dsf-1214-pass.png)<br>56 分钟 |
| [Gemini Heilum · PASS](images/gemini-heilum-pass.png)<br><br>[<img src="images/gemini-heilum-pass.png" width="295" alt="Gemini Heilum PASS 截图">](images/gemini-heilum-pass.png)<br>16 分钟 | [HY4.1 Flash · PASS](images/hy41-pass.png)<br><br>[<img src="images/hy41-pass.png" width="295" alt="HY4.1 Flash PASS 截图">](images/hy41-pass.png)<br>38 分钟 |
| [Kimi 3.2 Flash · PASS](images/kimi-32-pass.png)<br><br>[<img src="images/kimi-32-pass.png" width="295" alt="Kimi 3.2 Flash PASS 截图">](images/kimi-32-pass.png)<br>32 分钟 | [Qwen4-MAX · PASS](images/qwen4max-pass.png)<br><br>[<img src="images/qwen4max-pass.png" width="295" alt="Qwen4-MAX PASS 截图">](images/qwen4max-pass.png)<br>1 小时 20 分（参赛者补充） |
| [Step-5 · PASS](images/step5-pass.png)<br><br>[<img src="images/step5-pass.png" width="295" alt="Step-5 PASS 截图">](images/step5-pass.png)<br>52 分钟，人工修正后通过 | [GLM5.3 Flash · FAIL](images/glm53-fail.png)<br><br>[<img src="images/glm53-fail.png" width="295" alt="GLM5.3 Flash FAIL 截图">](images/glm53-fail.png)<br>图注记录总计约 3.5 小时，原理图约 2.5 小时，PCB 离线验证约 1 小时后人工停止 |
| [Mini M3 Flash · FAIL](images/mini-m3-fail.png)<br><br>[<img src="images/mini-m3-fail.png" width="295" alt="Mini M3 Flash FAIL 截图">](images/mini-m3-fail.png)<br>图注记录 2 小时 25 分钟，重复执行后手动停止 | [Mini M4 · FAIL](images/mini-m4-fail.png)<br><br>[<img src="images/mini-m4-fail.png" width="295" alt="Mini M4 FAIL 截图">](images/mini-m4-fail.png)<br>1 小时 19 分钟，画面中器件位于板框外 |

## 原理图与其它阶段记录

下面两张 STM32F407VET6 图片各有独立标记。原始文件缺少同版工程与连续操作记录，因此逐图陈列。

| 样例 | 样例 |
|:---|:---|
| [STM32F407VET6 · PASS](images/f407-schematic-pass.png)<br><br>[<img src="images/f407-schematic-pass.png" width="295" alt="STM32F407VET6 PASS 截图">](images/f407-schematic-pass.png)<br>原理图阶段标记为 PASS | [STM32F407VET6 · FAIL](images/f407-other-fail.png)<br><br>[<img src="images/f407-other-fail.png" width="295" alt="STM32F407VET6 FAIL 截图">](images/f407-other-fail.png)<br>原文件仅标记 FAIL，具体检查项待补充 |
| [555 · Kimi 2.8 · FAIL](images/555-kimi28-fail.png)<br><br>[<img src="images/555-kimi28-fail.png" width="295" alt="555 · Kimi 2.8 FAIL 截图">](images/555-kimi28-fail.png)<br>器件分散，右侧图框覆盖部分图面 | [555 · M3 · FAIL](images/555-m3-fail.png)<br><br>[<img src="images/555-m3-fail.png" width="295" alt="555 · M3 FAIL 截图">](images/555-m3-fail.png)<br>截图中可见多处悬空引脚 |
| [多路 DC · FAIL](images/multi-dc-fail.png)<br><br>[<img src="images/multi-dc-fail.png" width="295" alt="多路 DC FAIL 截图">](images/multi-dc-fail.png)<br>多个功能组分散，连线待核对 | [STM32F103 · FAIL](images/f103-fail.png)<br><br>[<img src="images/f103-fail.png" width="295" alt="STM32F103 FAIL 截图">](images/f103-fail.png)<br>主控和外围器件之间留有未连接的端点 |

[放大 TPS62933F 电源原理图](images/tps62933f-pass.png) · PASS

![TPS62933F 电源原理图](images/tps62933f-pass.png)

## 如何核对

- 图中的 PASS 和 FAIL 沿用作者对该阶段的标记。完整工程还需要对应版本的网表、布线检查、复开与实测证据。LR2012 的进度见[中文验收表](../../docs/验收表.md)。
- 本组 Kimi 3.2 Flash 图片标注用时 32 分钟。此前 Kimi 桌面版的受控实验记录了两轮坐标输入和本地试布，两个记录单独计数。
- 图片保留原始像素和文字。索引中的原文件名保留原拼写，链接使用简短英文名。按清单中的 SHA-256 可逐张校验下载内容。
