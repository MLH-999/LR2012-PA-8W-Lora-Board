from pathlib import Path
from collections import Counter
import json
import re
import sys

root = Path(__file__).resolve().parent
before_path = root / (sys.argv[1] if len(sys.argv) > 1 else "case3_r12_final_link.net")
after_path = root / (sys.argv[2] if len(sys.argv) > 2 else "case3_r13_online_reopen.net")
out_path = root / (sys.argv[3] if len(sys.argv) > 3 else "case3_r13_reopen_semantic_compare.json")

def parse(path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    components = {}
    nets = {}
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s == "[":
            block = []
            designator = None
            i += 1
            while i < len(lines) and lines[i].strip() != "]":
                if lines[i].strip():
                    block.append(lines[i].strip())
                if lines[i].strip() == "DESIGNATOR" and i + 1 < len(lines):
                    designator = lines[i + 1].strip()
                i += 1
            if designator:
                components[designator] = Counter(block)
        elif s == "(" and i + 2 < len(lines):
            name = lines[i + 1].strip()
            pins = []
            i += 2
            while i < len(lines) and lines[i].strip() != ")":
                token = lines[i].strip().split()[0] if lines[i].strip() else ""
                if re.match(r"^[^-]+-[^-]+$", token):
                    pins.append(token)
                i += 1
            nets[name] = sorted(pins)
        i += 1
    return components, nets

bc, bn = parse(before_path)
ac, an = parse(after_path)
component_differences = [d for d in sorted(set(bc) | set(ac)) if bc.get(d) != ac.get(d)]
net_differences = [{"net": n, "before": bn.get(n), "after": an.get(n)} for n in sorted(set(bn) | set(an)) if bn.get(n) != an.get(n)]
result = {
    "before": str(before_path),
    "after": str(after_path),
    "byteIdentical": before_path.read_bytes() == after_path.read_bytes(),
    "componentCountBefore": len(bc),
    "componentCountAfter": len(ac),
    "networkCountBefore": len(bn),
    "networkCountAfter": len(an),
    "componentDifferences": component_differences,
    "networkDifferences": net_differences,
    "pass": not component_differences and not net_differences,
    "note": "Byte-level ordering may change after reopen; component contents and pin-level connectivity must be identical."
}
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["pass"]:
    raise SystemExit(2)
