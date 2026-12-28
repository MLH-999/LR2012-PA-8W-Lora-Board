> RC30 联用版请优先看包根目录 START_HERE.md 及 RC30.md。下文保留旧版用例和接口背景。新增 TPS63020 部分拓扑检查、完整工程核对、丝印与铜区回读要求见新版手册。

# 三种入口

在含 SKILL.md 的目录打开终端。Windows 验证环境为 Python 3.12、numpy 2.3.5、Shapely 2.2.0、立创专业版 CLI 4.1.128。已配置 Python 时只需要装依赖。演练仅调用本机离线格式检查，不读写打开的工程。用新的输出目录，失败后先检查原因。

## A　从无走线工程生成新的工程副本

```powershell
python -m pip install -r requirements.txt
python -X utf8 scripts/project.py --input examples/empty-tps.epro2 --plan examples/schematic.json --intent examples/intent.json --policy examples/automatic.json --out runs/auto-01
python -X utf8 scripts/pcb.py audit --run runs/auto-01/evidence
```

输入是专用练习副本。它已有原理图、器件、朝向、板框和示例丝印，没有原板的走线、过孔或铺铜。演练冻结的原理图使用测试身份，不能用于编辑器定位。正式使用时换成同一版本的四个真实输入。输出 PCB-RC29-DRAFT.epro2、project-report.json、document-check.json 和 evidence 文件夹。输入副本保持不变。

- `automatic.json` 仅锁定 U1、J1、J2 的坐标。packing.groups 每行给出待放位号、先放的锚点、相对方位 N/S/E/W 和既有封装角度。如 `["C2","C1","W",270]`。脚本按焊盘及本体外沿在该方向搜索，尝试多种空隙和侧移。先放热点附近的小器件，把锁定件作为障碍。排列顺序会影响结果。
- `project-policy.json` 是另一种输入。banks 每组写 from、offset、pitch、refs 和 angle。适合同向等距的电容排。也可用 candidates 显式提供可移动件的多个位置表。三种模式可比较。省略全部时沿用工程现有位置。
- 位置是 [x,y,逆时针角度]，距离一律 mm，y 向上，输入文件中的 mil 由程序转换。outline 为 [左,下,宽,高,圆角半径]，keepouts 为 [左,下,右,上] 的列表，两个铜层共同避让。body 是未旋转的宽高，按器件原点居中。检查是否覆盖引脚以外的外壳和装配空间。偏心连接器要另做机械校核。
- 对照 [样例](../examples/automatic.json) 修改 order、rules 和 weights。order 恰好列全所有命名网络。minWidth 是最小允许值，width 是未指定网络的起始宽度，widths 是逐网硬下限。preferred 是可加宽选项。gap 对异网铜生效，bodyGap 用于本体间距，edge 是边界退让。via 是外径，drill 是钻孔，annular 是最小环宽，viaPad 限制同网孔与孔或焊盘的边缘距离。noVia 限制网络换层。step 是求解网格。isolation 额外检查指定网对的平面投影距离。
- 步骤为检查网表和工程几何、试摆、按网序走线、宽度优化、独立重建连通、生成副本和研判。planHash 由 RC28 规则重算。对照板名、页、器件、立创编号、封装关联、每脚网名和 NC。工程中的原理图与外部 plan 的版本关系还需原理图 Gate 和人工复核。检查程序不会运行旧原理图执行器。
- 仅适配单 PCB 的未加密 epro2，板框为一条 R 矩形或圆角矩形，顶面器件，90° 倍数，双层，常规矩形焊盘、圆形通孔、有限的直边多边形。板内已有轨迹、孔、铺铜、填充或不认识的 PCB 对象会被拒绝。入板前确定封装朝向。原生写出阶段仅允许平移，会随动已有位号，保留原丝印文字。平面有禁区时不自动生成整面覆铜。板库内图形、阻焊、钢网、槽和孔公差仍需编辑器审查。
- 本工具从文件写出新副本，未调用在线导入，不会修改当前项目。CLI 检查器与导出版本不匹配时可能报告格式错误，保留报告核查，禁止静默忽略。例程补齐了显示选项和文本缺省项，未绘制新原理图。模板无需随用户的原包一起安装。

## B　沿用用户的 DSF 沙盒

在本机运行已保存的 14 器件案例，不依赖沙盒网页服务。路径可以替换为新一轮目录。

```powershell
$root = Join-Path $env:USERPROFILE 'Documents/Kimi/Workspaces/LR2012+PA（8W）+参赛/app/dsf/runs/tps-snapshot-repeat-1'
python -X utf8 scripts/pcb.py dsf --snapshot "$root/02-submitted-intents.json" --candidates "$root/03-candidates.json" --policy examples/dsf-policy.json --out runs/dsf-01
```

没有原始快照时用 `python -X utf8 scripts/pcb.py demo --case sandbox --out runs/dsf-02` 重放已提取的几何数据。两者比较的是同一组候选。使用同一次提交后的快照与候选，检查 sandboxId、revision 和 sourceRevision。DSF 的 apply 仅作用于沙盒。缺脚、未知工艺、没有确认板框、坐标轴与封装原点未配准时保留阻塞项。DSF 路径只生成模拟布线。spread 只在前一版失败时试排，按 anchor 和 factors 放大 movable 内器件的中心距离，之后重新验距与走线。

## C　从 RC28 或已有几何起步

先在 RC28 目录对当前已验收的真实 plan 运行 `python -X utf8 canonical/plan_tool.py pcb-intent --plan plan.json --out intent.json`。不要把图纸坐标当 PCB 位置。已具备实测几何的用法如下。

```powershell
python -X utf8 scripts/pcb.py route --board examples/tps63020.json --plan examples/schematic.json --intent examples/intent.json --template examples/blank.epcb2 --attempts 2 --out runs/bank-01
```

独立几何试算只需 --board 和 --out。正式生成项目首选入口 A。模板必须匹配 templateHash、footprintIds、板框和网络。严禁手改哈希消除错误。若实测封装不同，应重新提取。

## 如何读结果

- trials.json 记录候选、尝试序号、网序、失败原因或评分。编号从 0 开始。硬性检查通过后，代价为总线长加每孔 5、每段 0.25，再加关键网络加权长度。该代价只用于同一任务内部排序。--attempts 为每个候选最多尝试的网序数，1 到 4。失败时可提前布阻塞网络。搜索有次数上限，NO_PATH 不能证明数学上无路。
- route.json 的 tracks 格式为 [网名,层,x1,y1,x2,y2,线宽]，vias 为 [网名,x,y,钻孔,外径]。1 是顶层，2 是底层。placement 为最终位置表。preview.svg 两层共用同一视向，底层为透视，无镜像。DSF 仅画器件局部范围。
- geometry.json 的 narrowLength 是低于该网最大首选宽度的线段总长。包括细信号分支，需要区分主电流路径。铜线长度按各层中心线相加。未将铺铜边界当成已连接铜面。
- NO_PORT 核对网格、焊盘朝向和线宽。NO_PATH 先查初始出口和目标出口，必要时增大元件间距。OPEN 列出分离的焊盘组。SHORT 或 CLEARANCE 中 ~T0、~V0 对应 tracks、vias 下标。STALE 表示已归档内容发生变化。修改后新建一次运行。
