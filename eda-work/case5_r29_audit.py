import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r'C:\Users\Administrator\Documents\Kimi\Workspaces\LR2012+PA（8W）+参赛\LR2012-PA-8W-Lora-Board')
NETFILE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'eda-work/case5_r31_power_shorts_fixed.net'
text = NETFILE.read_text(encoding='utf-8').replace('\r', '')
lines = text.splitlines()
components = {}
i = 0
while i < len(lines):
    if lines[i] == '[':
        block = []
        i += 1
        while i < len(lines) and lines[i] != ']':
            block.append(lines[i])
            i += 1
        fields = {}
        for j in range(0, len(block) - 1, 2):
            fields[block[j]] = block[j + 1]
        designator = fields.get('DESIGNATOR')
        if designator:
            components[designator] = fields
    i += 1
nets = {}
for match in re.finditer(r'^\(\n([^\n]+)\n(.*?)^\)$', text, re.M | re.S):
    name = match.group(1).strip()
    refs = [line.strip().split()[0] for line in match.group(2).splitlines() if line.strip()]
    nets[name] = refs

checks = []
def check(name, condition, detail):
    checks.append({'check': name, 'pass': bool(condition), 'detail': detail})

def refs_for(net):
    return set(nets.get(net, []))

counts = Counter()
for match in re.finditer(r'^DESIGNATOR\n([^\n]+)$', text, re.M):
    counts[match.group(1)] += 1
duplicates = {k: v for k, v in counts.items() if v > 1}
check('全主板位号唯一', not duplicates, duplicates)

mcu = {1:'P3V3',2:'PTT',3:'KEY_UP',4:'KEY_DOWN',5:'OSC_IN',6:'OSC_OUT',7:'NRST',8:'MCU-GND',9:'P3V3',10:'BAT_ADC',11:'BAT_STAT',12:'LED_GREEN',13:'LED_RED',14:'NSS_L',15:'SPI1_SCK',16:'SPI1_MISO',17:'SPI1_MOSI',18:'NSS_R',19:'BUSY_L',20:'BOOT1',21:'BUSY_R',23:'MCU-GND',24:'P3V3',25:'DIO5_R',26:'DIO6_R',27:'DIO7_R',28:'DIO8_R',29:'DIO7_L',30:'UART1_TX',31:'UART1_RX',32:'DIO8_L',33:'VBUS_SENSE',34:'SWDIO',35:'MCU-GND',36:'P3V3',37:'SWCLK',38:'NRESET_L',39:'NRESET_R',40:'DIO5_L',41:'DIO6_L',42:'OLED_SCL',43:'OLED_SDA',44:'BOOT0',45:'MOD_L_PWR_EN',46:'MOD_R_PWR_EN',47:'MCU-GND',48:'P3V3'}
for pin, net in mcu.items():
    ref = f'U7-{pin}'
    check(f'P4 {ref} -> {net}', ref in refs_for(net), sorted(refs_for(net)))

expected_connectors = {
    'J1':['MCU-GND','P3V3','BUSY_L','NSS_L','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_L'],
    'J2':['MCU-GND','MOD_L_3V6','MOD_L_7V2','DIO5_L','DIO6_L','DIO7_L','DIO8_L','MCU-GND'],
    'J8':['MCU-GND','P3V3','BUSY_R','NSS_R','SPI1_SCK','SPI1_MOSI','SPI1_MISO','NRESET_R'],
    'J9':['MCU-GND','MOD_R_3V6','MOD_R_7V2','DIO5_R','DIO6_R','DIO7_R','DIO8_R','MCU-GND'],
}
for designator, netlist in expected_connectors.items():
    for pin, net in enumerate(netlist, 1):
        ref = f'{designator}-{pin}'
        check(f'P5 {ref} -> {net}', ref in refs_for(net), sorted(refs_for(net)))
    for pin in (11, 12):
        ref = f'{designator}-{pin}'
        check(f'P5 {ref} 机械脚接地', ref in refs_for('MCU-GND'), sorted(refs_for('MCU-GND')))
