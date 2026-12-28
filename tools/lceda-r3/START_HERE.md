# 立创 EDA 联用包 RC30.2-R3

先读 [R3 摆位失败后按组重排](R3.md)。只在允许重新排布和试布时使用 rescue。先记录原案，辅助结果单列。

先读 [R2 独立试跑](R2.md)，了解封装外包框、位号检查、超预算提示和可选的局部微调。

先读 [R1 操作与验收](R1.md)。独立新工程采用本轮首份完整基准，在线画布写线仅限新空白页试用。


独立设计优先读 [RC30.2 实操](RC302.md)。保留首版约束。用 localrails 处理公共网跨区交叉，适用的双层升降压先用 cluster，再 screen 和 handoff。其余拓扑按通用流程。

**独立设计测试请先读 [INDEPENDENT.md](INDEPENDENT.md)，复制 [PROMPT-INDEPENDENT.txt](PROMPT-INDEPENDENT.txt)，跳过下方离线示例及指定模板。** 下面的流程面向允许参考样例的项目。新版通用工程名为 PCB-RC30.2-DRAFT.epro2。

把整个 LCEDA-Combo 目录交给可以操作本机终端和立创 EDA 的模型，复制 [PROMPT.txt](PROMPT.txt)。先读 [RC30 工程检查手册](RC30.md)。推荐先跑 showcase 校验工具，然后新建独立工程。它只使用测试图框，不能生成真实编辑器证据。

## 在本机准备环境

从本文件所在目录打开 PowerShell。下列命令只影响当前进程。其他电脑把 Python 和 CLI 改成当地路径。依赖见两个 SKILL.md 与 lceda-pcb/requirements.txt，公开版使用当前 Python 环境，请先运行 python -m pip install -r requirements.txt。首次演练需要可写目录。不要将安装目录下的 EDA 桌面主程序误作 CLI。

```powershell
$root = (Get-Location).Path
$py = (Get-Command python).Source
$cli = (Get-Command lceda-pro).Source
$env:LCEDA_CLI = $cli
$env:Path = (Split-Path $cli) + ';' + (Split-Path $py) + ';' + $env:Path
$env:PYTHONUTF8 = '1'
& $py -c "import numpy,PIL"
& $cli session list
```

## 一次离线演练

```powershell
& $py handoff.py showcase --out runs/showcase01
& $py lceda-pcb/scripts/launch.py test30
```

打开 runs/showcase01/sch/preview.svg、pcb/evidence/top.svg、bottom.svg、trials.json、quality.json、legend.json 和 handoff.json。三种摆放中第一种会因 C3 和 U1 的库丝印间隙不足被淘汰，另两种通过。生成 pcb/GPT-TPS-RC30.epro2，内部带有已配好的测试原理图页及封装，脚本重新绘制离线 plan、校验其与内置图页的一致性、布线并输出新工程。它不会连接 GUI。不要把这个测试工程当作你的实板。原 demo 和旧 recipe 仅供历史回归，不用于新任务。

## 正式设计

1. 按 [原理图技能](lceda-schematic/SKILL.md) 和 [操作说明](lceda-schematic/references/workflow.md) 实画。用本次新建空白页的会话、实测图框和库几何。以原理图技能目录为工作目录时，将真实输出放在联用包根目录的 runs/job01 下，使用绝对路径或对应的 ../runs/job01。此处约定 design/plan.json 是准备写入的计划，sch-run 是 run_eda.py 的 --out 目录。检查真实 gate、result、截图、回读、DRC 和设计审查。若执行器调整过排版，选用 sch-run/板名/effective-plan.json，以实际验收的 planHash 为准。
2. **在编辑器内从已验收原理图更新关联 PCB。** 在工程副本检查引脚焊盘映射、极性、网络、封装、层数与结构。建立一块矩形或圆角矩形双层板，先确定顶面元件的朝向，导出无走线、过孔和覆铜的单 Board 整工程 blank.epro2，须含一页已画好的图及其关联 PCB。不要仅导出 PCB。默认只平移，rotateRefs 中的未锁定器件允许 90° 倍数旋转。原理图坐标不能用作 PCB 坐标。
3. 读 [PCB 技能](lceda-pcb/SKILL.md)、[摆放方法](lceda-pcb/references/design.md)、[策略接口](lceda-pcb/references/interface.md)。参照 lceda-pcb/examples/automatic.json 的字段，自行按实板重写 policy.json。配置 quality 与 legend，参考 RC30.md。特别检查以 mm 表示的外形、各元件本体、固定件、禁区、网络全集、线宽、孔和间距。不能照搬样例数字。射频、功放、受控阻抗和高速设计超出本工具验证范围。
4. 回到联用包根目录，按实际文件名运行。--sch-run 指向含 gate_summary.json 的目录。--attempts 是每个 PCB 摆放候选的网序尝试次数，取 1 至 4。摆放候选由 policy 决定。

```powershell
Set-Location $root
& $py archive_check.py --file runs/job01/blank.epro2 --plan runs/job01/design/plan.json
& $py handoff.py project --plan runs/job01/design/plan.json --sch-run runs/job01/sch-run --input runs/job01/blank.epro2 --policy runs/job01/policy.json --out runs/job01/layout-01 --attempts 4
```

默认需要 COMPLETE。核对原理图中仅有 ATTRMATCHCODE 样式警告，且所有检查包括逐脚网表均通过后，才可在命令后加 --allow-attr-style。保留警告和原始状态，绝不抹掉 DRC。脚本逐项匹配实画记录与两个工程快照，拒绝无原理图、实际导线为空、页 ID 不符、封装与网络不符等情况。检查范围详见 RC30.md。只接受本次实画生成的输入。

5. 查看 layout-01/pcb/project-report.json 的 project 字段找到候选。核查 document-check.json 与 evidence 内的 trials、geometry、route、top.svg、bottom.svg、quality、legend。修正后必须换新目录复跑。
6. **回到编辑器，将候选导入独立工程，重铺铜并做整板 DRC。** 复核丝印、极性、机械方向、3D、地回流、飞线与 DRC。按 [真实回读说明](lceda-pcb/references/review.md) 核对当前副本的三个 ID。用本次实际 ID 赋值 $sid、$projectUuid、$pcbUuid，再执行下列只读检查。

```powershell
& $py lceda-pcb/scripts/launch.py readback --session "$sid" --project "$projectUuid" --pcb "$pcbUuid" --run runs/job01/layout-01/pcb/evidence --out runs/job01/live-01
```

交付两份工程阶段的截图及证据。若支持的 CLI 没有编辑器同步或导入能力，可由具有桌面操作能力的本地智能体完成。若当前模型无法操作编辑器，报告具体缺失步骤。不能用离线通过、文件格式检查或旧工程结果代替真实 DRC。
