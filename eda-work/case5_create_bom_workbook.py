from pathlib import Path
from collections import defaultdict
from datetime import datetime
import json
import math
import re
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import FormulaRule, CellIsRule
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tests' / 'case5_mainboard' / 'LR2012_Handheld_Mainboard_BOM_供货核查.xlsx'
components = json.loads((ROOT / 'eda-work/case5_mainboard_components.json').read_text(encoding='utf-8'))
candidates = json.loads((ROOT / 'eda-work/case5_passive_candidates.json').read_text(encoding='utf-8'))
supply = json.loads((ROOT / 'eda-work/case5_mainboard_lcsc_supply.json').read_text(encoding='utf-8'))
reopen = json.loads((ROOT / 'eda-work/case5_r37_online_reopen.json').read_text(encoding='utf-8'))
netaudit = json.loads((ROOT / 'eda-work/case5_r29_netlist_audit.json').read_text(encoding='utf-8'))

page_of = {}
for page, data in reopen['after'].items():
    for part in data['parts']:
        page_of[part['designator']] = page

def candidate_key(r):
    return f"{r['device']}|{r['value']}|{r['footprint']}"

unresolved_notes = {
    'R9': '0.5Ω/0603 电流采样：需确认功率、精度和温漂后选型。',
    'C3': '22µF/0603 位于 3S 电池侧：需 ≥25V 并核查 DC Bias，不能用普通低耐压料替代。',
    'C4': '22µF/0603 位于 3S 电池侧：需 ≥25V 并核查 DC Bias，不能用普通低耐压料替代。',
    'R24': '35.0kΩ 1%/0603 为 3V6 反馈电阻：需选定精确阻值并复核输出。',
    'C15': '22µF/1206/25V X7R：需选定可采购料号并核查有效电容。',
    'C16': '22µF/1206/25V X7R：需选定可采购料号并核查有效电容。',
}

records = []
for r in components:
    d = r['designator']
    original = r.get('lcsc') or ''
    candidate = candidates.get(candidate_key(r), '')
    code = original or candidate
    is_nc = str(r.get('value', '')).upper() == 'NC'
    if is_nc:
        binding = 'NC不采购'
    elif original:
        binding = 'EDA已绑定'
    elif candidate:
        binding = '候选未回写EDA'
    else:
        binding = '未选型'
    item = supply.get(code, {}) if code else {}
    status = item.get('status', '') if code else ''
    cycle = item.get('productCycle') or ''
    stock = item.get('stockNumber')
    if is_nc:
        procurement = '不采购'
    elif not code:
        procurement = '未选型'
    elif status != 'ok':
        procurement = '接口未核验'
    elif cycle == 'stop_product':
        procurement = '停产'
    elif not stock:
        procurement = '缺货'
    else:
        procurement = '有库存'
    notes = []
    if d in unresolved_notes:
        notes.append(unresolved_notes[d])
    if d == 'R5':
        notes.append('与 R17 真实电池 NTC 方案冲突，量产前必须二选一并重新核对充电温度保护。')
    if d == 'R17':
        notes.append('真实电池 NTC 方案与 R5=51K 禁用温度检测配置冲突，需确定装配方案。')
    if binding == '候选未回写EDA':
        notes.append('仅为采购候选，尚未回写 EDA 器件库绑定；下单前核对耐压、精度、介质和 DC Bias。')
    if procurement == '接口未核验':
        notes.append('LCSC 商品详情接口未返回有效产品，可能为自定义/失效料号，必须替换或人工复核。')
    elif procurement == '缺货':
        notes.append('本次实时库存为 0，不能据此下达完整生产采购。')
    elif procurement == '停产':
        notes.append('平台生命周期为 stop_product，需更换量产料号。')
    records.append({**r, 'page': page_of.get(d, ''), 'original_lcsc': original, 'lcsc_final': code,
                    'binding': binding, 'supply': item, 'procurement': procurement, 'notes': ' '.join(notes)})

