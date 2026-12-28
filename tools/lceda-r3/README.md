# 立创 EDA 联用工具 · RC30.2-R3 公开源码

目标是让模型提出摆位、让本地几何与布线引擎检验可行性，并保留原始输入、不可变约束和失败证据。模型调用和离线工具分离。当前增量重排部分适用于特定双层单转换器板型。

## 运行与验收

在仓库根目录用 Python 3.12 创建相互独立的输出目录。第一次安装依赖后，四个案例可离线运行。SDK 或模型账号均非必需。NumPy、Shapely 和 Pillow 使用当前环境中的版本。回放环境采用 NumPy 2.3.5、Shapely 2.2.0、Pillow 13.0.0。对照结果有差异时请记录依赖版本。

~~~sh
python -m pip install -r tools/lceda-r3/requirements.txt
python tools/lceda-r3/verify.py generate --out output/generate-01
python tools/lceda-r3/verify.py revise --out output/revise-01
python tools/lceda-r3/verify.py regression --out output/regression-01
python tools/lceda-r3/verify.py recover --out output/recover-01
~~~

| 命令 | 输入和操作 | 核验目标 |
|---|---|---|
| generate | 从已核对的原理图计划、空 PCB、约束及第二轮模型回答试布，写回并读出原生板文件 | 3 套通过预检，9 次寻路，优选第 3 套的第 3 次。95.726 mm、7 孔，原始摆位不变 |
| revise | 对第一轮冲突坐标分别进行限幅微调和整列转向，复查固定件、位移、焊盘与约束 | J1、J2、U1 均保持，单轴位移 ≤ 3 mm。保持原角度 0/4，允许整列转向 2/4 |
| regression | 双向比对真实保存、复开记录，刻意构造移位、线宽、孔径、DRC、飞线、错网、空铺铜 7 种错误 | 两份记录一致，7 项错误均拦截。仅覆盖部分几何制造约束 |
| recover | 先测原案再按需重排，核对改动来源 | 首轮 assisted、第二轮 raw，第二轮不产生重排目录 |

一次运行全部案例可执行 `python tools/lceda-r3/verify.py all --out output/all-01`。命令写入 report.json。generate/run 还生成 routed.epcb2、预览 SVG、逐网检查和试布记录。装有嘉立创 EDA 专业版 CLI 且 lceda-pro 在 PATH 时，会额外执行文件格式校验。未安装时，cli_format 记为 BLOCKED，离线几何检查仍可完成。格式检查不代表全板 DRC 或厂商 DFM。

独立运行底层单元测试可执行以下命令。一次性执行 all 时不包含这些测试。

~~~sh
python -B -m unittest discover -s tools/lceda-r3/lceda-pcb/tests
python -B -m unittest discover -s tools/lceda-r3/lceda-schematic/tests
~~~

## 使用自己的工程

1. 阅读 [开始说明](START_HERE.md) 和 [工程验收](R1.md)，用当前项目的完整归档、已确认的原理图计划和真实库封装建立基准。CLI 可使用 --cli 或 LCEDA_CLI 指定。首次尝试请在新的独立工程中操作。
2. 按 [模型输入与局部调整](R2.md) 使用 screen 生成几何摘要，模型只能返回活动器件坐标。固定引脚、间距、长度预算、禁布区及位号规则均由基准提供。保留首轮原始数据。
3. 参见 [R3 说明](R3.md)。原案先试，局部冲突可用 nudge。授权完整电容列旋转时加 --orient-banks。允许大范围重排时才用 rescue。外部执行器应检查返回码和 release 字段。
4. 用 handoff.py 在全新输出目录交接，逐项核对原理图与 PCB，实际重铺后另开会话复验。reopen_check.py 只能比对已导出的两份文件。保留失败项，禁止静默放行。

[实测输入与复核记录](../../acceptance/20261228-kimi-r3/README.md) · [R3 原案保护源码](lceda-pcb/scripts/rescue.py) · [本地位移与转向](lceda-pcb/scripts/nudge.py) · [回读比对](lceda-pcb/scripts/readback.py)

公开版省去第三方安装轮子、器件手册和本机绝对路径。需要芯片数据手册时请按对应型号向原厂获取。仓库包含示范、测试夹具及历史提示词。独立测评新模型时仅提供本次题面和允许共享的本次几何。
