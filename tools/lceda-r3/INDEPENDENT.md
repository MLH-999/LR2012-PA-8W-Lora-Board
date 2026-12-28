# RC30.2-R3 独立设计

先读 [R3 摆位失败后按组重排](R3.md)。只在允许重新排布和试布时使用 rescue。先记录原案，辅助结果单列。

先读 [R2 独立试跑](R2.md)。只给独立模型本轮题面。原始提案、局部微调和人工改版分别记录。

先读 [R1 操作与验收](R1.md)。独立新工程采用本轮首份完整基准，在线画布写线仅限新空白页试用。


独立设计优先读 [RC30.2 实操](RC302.md)。保留首版约束。用 localrails 处理公共网跨区交叉，适用的双层升降压先用 cluster，再 screen 和 handoff。其余拓扑按通用流程。

给模型 PROMPT-INDEPENDENT.txt，另附本次目标。从联用包根目录运行。安装和原理图操作见 START_HERE.md，独立测试跳过该文档的示例演练和专用模板。不要读取历史成功坐标或复制旧工程。旧版 PROMPT.txt 用于允许指定示例的演练。

## 先挑角度再布线

- 不以封装的名义角度推断优劣。比较 U 的 VIN、VOUT 和 J 的实际端点是否同侧。连接器锁定后，可在受控的新副本试两种芯片朝向，各自导出当前真实 blank。禁止绕过锁定。电感等两端器件的 angles 会比较四个角度到芯片同网焊盘的直线距离和交叉，结果仅是建议。切换角度必须重新检查。
- 先用第一颗滤波电容的电源端对齐功率脚，地端留出下地通道。电容组等间距，给控制端预留走线出口。不能把接口到储能电容距离当芯片到第一颗输入电容的距离。
- 用本次数据编写策略，字段见 RC30.md 与 lceda-pcb/references/interface.md。quality.near 使用 [焊盘键,焊盘键,最大中心距mm]。门槛由当前设计决定。TPS63020 DSJ 要求输入、输出、VINA 各有一项独立电容距离约束。quality.neck 的线宽阈值要大于允许最小线宽，否则不会检出任何窄线。禁止因摆件失败事后取消限制。
- 旋转须在 rotateRefs 中显式允许，锁定元件不能靠声明解锁。screen 对同一个候选一次列出全部需要旋转的器件。候选重合时跳过重复项。几何、丝印外框、固定文字、距离与排列预检失败即省去网格寻路。探测过孔位置时提前避开库丝印。

## 命令

在 PowerShell 中按 START_HERE.md 设置 $py、CLI 和依赖。下例 $w 指本次任务目录，按真实路径修改。每次输出目录必须为空。首轮策略必须包括实测外形、板框、规则、完整保护项、候选、丝印以及必要的 keepouts。脚本不改输入文件。

~~~powershell
$w = 'runs/job01'
& $py archive_check.py --file "$w/blank.epro2" --plan "$w/design/plan.json"
& $py lceda-pcb/scripts/launch.py screen --input "$w/blank.epro2" --policy "$w/policy.json" --out "$w/screen-01"
$first = "$w/screen-01/board.json"
Get-FileHash -LiteralPath $first
~~~

查看 screen-01/screen.json 的 blockers、warnings 和 placements。READY 只说明静态筛选通过。若第一批摆位全失败，但首版约束与封装已正确，保留首份 board.json，继续改摆位。若首份输入有错误，记录更正原因并重新建立基准，不得靠重建基准消除真实限制。已有较早的合格 board.json 可直接作为 $first。保留在不可混淆的运行目录，避免误覆盖。

~~~powershell
& $py lceda-pcb/scripts/launch.py screen --input "$w/blank.epro2" --policy "$w/policy.json" --baseline $first --out "$w/screen-02"
& $py handoff.py project --independent --baseline $first --plan "$w/design/plan.json" --sch-run "$w/sch-run" --input "$w/blank.epro2" --policy "$w/policy.json" --attempts 4 --out "$w/layout-01"
~~~

后续每次传相同 $first，核对哈希。只有审查通过且仅含 ATTRMATCHCODE 样式警告才追加 --allow-attr-style。严格模式会拒绝 powerCell、缺失基准及部分保护项退化。对比内容包括元件、焊盘、封装丝印、关键规则、near、rows、neck 和 maxLength。基准不证明输入在电气上正确，也不证明模型没读过历史文件。文件来自谁、版本及约束是否适当均要留证。

## 通用路由器新增可选项

在 rules 内按当前网名配置，不是器件专用模板。建议先使用默认值，观察输出后按问题打开。

- reserveRails 取 true 时，在走 plane 网络前先按 preferred 放宽已完成的线路，避免后续地线占去主供电通道。须先排好 order，通常把 plane 放在最后。过早放宽也可能封路。
- throughWidth 按网给出通孔附近期望预留宽度，单位 mm。对非本网络的通孔及贯通禁区保留较宽路径。实际宽度需看审计。
- trunkPins 按网给出优先接入的真实焊盘键数组，例如先连滤波电容、连接器，再连小电流上拉。起点仍优先核心器件。
- groundTopPenalty 在 0 到 20 之间，提高地网顶层路径代价。默认 0。较大值倾向下层但可能增加换层。禁过孔清单 noVia 只给确实要求同层的网。

## 保存和验收

- 统计 trials.json 的记录总数、按目录和 candidate 分组的摆位条目数、stage=route 的实际尝试次数、最终存在 project-report.json 且通过审计的工程数。不要按最大目录号统计。报告中注明计时包含哪些阶段。
- 先重铺已有地铜。readback 新增 planePaths，从实际图元读取轮廓，核对边界起点、宽高和圆角。只支持包内自动矩形轮廓，精度 0.004 mm。缺字段、非矩形或重编码成折线均保守阻塞。旧 readback 缺路径时不能反推实际铜区的位置。非空填充也可能是不完整铜区。查看重铺后的真实截图并复核回流、孤岛、热焊盘。
- 若真实工程与导出工程使用不同封装丝印、板框、覆铜路径或网表，分别报告。编辑器内 DRC 为零无法代替文件复核。重新导出保存后的完整工程，检查关联、逐脚网表和真实布线。机械、偏压容量、负载、温升和电磁兼容均需另行验证。
- 回归命令依次执行 python lceda-pcb/scripts/launch.py test、test30、test301。后两项使用旧测试数据，独立盲测时交给验收者在隔离目录执行。