# NC 不进入采购汇总；其他位号按最终料号或未选型规格组合并。
groups = defaultdict(list)
for r in records:
    if r['procurement'] == '不采购':
        continue
    key = r['lcsc_final'] if r['lcsc_final'] else 'UNRESOLVED|' + candidate_key(r)
    groups[key].append(r)

def natural_key(text):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', text)]

group_rows = []
for key, rows in groups.items():
    rows.sort(key=lambda x: natural_key(x['designator']))
    first = rows[0]
    item = first['supply']
    code = first['lcsc_final']
    group_rows.append({
        'key': key,
        'code': code,
        'binding': 'EDA已绑定' if all(r['binding'] == 'EDA已绑定' for r in rows) else ('候选未回写EDA' if code else '未选型'),
        'value': first['value'],
        'device': first['device'],
        'mpn': item.get('productModel') or first.get('mpn') or first['device'],
        'brand': item.get('brandNameEn') or first.get('manufacturer') or '',
        'footprint': item.get('encapStandard') or first.get('supplier_footprint') or first.get('footprint') or '',
        'refs': ', '.join(r['designator'] for r in rows),
        'qty': len(rows),
        'stock': item.get('stockNumber') if code else None,
        'cycle': item.get('productCycle') or '',
        'moq': item.get('minBuyNumber') if code else None,
        'split': item.get('split') if code else None,
        'data_status': item.get('status') if code else 'not_selected',
        'procurement': first['procurement'],
        'notes': ' '.join(dict.fromkeys(r['notes'] for r in rows if r['notes'])),
        'source_name': item.get('source_name') or '',
        'source_url': item.get('source_url') or '',
        'fetched_at': item.get('fetched_at') or '',
        'rows': rows,
    })
group_rows.sort(key=lambda g: natural_key(g['rows'][0]['designator']))

wb = Workbook()
wb.remove(wb.active)
accent = '1F4E78'
accent2 = 'D9EAF7'
grey = 'E7E6E6'
red = 'FCE4D6'
yellow = 'FFF2CC'
green = 'E2F0D9'
white = 'FFFFFF'
thin_grey = Side(style='thin', color='BFBFBF')

def setup(ws, title, subtitle, headers, widths):
    ws.sheet_view.showGridLines = False
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    c = ws.cell(1, 1, title)
    c.font = Font(name='Microsoft YaHei', size=16, bold=True, color=white)
    c.fill = PatternFill('solid', fgColor=accent)
    c.alignment = Alignment(vertical='center')
    ws.row_dimensions[1].height = 30
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    c = ws.cell(2, 1, subtitle)
    c.font = Font(name='Microsoft YaHei', size=9, color='666666')
    c.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[2].height = 34
    for col, h in enumerate(headers, 1):
        c = ws.cell(3, col, h)
        c.font = Font(name='Microsoft YaHei', size=10, bold=True, color=white)
        c.fill = PatternFill('solid', fgColor=accent)
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = Border(bottom=thin_grey)
    ws.row_dimensions[3].height = 30
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A4'
    ws.auto_filter.ref = f'A3:{get_column_letter(len(headers))}3'

def style_data(ws, start, end, cols):
    for row in ws.iter_rows(min_row=start, max_row=end, min_col=1, max_col=cols):
        for c in row:
            c.font = Font(name='Microsoft YaHei', size=9)
            c.alignment = Alignment(vertical='top', wrap_text=c.column in (8, 15, 16, 17, 18))
            c.border = Border(bottom=Side(style='hair', color='D9D9D9'))
    for r in range(start, end + 1):
        ws.row_dimensions[r].height = 30

# 位号明细
headers = ['序号','位号','页面','器件/值','原理图封装','原EDA LCSC','采购LCSC','绑定状态','制造商型号','品牌','单套用量','采购状态','风险/备注','Source Name','Source URL']
ws = wb.create_sheet('位号明细')
setup(ws, '手持发射机主板｜位号明细', '仅主板，不含 LR2012 射频模块、电池、OLED 模组及整机结构件。候选料号未回写 EDA。', headers,
      [7,10,18,24,34,16,16,18,28,22,11,14,58,20,48])