for designator in ('J3','J4','J10','J11'):
    footprint = components.get(designator,{}).get('FOOTPRINT','')
    check(f'{designator} 为2.00mm封装', 'P2.00' in footprint or 'PH2.0' in footprint.upper(), footprint)
for designator, ant in (('J3','ANT_L'),('J10','ANT_R')):
    check(f'{designator}-1 -> {ant}', f'{designator}-1' in refs_for(ant), sorted(refs_for(ant)))
    for pin in (2,3,4):
        check(f'{designator}-{pin} 接地', f'{designator}-{pin}' in refs_for('MCU-GND'), sorted(refs_for('MCU-GND')))
for designator in ('J4','J11'):
    for pin in (1,2,3,4):
        check(f'{designator}-{pin} 接地', f'{designator}-{pin}' in refs_for('MCU-GND'), sorted(refs_for('MCU-GND')))
check('J12 中心信号脚', refs_for('ANT_L') == {'J3-1','J12-2'}, sorted(refs_for('ANT_L')))
check('J13 中心信号脚', refs_for('ANT_R') == {'J10-1','J13-2'}, sorted(refs_for('ANT_R')))
check('左右ANT完全独立', refs_for('ANT_L').isdisjoint(refs_for('ANT_R')) and 'ANT_L' in nets and 'ANT_R' in nets, {'ANT_L':sorted(refs_for('ANT_L')),'ANT_R':sorted(refs_for('ANT_R'))})
for designator in ('J12','J13'):
    for pin in (1,3):
        check(f'{designator}-{pin} 外壳接地', f'{designator}-{pin}' in refs_for('MCU-GND'), sorted(refs_for('MCU-GND')))

power_expected = {
    'MOD_L_7V2':{'Q4-8','J2-3','C45-1','C46-1'},
    'MOD_L_3V6':{'Q6-8','J2-2','C43-1','C44-1'},
    'MOD_R_7V2':{'Q8-8','J9-3','C49-1','C50-1'},
    'MOD_R_3V6':{'Q10-8','J9-2','C47-1','C48-1'},
}
for net, required in power_expected.items():
    check(f'{net} 开关/接口/去耦闭环', required <= refs_for(net), {'required':sorted(required),'actual':sorted(refs_for(net))})
for net in ('SPI1_SCK','SPI1_MOSI','SPI1_MISO'):
    required = {f'J1-{ {"SPI1_SCK":5,"SPI1_MOSI":6,"SPI1_MISO":7}[net] }',f'J8-{ {"SPI1_SCK":5,"SPI1_MOSI":6,"SPI1_MISO":7}[net] }'}
    check(f'{net} 两模块共享', required <= refs_for(net), sorted(refs_for(net)))
for c in ('C43','C44','C45','C46','C47','C48','C49','C50'):
    check(f'{c} 有封装及容值', bool(components.get(c,{}).get('FOOTPRINT')) and bool(components.get(c,{}).get('Value')), {'footprint':components.get(c,{}).get('FOOTPRINT'),'value':components.get(c,{}).get('Value')})

p5_single_pin = {net: refs for net, refs in nets.items() if len(refs) == 1 and re.match(r'^(J(?:[1-4]|8|9|1[0-3])|C(?:4[3-9]|50))-', refs[0])}
check('P5无单脚孤立网络', not p5_single_pin, p5_single_pin)

result = {
    'netlist': str(NETFILE),
    'componentCount': len(components),
    'netCount': len(nets),
    'checksPassed': sum(c['pass'] for c in checks),
    'checksTotal': len(checks),
    'failed': [c for c in checks if not c['pass']],
    'checks': checks,
}
out = ROOT / 'eda-work/case5_r29_netlist_audit.json'
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k != 'checks'}, ensure_ascii=False, indent=2))
if result['failed']:
    raise SystemExit(1)
