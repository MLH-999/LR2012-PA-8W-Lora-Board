import base64
import io
import json
import sys
import zipfile
from pathlib import Path

import eda_local


def capture(page_id, output, page_name, width=2400, height=1700):
    args = {'pageId': page_id, 'w': width, 'h': height, 'off': 0, 'len': 300000}
    first = eda_local.run(code_file='k6_shot.js', timeout='180000', args=args)
    if 'chunk' not in first:
        raise RuntimeError(json.dumps(first, ensure_ascii=False))
    chunks = [first['chunk']]
    offset = len(first['chunk'])
    while offset < first['total']:
        args['off'] = offset
        part = eda_local.run(code_file='k6_shot.js', timeout='180000', args=args)
        chunks.append(part['chunk'])
        offset += len(part['chunk'])
    data = base64.b64decode(''.join(chunks))
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    if data.startswith(b'PK'):
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            matches = [n for n in names if page_name in n and n.lower().endswith('.png')]
            if not matches:
                matches = [n for n in names if n.lower().endswith('.png')]
            if not matches:
                raise RuntimeError('PNG not found in archive: ' + repr(names))
            out.write_bytes(zf.read(matches[0]))
            return {'output': str(out), 'archiveNames': names, 'selected': matches[0], 'bytes': out.stat().st_size}
    out.write_bytes(data)
    return {'output': str(out), 'bytes': len(data)}


if __name__ == '__main__':
    page_id = sys.argv[1]
    output = sys.argv[2]
    page_name = sys.argv[3]
    width = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
    height = int(sys.argv[5]) if len(sys.argv) > 5 else 1700
    print(json.dumps(capture(page_id, output, page_name, width, height), ensure_ascii=False, indent=2))