records.sort(key=lambda r: natural_key(r['designator']))
for i, r in enumerate(records, 1):
    item = r['supply']
    ws.append([i, r['designator'], r['page'], r['value'], r['footprint'], r['original_lcsc'], r['lcsc_final'], r['binding'],
               item.get('productModel') or r.get('mpn') or '', item.get('brandNameEn') or r.get('manufacturer') or '',
               0 if r['procurement'] == '不采购' else 1, r['procurement'], r['notes'], item.get('source_name') or '', item.get('source_url') or ''])
style_data(ws, 4, 3 + len(records), len(headers))
ws.auto_filter.ref = f'A3:O{3+len(records)}'
for status in ('未选型','接口未核验','缺货','停产'):
    ws.conditional_formatting.add(f'L4:L{3+len(records)}', FormulaRule(formula=[f'$L4="{status}"'], fill=PatternFill('solid', fgColor=red)))

# 采购 BOM
headers = ['序号','LCSC','绑定状态','器件/值','制造商型号','品牌','封装','位号','单套用量','实时库存(pcs)','生命周期','最小起订','包装增量','数据状态','采购结论','风险/备注','Source Name','Source URL','抓取时间']
ws = wb.create_sheet('采购BOM')
setup(ws, '手持发射机主板｜采购 BOM 与供货核查', '库存和价格只是抓取时刻快照，不是锁库存或报价承诺；“有库存”不等于满足量产。', headers,
      [7,15,18,24,30,22,18,36,11,15,14,11,11,13,14,58,20,48,25])
bom_row_of = {}
for i, g in enumerate(group_rows, 1):
    row = ws.max_row + 1
    bom_row_of[g['key']] = row
    ws.append([i, g['code'], g['binding'], g['value'], g['mpn'], g['brand'], g['footprint'], g['refs'], g['qty'],
               g['stock'], g['cycle'], g['moq'], g['split'], g['data_status'], g['procurement'], g['notes'],
               g['source_name'], g['source_url'], g['fetched_at']])
style_data(ws, 4, 3 + len(group_rows), len(headers))
ws.auto_filter.ref = f'A3:S{3+len(group_rows)}'
for r in range(4, 4 + len(group_rows)):
    ws.cell(r, 9).number_format = '0'
    ws.cell(r, 10).number_format = '#,##0'
    ws.cell(r, 11).alignment = Alignment(vertical='top')
for status in ('未选型','接口未核验','缺货','停产'):
    ws.conditional_formatting.add(f'O4:O{3+len(group_rows)}', FormulaRule(formula=[f'$O4="{status}"'], fill=PatternFill('solid', fgColor=red)))
ws.conditional_formatting.add(f'O4:O{3+len(group_rows)}', FormulaRule(formula=['$O4="有库存"'], fill=PatternFill('solid', fgColor=green)))

# 阶梯价格原始数据
price_rows = []
for g in group_rows:
    item = g['rows'][0]['supply']
    for p in item.get('productPriceList') or []:
        price = p.get('currencyPrice')
        if price is None:
            continue
        price_rows.append([g['code'], int(p.get('ladder') or 0), float(price), p.get('currencySymbol') or '￥',
                           item.get('fetched_at') or '', item.get('source_name') or 'LCSC Electronics', item.get('api_url') or item.get('source_url') or ''])
price_rows.sort(key=lambda x: (x[0], x[1]))
ws = wb.create_sheet('阶梯价格')
headers = ['LCSC','阶梯起点(pcs)','含税单价(CNY)','币种符号','抓取时间','Source Name','Source URL']
setup(ws, 'LCSC 阶梯价格原始数据', '由商品详情接口抓取，币种字段为 CNY；成本页按采购数量选择不超过采购量的最高阶梯。', headers, [16,18,18,12,25,22,70])
for row in price_rows:
    ws.append(row)
