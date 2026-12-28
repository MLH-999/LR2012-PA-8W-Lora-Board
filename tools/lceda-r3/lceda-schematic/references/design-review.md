> RC30 联用版请优先看包根目录 START_HERE.md 及 RC30.md。下文保留旧版用例和接口背景。新增 TPS63020 部分拓扑检查、完整工程核对、丝印与铜区回读要求见新版手册。

# RC28.2　先查电路，再布线

## 给低成本模型的操作顺序

1. 查制造商资料，按准确型号、封装、脚号逐项写出用途及连接。配置脚要表明模式，禁用功能要写允许的接法。单脚网、NC、短接三者分开检查。先以符号库校验脚号，不能把器件位号或网络名当成功能凭证。
2. 在技能目录运行下列第一条命令。已有带哈希的计划可用第二条。两条均不连接编辑器。
3. BLOCKED 时读 designReview.findings 中的 pin、pinName、net、related 和 message。回到数据手册和原始规格，在 recipe 里修正有依据的问题，重新查新增器件的库几何，再复查。不可用假负载、改网名、删脚名或空 NC 绕过检查。
4. 正式出图前复核工作模式、元件值和额定值。纯排版回归允许保留问题，交付标注“仅布线演练”。若自定义电路超出规则能识别的范围，保留复核项及依据。

```powershell
python -X utf8 canonical/clean.py check --recipe recipe.json --inspect symbols.json
python -X utf8 canonical/clean.py check --plan design-01/plan.json
```

## 按输出决定下一步

| 字段或状态 | 含义 |
|---|---|
| check 返回 2，BLOCKED | 输入无效或存在未解决项。检查 reason 或 designReview.findings |
| check 返回 0，NO_PROFILE | 当前没有匹配的器件专用规则。需要自行核对原厂资料 |
| check 返回 0，NO_FINDINGS | 至少匹配一项专用规则，所查范围无发现。profiles 列出覆盖的器件 |
| draw / route / audit 返回 OFFLINE_OK | 图形及原有离线检查通过，另读 designReview.status |
| PASS_WITH_BLOCKED / COMPLETE_WITH_BLOCKED | 绘图检查通过，产品仍有阻塞项。不能标成可投板 |
| FAIL | 原有检查失败。电路阻塞不会覆盖执行失败 |

每次按当前计划重新计算，不采用输入文件中预填的结论。check 只做局部拓扑预检。几何、器件极性、布局、DRC 及实机回读仍沿用原流程。原理图单脚网仍会显示 NETNAME_SINGLETON。通用规则只将 U 位号上特定功能脚名的单脚网升级为复核项，包括 COMP、VISNS、VOSNS、ISNS±、CSG、SLOPE。测试点不因网名恰好叫 COMP 而被升级。多页引用需另查全工程。

正式结果查看 gate.json 的 acceptance 和 designReview。发现 ELEC_INCOMPLETE 时，ELECTRICAL_REVIEW_PASS 为 false，checks 中 scope 为 product 的检查单独表示设计阻塞。drawing_gate_pass 仅汇总绘图与原有基础检查。旧 elecaudit 子对象仅表示基础规则。result.json、DELIVERY.md、gate_summary.json 同步记录设计审查信息。不要仅根据进程退出码或 drawing_gate_pass 发布。

## LM5175 PWP 的核查依据

按 [TI LM5175 数据手册第 3、4 页](https://www.ti.com/lit/ds/symlink/lm5175.pdf#page=4) 对照 HTSSOP 引脚。桥臂的 D、S 方向参照 [典型应用](https://www.ti.com/lit/ds/symlink/lm5175.pdf#page=20)。规则通过 C181517 或 LM5175PWP 型号前缀识别，未知封装要求另行核对。

- 3 脚 VISNS 检测输入电容节点，12 脚 VOSNS 检测输出电容节点。两者同网会触发复核。
- 4 至 7 脚分别涉及工作模式、抖频、频率设置或同步、斜坡补偿。空白 NC 不足以说明配置。外部同步等特殊方案应核对具体条件。
- 9 脚 COMP 需要补偿网络。工具寻找通向 AGND 的串联 RC，不计算环路稳定性。还检查软启动、反馈分压、自举和旁路的典型路径。
- 13、14 脚 ISNS± 用于可选恒流功能。同网时提示该功能被禁用。15、16 脚 CSG、CS 用于 PWM 电流采样，两者同网会失去差分采样信号。
- 对直接由驱动脚连接且库内标明 G、D、S 的 Q 器件检查典型桥臂方向。带栅极电阻、特殊驱动或不同命名可能无法识别。

局限性包括复杂滤波、隔离地、多页、特殊位号和非标准反馈网络。识别电阻与电容依赖 R/C 位号及 1、2 脚，无法判断阻容值是否适合。未计算器件额定应力、磁件饱和、环路、温升、保护阈值等。任何输出均不能单独作为投板或通电依据。

## 离线复现

```powershell
python -X utf8 canonical/clean.py check --recipe examples/dense/lm5175/input.json --inspect examples/dense/lm5175/inspect.json
python -X utf8 tests/test_rc282_review.py
python -X utf8 examples/dense/replay.py --out dense-review-01
```

第一条预期退出 2。LM5175 示例刻意保留缺陷用于回归，不能用作选型或接线参考。其余两条验证阻塞逻辑和绘图能力。六张图中的两张 LM5175 应同时满足离线绘图成功、电路复核未通过。其余四张未匹配专用规则。
