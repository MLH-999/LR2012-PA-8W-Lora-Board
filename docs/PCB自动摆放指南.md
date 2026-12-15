# PCB 自动摆放：让 AI 把「外围器件」和主器件就近绑定

2026-12-14 · 在 555 呼吸灯工程上实测完成（已真实摆放，25 器件）

---

## 一、结论先行：**用官方 `autoLayout()`，不要手搓摆放算法**

立创EDA Pro **内置了连接性感知的自动布局**：

```javascript
await eda.pcb_Document.autoLayout();
// 返回 { success, totalComponentsCount, successComponentsCount, failedComponents, duration }
```

实测对比（同一块板，25 器件，指标 = 信号网络 HPWL，见第四节）：

| 方案 | 信号 HPWL | 相对原始 |
|---|---|---|
| 原理图导入后的原始摆放 | 18536 | — |
| 我手搓的力导向/局部优化（v4） | 13937 | −24.8% |
| **官方 `autoLayout()`** | **11463** | **−38.2%** |

官方比我的版本还好 **17.8%**，耗时 **14.8 秒**，25/25 器件成功，无失败。

**所以正确做法是**：`importChanges` 把原理图导进 PCB → `autoLayout()` 自动摆放 → 再手工微调关键器件（连接器位置、天线区、大电流回路）。

---

## 二、完整流程（可复制）

```javascript
// 1. 打开目标 PCB 并激活
const tab = await eda.dmt_EditorControl.openDocument(pcbUuid);
await eda.dmt_EditorControl.activateDocument(tab);

// 2. 从原理图导入器件与网络（空 PCB 首次导入）
await eda.pcb_Document.importChanges(undefined, true);

// 3. 自动摆放
const r = await eda.pcb_Document.autoLayout();
// r.success === true 才继续

// 4. 自动布线（可选）
await eda.pcb_Document.autoRouting();
```

### CLI 场景用作业模型

`autoLayout()` 会**阻塞**到结束、期间拿不到进度。CLI 建议用作业模型：

```javascript
const job = await eda.pcb_Document.startAutoLayout();   // 立即返回
// 轮询状态，或直接用 autoLayout() 并放大 CLI 超时（实测 15 秒级足够）
```

---

## 三、AI 画 PCB 的摆放规范（写给模型）

### 3.1 「外围器件就近」不是靠算法，是靠网络拓扑

真正决定「谁该挨着谁」的是**网络 fanout**：

| 网络类型 | fanout | 处理 |
|---|---|---|
| 去耦/旁路（C 到 GND+电源） | 2~3 | **必须紧贴芯片电源脚**（≤ 1mm） |
| 反馈、RC 定时节点 | 2~3 | 强绑定，优先缩短 |
| 指示 LED + 限流电阻 | 2 | 强绑定 |
| 电源轨（VCC/VBUS/VBAT） | 多 | 弱绑定，靠铺铜/粗线，不必挨着 |
| GND | 最多 | 不参与亲近性判断，靠地平面 |

**判断依据**：`fanout ≤ 10` 的网络算「信号网络」，只有信号网络决定绑定关系。
把 GPG/电源当成绑定依据，会把整个板子拉成一团（我第一版就是这么错的）。

### 3.2 绑定关系可以直接算出来给模型看

`pcb_cluster_place.py` 会输出「主器件 : 外围器件」的分组。本工程实测结果：

```
U2 (LMC555) : C3, C4, C5, R4, R5, R6, D1     <- 定时电容/定时电阻/去耦/LED
J1 (Type-C) : C1, R1, R2, R9, R10            <- 输入电容/CC下拉/指示限流
J2 (电池座) : C2, SW1                        <- 电池电容/电源开关
U1 (TP4056) : D2, D3                         <- 充电与充满指示灯
```

这正好对应电路逻辑：**定时 RC 跟着 555、CC 下拉跟着 Type-C、指示灯跟着充电芯片**。
模型可以先拿到这张表，再决定人工微调谁。

### 3.3 摆放顺序（重要）