style_data(ws, 4, 3 + len(price_rows), len(headers))
ws.auto_filter.ref = f'A3:G{3+len(price_rows)}'
for r in range(4, 4 + len(price_rows)):
    ws.cell(r, 3).number_format = '¥0.000000'
price_end = 3 + len(price_rows)

# 套数成本：公式引用采购BOM和阶梯价格，不把Python计算值写死为结果。
ws = wb.create_sheet('套数成本')
headers = ['序号','LCSC','位号','单套用量','套装数','净需求(pcs)','采购量(pcs)','适用阶梯(pcs)','单价(CNY)','小计(CNY)','库存判断','绑定状态','成本完整性','Source Name','Source URL'] + [f'阶梯{i}数量' for i in range(1,7)] + [f'阶梯{i}单价' for i in range(1,7)]
setup(ws, '1／10／100／1000 套采购需求与可核验成本', '采购量按最小起订与包装增量向上取整；无有效价格的行小计留空，因此汇总仅为已核验部分成本，不是整机成本。', headers,
      [7,15,34,11,10,14,14,16,15,16,14,18,16,20,55] + [12]*12)
cost_row = 4
scenario_rows = {1: [], 10: [], 100: [], 1000: []}
for g in group_rows:
    b = bom_row_of[g['key']]
    for sets in (1, 10, 100, 1000):
        r = cost_row
        scenario_rows[sets].append(r)
        ws.cell(r, 1, f"='采购BOM'!A{b}")
        ws.cell(r, 2, f"='采购BOM'!B{b}")
        ws.cell(r, 3, f"='采购BOM'!H{b}")
        ws.cell(r, 4, f"='采购BOM'!I{b}")
        ws.cell(r, 5, sets)
        ws.cell(r, 6, f'=D{r}*E{r}')
        ws.cell(r, 7, f'=IF(B{r}="",0,CEILING(MAX(F{r},\'采购BOM\'!L{b}),MAX(1,\'采购BOM\'!M{b})))')
        ws.cell(r, 8, f'=IF(G{r}=0,0,IFERROR(LOOKUP(G{r},P{r}:U{r}),0))')
        ws.cell(r, 9, f'=IF(G{r}=0,"",IFERROR(LOOKUP(G{r},P{r}:U{r},V{r}:AA{r}),""))')
        ws.cell(r, 10, f'=IF(I{r}="","",G{r}*I{r})')
        ws.cell(r, 11, f'=IF(B{r}="","未选型",IF(\'采购BOM\'!J{b}="","未核验",IF(\'采购BOM\'!J{b}>=F{r},"足够","不足")))')
        ws.cell(r, 12, f"='采购BOM'!C{b}")
        ws.cell(r, 13, f'=IF(I{r}="","缺有效价格","已计价")')
        ws.cell(r, 14, f"='采购BOM'!Q{b}")
        ws.cell(r, 15, f"='采购BOM'!R{b}")
        tiers = sorted([(int(p.get('ladder') or 0), float(p['currencyPrice'])) for p in g['rows'][0]['supply'].get('productPriceList') or [] if p.get('currencyPrice') is not None])
        for tier_index, (ladder, unit_price) in enumerate(tiers[:6]):
            ws.cell(r, 16 + tier_index, ladder)
            ws.cell(r, 22 + tier_index, unit_price)
        cost_row += 1
style_data(ws, 4, cost_row - 1, len(headers))
ws.auto_filter.ref = f'A3:O{cost_row-1}'
for col in range(16, 28):
    ws.column_dimensions[get_column_letter(col)].hidden = True
for r in range(4, cost_row):
    ws.cell(r, 9).number_format = '¥0.000000'
    ws.cell(r, 10).number_format = '¥#,##0.00'
for col in ('K','M'):
    ws.conditional_formatting.add(f'{col}4:{col}{cost_row-1}', FormulaRule(formula=[f'OR(${col}4="不足",${col}4="未核验",${col}4="未选型",${col}4="缺有效价格")'], fill=PatternFill('solid', fgColor=red)))

