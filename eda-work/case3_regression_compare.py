from pathlib import Path
import json
import re
import sys

root = Path(__file__).resolve().parent
before_path = root / (sys.argv[1] if len(sys.argv) > 1 else "case3_r10_merge_nets.net")
after_path = root / (sys.argv[2] if len(sys.argv) > 2 else "case3_r12_final_link.net")
out_path = root / (sys.argv[3] if len(sys.argv) > 3 else "case3_r12_regression.json")

def parse(path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    components = {}
    current = None
    block = []
    nets = {}
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s == "[":
            current = None
            block = []
            i += 1
            while i < len(lines) and lines[i].strip() != "]":
                block.append(lines[i])
                if lines[i].strip() == "DESIGNATOR" and i + 1 < len(lines):
                    current = lines[i + 1].strip()
                i += 1
            if current:
                components[current] = "\n".join(block)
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

before_components, before_nets = parse(before_path)
after_components, after_nets = parse(after_path)
component_changes = sorted(
    set(before_components) | set(after_components),
    key=lambda d: (d not in before_components, d)
)
component_changes = [d for d in component_changes if before_components.get(d) != after_components.get(d)]
normalized_before = {name: set(pins) for name, pins in before_nets.items()}
normalized_before["PA_OUT"].discard("U4-11")
normalized_before["PA2_OUT"].add("U4-11")
normalized_after = {name: set(pins) for name, pins in after_nets.items()}
net_changes = []
for name in sorted(set(normalized_before) | set(normalized_after)):
    b = sorted(normalized_before.get(name, []))
    a = sorted(normalized_after.get(name, []))
    if b != a:
        net_changes.append({"net": name, "beforeNormalized": b, "after": a})
result = {
    "before": str(before_path),
    "after": str(after_path),
    "expectedChange": "Only U4-11 moves from PA_OUT to PA2_OUT; all component records and all other nets must remain identical.",
    "componentCountBefore": len(before_components),
    "componentCountAfter": len(after_components),
    "componentChanges": component_changes,
    "unexpectedNetChanges": net_changes,
    "pass": not component_changes and not net_changes,
}
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["pass"]:
    raise SystemExit(2)