```
1. 先固定机械/接口器件：连接器、Type-C、电池座、开关、安装孔
2. 再放主芯片（IC），靠近它的输入/输出接口
3. autoLayout 一把自动摆放其余
4. 手工把「去耦电容」推到芯片电源脚旁（这一步 autoLayout 做得不够紧）
5. 检查晶振/敏感模拟部分与功率回路的距离
```

---

## 四、度量方法：HPWL（务必只看信号网络）

```python
# 每个网络取所有成员器件的坐标外接矩形，累加 (宽 + 高)
def hpwl(pos, nets):   # nets 只含 fanout 2..10 的网络
    total = 0
    for net, ds in nets.items():
        xs = [pos[d][0] for d in ds]; ys = [pos[d][1] for d in ds]
        total += (max(xs)-min(xs)) + (max(ys)-min(ys))
    return total
```

**必须排除 GND/VCC 这类 rail**：它们本来就该走铺铜，把它们的 bbox 计入
会让指标被单个网络完全支配（实测：含 rail 时我的方案显示 +87%，
只看信号网络才是真实效果）。

---

## 五、我的失败记录（别重复）

写进文档是因为我踩了三次：

| 版本 | 做法 | 结果 |
|---|---|---|
| v1 | 环形聚类 + 大间距 | HPWL **+235%**（簇间距 5mm 太保守） |
| v2 | 按小网络权重选簇心 | 退化成 22 个单点簇，**+20.7%**，47 对重叠 |
| v3 | 星模型力导向 + 合法化 | **+97%**：尺寸估大 60%，初始网格比原布局宽 1.75 倍 |
| **v4** | **保值局部优化**（只接受让 HPWL 变小的移动） | **−24.8%**，0 新增重叠 ✅ |
| **官方** | `pcb_Document.autoLayout()` | **−38.2%** ✅✅ |

关键教训：

1. **尺寸估计错了，布局一定崩**。实测标定：0603 焊盘间距 59 单位 → 本体 159×80。
   PCB 坐标单位是 **0.01mm**（10µm）。
2. **不要从零摆放**。原理图导入的初始位置已经携带分组信息（HPWL 18536），
   从零开始很容易更差。
3. **保值优化**（每步只接受改进）是安全的下限方案；但既然有官方引擎，
   直接用官方。

---

## 六、相关 API 速查（PCB）

| 需求 | 接口 |
|---|---|
| 原理图 → PCB 导入 | `pcb_Document.importChanges(uuid?, force?)` |
| **自动布局** | `pcb_Document.autoLayout()` / `startAutoLayout()` |
| 自动布线 | `pcb_Document.autoRouting(props?)` |
| 布局 JSON 导出 | `pcb_ManufactureData.getAutoLayoutJsonFile(name)` |
| 布线 JSON 导出 | `pcb_ManufactureData.getAutoRouteJsonFileForJRouter(name)` |
| 器件读取 | `pcb_PrimitiveComponent.getAll()` |
| 器件焊盘 | `pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)` |
| 器件移动 | `pcb_PrimitiveComponent.modify(id, { x, y, rotation })` |
| 焊盘（含网络） | `pcb_PrimitivePad.getAll()` → `.net` |
| PCB DRC | `pcb_Drc.check(strict, ui, verbose)` |
| **截图** | `dmt_EditorControl.getCurrentRenderedAreaImage()` |
| 导出文件落盘 | `sys_FileSystem.saveFile(file)` |

---

## 七、当前工程状态

- 555 呼吸灯工程已生成 PCB（`PCB1`，uuid `ea237e5f941b7e71`）
- 25 器件 / 81 焊盘，网络与原理图一致
- 已执行 `autoLayout()`：信号 HPWL 18536 → **11463（−38.2%）**
- PCB DRC：1 条 `Connection Error`（未布线，属正常——飞线未连）

**下一步建议**：接 `autoRouting()` 自动布线，再看 DRC 收敛情况。

---

## 八、工具文件

| 文件 | 用途 |
|---|---|
| `pcb_cluster_place.py` | 绑定关系分析 + 保值局部优化（官方引擎的补充/兜底） |
| `_pcb_pins.json` | 从 PCB 采集的器件/焊盘/网络数据（工具输入格式示例） |
| `pcb-autolayout.png` | 官方自动布局结果截图 |