# 风险与未决
ws = wb.create_sheet('风险与未决')
headers = ['序号','级别','类别','位号/范围','问题','影响','必须执行的动作','当前状态','证据/来源']
setup(ws, '量产阻塞项与工程未决项', '以下项目未关闭前，不得宣称“物料齐全、满足量产”或直接下发整机生产。', headers, [7,11,18,28,56,42,58,16,45])
risks = []
for g in group_rows:
    if g['procurement'] != '有库存':
        risks.append(['阻塞','采购/选型',g['refs'],f"{g['value']}：{g['procurement']}；{g['notes']}",'无法形成完整采购清单或完整成本。',
                      '选择可购买替代料，核对电气参数与封装；候选确认后再回写 EDA/BOM。','未关闭',g['source_url'] or 'eda-work/case5_mainboard_components.json'])
    elif g['binding'] == '候选未回写EDA':
        risks.append(['重要','候选确认',g['refs'],'采购候选尚未回写 EDA；原理图部分通用件未完整指定耐压/介质/精度。',
                      '直接下单可能出现耐压、DC Bias 或精度不满足。','工程师确认商品参数与电路位置后回写绑定并复核。','未关闭',g['source_url']])
risks.extend([
    ['阻塞','充电安全','R5 / R17 / 电池NTC','R5=51K 禁用温度检测配置与 R17 真实电池 NTC 不能同时作为两种方案依赖。','错误装配可能失去电芯过温/低温充电保护。','确定真实 NTC 的 B 值、温度点及匹配电阻；按唯一装配方案修改原理图和 BOM。','未关闭','docs/IP2326_datasheet.pdf；tests/case5_mainboard/design_review.md'],
    ['阻塞','视觉验证','P5_MODULES','PNG 导出接口两次 REQUEST_TIMEOUT，PIL.ImageGrab 也失败；已完成原点坐标和网表检查，但没有最终视觉截图。','不能排除非共原点的符号图形/文字重叠。','在嘉立创EDA中人工打开 P5 检查文字、符号和旗标；保留人工检查记录。','待人工','eda-work/case5_r37_online_reopen_audit.json'],
    ['重要','供货规模','U7 / STM32F103C8T6','本次库存仅 87 pcs。','不足以支持 100 套及以上的单套用量采购，且库存会变化。','小批可评估；100/1000 套必须另找渠道或替代供货并重新询价。','未关闭',supply.get('C8734',{}).get('source_url','')],
    ['重要','成本边界','整机','本工作簿只包含主板贴装器件；不含两块射频模块、电池组、OLED、天线、衰减器/假负载、结构件、PCB、贴装费和测试费。','汇总金额不能当作整机成本。','后续汇总各子 BOM 与制造/测试报价。','说明项','tests/case5_mainboard/design_review.md'],
    ['重要','验证边界','主板','原理图 ERC=0 和 131 项网表断言通过，不代表 PCB、电源完整性、热、EMC 或射频性能已验证。','仍需 Layout、样机、电源与发射测试闭环。','完成主板 PCB 评审及样机测试后再做量产判定。','说明项','eda-work/case5_r29_netlist_audit.json'],
])
for i, row in enumerate(risks, 1):
    ws.append([i] + row)
style_data(ws, 4, 3 + len(risks), len(headers))
ws.auto_filter.ref = f'A3:I{3+len(risks)}'
ws.conditional_formatting.add(f'B4:B{3+len(risks)}', FormulaRule(formula=['$B4="阻塞"'], fill=PatternFill('solid', fgColor=red)))

