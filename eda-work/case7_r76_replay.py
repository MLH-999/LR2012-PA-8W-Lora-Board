# R76 标签重放驱动：按页分批调用 case7_r76_replay.js
import sys, json, os
sys.path.insert(0, 'eda-work')
import eda_local

eda_local.SID = os.environ.get('EDA_SID', '')
targets = json.load(open('eda-work/case7_r76_targets.json', encoding='utf-8'))
pages = {
  'P1_CHARGER': '1643c4caa4ecc645',
  'P2_POWER': 'c6d0621ca8032a81',
  'P3_MODPOWER': '855a05dd6ee8baa9',
  'P4_MCU_HMI': 'c55c15acd9947f77',
  'P5_MODULES': 'dd91f168753a1550',
}
summary = {}
for name, uuid in pages.items():
    tg = [t for t in targets if t['page'] == name]
    if not tg:
        summary[name] = {'added': 0, 'note': 'no targets'}
        continue
    args = {'targets': tg, 'pageUuid': uuid, 'pageName': name}
    v = eda_local.run(code_file='eda-work/case7_r76_replay.js', args=args, timeout='600000')
    summary[name] = v
    print(name, '->', json.dumps(v, ensure_ascii=False)[:300])
json.dump(summary, open('eda-work/case7_r76_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('done')
