from pathlib import Path
import json
import re
import sys

root = Path(__file__).resolve().parent
net_path = Path(sys.argv[1])
if not net_path.is_absolute():
    net_path = root / net_path
out_path = Path(sys.argv[2])
if not out_path.is_absolute():
    out_path = root / out_path
mode = sys.argv[3] if len(sys.argv) > 3 else "pre"
lines = net_path.read_text(encoding="utf-8", errors="replace").splitlines()
nets = {}
i = 0
while i < len(lines):
    if lines[i].strip() == "(" and i + 2 < len(lines):
        name = lines[i + 1].strip()
        pins = []
        i += 2
        while i < len(lines) and lines[i].strip() != ")":
            token = lines[i].strip().split()[0] if lines[i].strip() else ""
            if re.match(r"^[^-]+-[^-]+$", token):
                pins.append(token)
            i += 1
        nets[name] = pins
    i += 1

expected_named = {
    "PA_OUT": {"C43-1", "C48-2", "C56-1"} | (set() if mode == "final" else {"U4-11"}),
    "PA2_OUT": {"C62-2"} | ({"U4-11"} if mode == "final" else set()),
    "PA_EN": {"R23-1", "Q3-3", "C49-1", "C50-1", "C51-1", "R31-1"},
    "7V2": {"J2-3", "FB4-1"},
    "7V2_PA": {"FB4-2", "C63-2", "C64-2", "C65-2", "L32-1"},
    "PA2_VGG": {"R31-2", "R32-2", "C66-2", "C67-2", "C68-2", "R30-1"},
}
expected_groups = {
    "gate_input_match": {"C56-2", "C57-2", "C58-2", "L30-2", "C69-2", "R30-2", "Q_PA2-1"},
    "drain_output_match": {"Q_PA2-3", "C70-2", "C59-2", "C60-2", "L31-1", "L32-2"},
    "post_l31": {"L31-2", "C61-2", "C62-1"},
}
ground_required = {
    "Q_PA2-2", "C57-1", "C58-1", "C59-1", "C60-1", "C61-1", "C63-1", "C64-1", "C65-1",
    "C66-1", "C67-1", "C68-1", "C69-1", "C70-1", "L30-1", "R32-1"
}
checks = {}
for name, expected in expected_named.items():
    actual = set(nets.get(name, []))
    checks[name] = {"expected": sorted(expected), "actual": sorted(actual), "pass": actual == expected}
for name, expected in expected_groups.items():
    matches = {net: pins for net, pins in nets.items() if "Q_PA2-1" in pins} if name == "gate_input_match" else None
    if name == "drain_output_match":
        matches = {net: pins for net, pins in nets.items() if "Q_PA2-3" in pins}
    if name == "post_l31":
        matches = {net: pins for net, pins in nets.items() if "L31-2" in pins}
    actual = set(next(iter(matches.values()), []))
    checks[name] = {"expected": sorted(expected), "actual": sorted(actual), "net": list(matches), "pass": actual == expected and len(matches) == 1}
gnd = set(nets.get("GND", []))
checks["GND_P23"] = {"required": sorted(ground_required), "missing": sorted(ground_required - gnd), "pass": ground_required <= gnd}
result = {
    "mode": mode,
    "netlist": str(net_path),
    "netCount": len(nets),
    "checks": checks,
    "pass": all(v["pass"] for v in checks.values()),
}
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["pass"]:
    raise SystemExit(2)
