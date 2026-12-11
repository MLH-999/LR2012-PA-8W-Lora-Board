from pathlib import Path
import base64
import io
import json
import zipfile
from eda_local import run

root = Path(__file__).resolve().parent
first = run(code_file=str(root / 'case3_r21_shot.js'), timeout='180000')
if first.get('err'):
    raise RuntimeError(first['err'])
parts = [first['chunk']]
offset = len(first['chunk'])
while offset < first['total']:
    result = run(code=f"const b=globalThis.__CASE3_R21_IMG||''; return {{total:b.length,chunk:b.slice({offset},{offset}+300000)}};", timeout='120000')
    parts.append(result['chunk'])
    offset += len(result['chunk'])
archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(''.join(parts))))
names = archive.namelist()
outputs = {}
for page, filename in [('P21', 'p21_u3_ep33_r21_k31pro.png'), ('P23', 'p23_l30_ep33_r21_k31pro.png')]:
    name = next((n for n in names if page in n), None)
    if not name:
        raise RuntimeError(f'{page} screenshot missing from {names}')
    out = root.parent / 'docs' / filename
    out.write_bytes(archive.read(name))
    outputs[page] = {'output': str(out), 'size': out.stat().st_size, 'zipEntry': name}
(root / 'case3_r21_capture.json').write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(outputs, ensure_ascii=False, indent=2))
