import base64
import io
import json
import sys
import zipfile
from pathlib import Path
import eda_local

page_id, output, page_name, export_name = sys.argv[1:5]
width = int(sys.argv[5]) if len(sys.argv) > 5 else 2400
height = int(sys.argv[6]) if len(sys.argv) > 6 else 1700
args = {"pageId": page_id, "w": width, "h": height, "off": 0, "len": 300000, "name": export_name}
first = eda_local.run(code_file="k9_shot.js", timeout="180000", args=args)
if "chunk" not in first:
    raise RuntimeError(json.dumps(first, ensure_ascii=False))
chunks = [first["chunk"]]
offset = len(first["chunk"])
while offset < first["total"]:
    args["off"] = offset
    part = eda_local.run(code_file="k9_shot.js", timeout="180000", args=args)
    chunks.append(part["chunk"])
    offset += len(part["chunk"])
data = base64.b64decode("".join(chunks))
out = Path(output)
out.parent.mkdir(parents=True, exist_ok=True)
if data.startswith(b"PK"):
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        matches = [n for n in names if page_name in n and n.lower().endswith(".png")]
        if not matches:
            matches = [n for n in names if n.lower().endswith(".png")]
        if not matches:
            raise RuntimeError("PNG not found in archive: " + repr(names))
        out.write_bytes(zf.read(matches[0]))
        print(json.dumps({"output": str(out), "selected": matches[0], "bytes": out.stat().st_size}, ensure_ascii=False))
else:
    out.write_bytes(data)
    print(json.dumps({"output": str(out), "bytes": len(data)}, ensure_ascii=False))
