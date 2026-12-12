import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r'C:\Users\Administrator\Documents\Kimi\Workspaces\LR2012+PA（8W）+参赛\LR2012-PA-8W-Lora-Board')
text = (ROOT / 'eda-work/case5_r31_power_shorts_fixed.net').read_text(encoding='utf-8').replace('\r','')
lines = text.splitlines()
records = []
i = 0
while i < len(lines):
    if lines[i] == '[':
        block=[];i+=1
        while i < len(lines) and lines[i] != ']':
            block.append(lines[i]);i+=1
        fields={}
        for j in range(0,len(block)-1,2): fields[block[j]]=block[j+1]
        if fields.get('DESIGNATOR'):
            records.append({
                'designator':fields.get('DESIGNATOR',''),
                'value':fields.get('Value') or fields.get('Name') or fields.get('PARTTYPE',''),
                'device':fields.get('Device') or fields.get('PARTTYPE',''),
                'footprint':fields.get('FOOTPRINT',''),
                'supplier_footprint':fields.get('Supplier Footprint',''),
                'lcsc':fields.get('Supplier Part',''),
                'manufacturer':fields.get('Manufacturer',''),
                'mpn':fields.get('Manufacturer Part') or fields.get('PARTTYPE',''),
                'datasheet':fields.get('Datasheet',''),
                'add_into_bom':fields.get('Add into BOM',''),
            })
    i+=1
(ROOT/'eda-work/case5_mainboard_components.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
groups=defaultdict(list)
for r in records:
    key=(r['device'],r['value'],r['footprint'],r['lcsc'])
    groups[key].append(r['designator'])
missing=[{'device':k[0],'value':k[1],'footprint':k[2],'designators':v} for k,v in groups.items() if not k[3]]
summary={'componentCount':len(records),'groupCount':len(groups),'lcscBoundCount':sum(bool(r['lcsc']) for r in records),'missingLcscCount':sum(not r['lcsc'] for r in records),'missingGroups':missing}
(ROOT/'eda-work/case5_r33_bom_inventory.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
