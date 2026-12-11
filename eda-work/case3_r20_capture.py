from pathlib import Path
import base64
import io
import json
import zipfile
from eda_local import run

root = Path(__file__).resolve().parent
first = run(code_file=str(root / 'case3_r20_shot.js'), timeout='180000')
if first.get('err'):
    raise RuntimeError(first['err'])
parts = [first['chunk']]
offset = len(first['chunk'])
while offset < first['total']:
    result = run(code=f"const b=globalThis.__CASE3_R20_IMG||''; return {{total:b.length,chunk:b.slice({offset},{offset}+300000)}};", timeout='120000')
    parts.append(result['chunk'])
    offset += len(result['chunk'])
archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(''.join(parts))))
names = archive.namelist()
name = next((n for n in names if 'P23' in n), names[0])
out = root.parent / 'docs' / 'p23_l30_series_r20_k31pro.png'
out.write_bytes(archive.read(name))
print(json.dumps({'output': str(out), 'size': out.stat().st_size, 'zipEntry': name}, ensure_ascii=False))
