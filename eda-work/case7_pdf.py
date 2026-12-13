# case7 PCB PDF 导出（zip内含PDF），可选PDF转PNG
import sys, json, base64, zipfile, io, os
sys.path.insert(0, 'eda-work')
import eda_local

import os
eda_local.SID = os.environ.get('EDA_SID', '0e413137-75e5-4454-b6e5-02172c1bd242')
out = sys.argv[1]
args = {"off": 0, "len": 300000, "name": os.path.basename(out).rsplit('.', 1)[0]}
v = eda_local.run(code_file='eda-work/k7_pdf.js', args=args, timeout="180000")
if 'err' in v: raise SystemExit('pdf err: ' + str(v))
parts = [v['chunk']]; off = len(v['chunk'])
while off < v['total']:
    args['off'] = off
    v = eda_local.run(code_file='eda-work/k7_pdf.js', args=args, timeout="180000")
    parts.append(v['chunk']); off += len(v['chunk'])
raw = base64.b64decode(''.join(parts))
if raw[:2] == b'PK':
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = [n for n in z.namelist() if n.lower().endswith('.pdf')]
    if not names: names = z.namelist()
    open(out, 'wb').write(z.read(names[0]))
    print('saved', out, '<-', names[0])
else:
    open(out, 'wb').write(raw)
    print('saved', out, '(raw)')