# 汇总封面最后创建，再移到首位。
ws = wb.create_sheet('核查汇总', 0)
ws.sheet_view.showGridLines = False
ws.merge_cells('A1:H1')
ws['A1'] = 'LR2012 手持发射机主板｜BOM 与供货核查'
ws['A1'].font = Font(name='Microsoft YaHei', size=18, bold=True, color=white)
ws['A1'].fill = PatternFill('solid', fgColor=accent)
ws['A1'].alignment = Alignment(vertical='center')
ws.row_dimensions[1].height = 34
ws.merge_cells('A2:H2')
ws['A2'] = '结论：当前不满足完整量产采购。成本公式只汇总具有效价格的物料，不包含未选型、缺货、接口未核验、射频模块及制造测试费用。'
ws['A2'].font = Font(name='Microsoft YaHei', size=11, bold=True, color='9C0006')
ws['A2'].fill = PatternFill('solid', fgColor=red)
ws['A2'].alignment = Alignment(wrap_text=True, vertical='center')
ws.row_dimensions[2].height = 44
for col, width in zip('ABCDEFGH', [26,20,20,14,18,18,18,20]):
    ws.column_dimensions[col].width = width
metrics = [
    ('主板位号数', len(records), '最终重开网表'),
    ('采购汇总行数', len(group_rows), '不含 R3/R6=NC'),
    ('EDA已绑定采购行', sum(g['binding']=='EDA已绑定' for g in group_rows), '原器件已有 LCSC'),
    ('候选未回写采购行', sum(g['binding']=='候选未回写EDA' for g in group_rows), '必须确认后回写'),
    ('未选型采购行', sum(g['procurement']=='未选型' for g in group_rows), 'R9/C3/C4/R24/C15/C16'),
    ('接口未核验采购行', sum(g['procurement']=='接口未核验' for g in group_rows), '商品接口无有效产品'),
    ('缺货采购行', sum(g['procurement']=='缺货' for g in group_rows), '实时库存为0'),
    ('停产采购行', sum(g['procurement']=='停产' for g in group_rows), 'stop_product'),
    ('重开网表断言', f"{netaudit['checksPassed']}/{netaudit['checksTotal']}", '147器件/99网络'),
]
ws['A4'] = '关键指标'; ws['A4'].font = Font(name='Microsoft YaHei', size=12, bold=True, color=accent)
for c, h in enumerate(['指标','数值','说明'], 1):
    ws.cell(5, c, h)
for i, row in enumerate(metrics, 6):
    for j, value in enumerate(row, 1):
        ws.cell(i, j, value)
ws['E4'] = '可核验部分成本（CNY）'; ws['E4'].font = Font(name='Microsoft YaHei', size=12, bold=True, color=accent)
for c, h in enumerate(['套装数','已计价小计','缺有效价格行','库存不足/未核验行','结论'], 5):
    ws.cell(5, c, h)
for idx, sets in enumerate((1,10,100,1000), 6):
    ws.cell(idx, 5, sets)
    ws.cell(idx, 6, f'=SUMIFS(\'套数成本\'!$J$4:$J${cost_row-1},\'套数成本\'!$E$4:$E${cost_row-1},E{idx})')
    ws.cell(idx, 7, f'=COUNTIFS(\'套数成本\'!$E$4:$E${cost_row-1},E{idx},\'套数成本\'!$I$4:$I${cost_row-1},"")')
    ws.cell(idx, 8, f'=COUNTIFS(\'套数成本\'!$E$4:$E${cost_row-1},E{idx},\'套数成本\'!$K$4:$K${cost_row-1},"不足")+COUNTIFS(\'套数成本\'!$E$4:$E${cost_row-1},E{idx},\'套数成本\'!$K$4:$K${cost_row-1},"未核验")+COUNTIFS(\'套数成本\'!$E$4:$E${cost_row-1},E{idx},\'套数成本\'!$K$4:$K${cost_row-1},"未选型")')
    ws.cell(idx, 9, '非完整成本')
    ws.cell(idx, 6).number_format = '¥#,##0.00'
ws.merge_cells('E11:I11'); ws['E11'] = '说明：缺有效价格行包括未选型、接口未核验和无报价物料；即使某行库存充足，也不代表整板可采购。'
ws['E11'].alignment = Alignment(wrap_text=True); ws.row_dimensions[11].height = 36
ws['A17'] = '工作表'; ws['B17'] = '用途'
sheet_index = [
    ('位号明细','147 个位号的最终采购料号、绑定状态和工程备注'),
    ('采购BOM','按料号/未选型规格合并的采购清单、库存和生命周期'),
    ('套数成本','1/10/100/1000 套需求、采购量、阶梯单价和小计公式'),
    ('阶梯价格','LCSC 商品接口原始阶梯价和来源'),
    ('风险与未决','量产阻塞项、NTC、截图和成本边界'),
]
for i, row in enumerate(sheet_index, 18):
    ws.cell(i, 1, row[0]); ws.cell(i, 2, row[1])
for row in ws.iter_rows(min_row=5, max_row=5, min_col=1, max_col=3):
    for c in row: c.fill = PatternFill('solid', fgColor=accent); c.font = Font(name='Microsoft YaHei', bold=True, color=white)
for row in ws.iter_rows(min_row=5, max_row=5, min_col=5, max_col=9):
    for c in row: c.fill = PatternFill('solid', fgColor=accent); c.font = Font(name='Microsoft YaHei', bold=True, color=white)
for c in ws[17]:
    if c.column <= 2: c.fill = PatternFill('solid', fgColor=accent); c.font = Font(name='Microsoft YaHei', bold=True, color=white)
for row in ws.iter_rows(min_row=1, max_row=24, min_col=1, max_col=9):
    for c in row:
        if c.row not in (1,5,17):
            c.font = Font(name='Microsoft YaHei', size=10, bold=c.font.bold, color=c.font.color)
        c.alignment = Alignment(vertical='center', wrap_text=True)
ws.freeze_panes = 'A5'

# 全工作簿页面与计算设置
for ws in wb.worksheets:
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_layout_view = False
    ws.sheet_view.zoomScale = 85
wb.calculation.fullCalcOnLoad = True
wb.calculation.forceFullCalc = True
wb.calculation.calcMode = 'auto'
OUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUT)

# 独立QA：从原始输入计算各场景可核验成本，供最终验证和记录。
def choose_price(code, qty):
    item = supply.get(code, {})
    tiers = [(int(p.get('ladder') or 0), float(p['currencyPrice'])) for p in item.get('productPriceList') or [] if p.get('currencyPrice') is not None]
    valid = [p for p in tiers if p[0] <= qty]
    return max(valid, key=lambda p: p[0])[1] if valid else None

qa = {'workbook': str(OUT), 'componentCount': len(records), 'procurementGroupCount': len(group_rows),
      'bindingCounts': {}, 'procurementCounts': {}, 'scenarios': {}}
for g in group_rows:
    qa['bindingCounts'][g['binding']] = qa['bindingCounts'].get(g['binding'], 0) + 1
    qa['procurementCounts'][g['procurement']] = qa['procurementCounts'].get(g['procurement'], 0) + 1
for sets in (1,10,100,1000):
    total = 0.0
    missing = 0
    insufficient = 0
    for g in group_rows:
        demand = g['qty'] * sets
        if not g['code']:
            order_qty = 0
        else:
            moq = g['moq'] or 0
            split = max(1, g['split'] or 1)
            order_qty = math.ceil(max(demand, moq) / split) * split
        price = choose_price(g['code'], order_qty) if order_qty else None
        if price is None:
            missing += 1
        else:
            total += order_qty * price
        if not g['code'] or g['stock'] is None or g['stock'] < demand:
            insufficient += 1
    qa['scenarios'][str(sets)] = {'verifiedPartialCostCNY': round(total, 6), 'missingPriceRows': missing, 'insufficientOrUnverifiedRows': insufficient}
qa['massProductionReady'] = False
qa['reasons'] = ['未选型或商品接口未核验', '多个物料零库存/停产', '充电NTC装配方案未关闭', '主板以外物料和制造测试费用不在本表']
(ROOT / 'eda-work/case5_bom_summary.json').write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(qa, ensure_ascii=False, indent=2))
print('Saved:', OUT)
