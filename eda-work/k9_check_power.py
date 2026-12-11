from pathlib import Path
import json
import re
import sys

root = Path(__file__).resolve().parent
path = Path(sys.argv[1])
stage = sys.argv[2] if len(sys.argv) > 2 else "r1"
text = path.read_text(encoding="utf-8", errors="replace")
nets = {}
for block in re.findall(r"(?ms)^\(\s*\r?\n(.*?)^\)", text):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if lines:
        nets[lines[0]] = [line.split()[0] for line in lines[1:] if re.match(r"^[A-Za-z]+\d*-\S+", line)]

def net_with(pin):
    return sorted(name for name, pins in nets.items() if pin in pins)

checks = {
    "VDCC1 has U3-12 and FB1-1": all(p in nets.get("VDCC1", []) for p in ["U3-12", "FB1-1"]),
    "VDCC has U3-26, FB1-2, C16, C17": all(p in nets.get("VDCC", []) for p in ["U3-26", "FB1-2", "C16-2", "C17-2"]),
    "VDCC split through FB1 only": not any("U3-12" in pins and "U3-26" in pins for pins in nets.values()),
    "NC31/32 remain absent": not net_with("U3-31") and not net_with("U3-32"),
}
if stage in {"r2", "r3", "final"}:
    checks.update({
        "VBAT pin17 behind FB2": all(p in nets.get("VBAT", []) for p in ["U3-17", "FB2-2", "C52-1", "C53-1"]),
        "P3V3 feeds FB2": "FB2-1" in nets.get("P3V3", []),
        "VBAT isolated from P3V3": "U3-17" not in nets.get("P3V3", []),
        "VBAT caps grounded": all("GND" == n for n in [net_with("C52-2")[0], net_with("C53-2")[0]]),
    })
if stage in {"r3", "final"}:
    checks.update({
        "VPAX decoupling": all(p in nets.get("VPAX", []) for p in ["U3-2", "U3-13", "C54-1", "C55-1"]),
        "VPAX caps grounded": all("GND" == n for n in [net_with("C54-2")[0], net_with("C55-2")[0]]),
    })
selected = {name: pins for name, pins in nets.items() if name in {"VDCC", "VDCC1", "VBAT", "P3V3", "VPAX", "GND"} or any(p.startswith(("FB1-", "FB2-", "C52-", "C53-", "C54-", "C55-")) for p in pins)}
print(json.dumps({"selectedNets": selected, "checks": checks}, ensure_ascii=False, indent=2))
(root / f"{path.stem}_checks.json").write_text(json.dumps({"selectedNets": selected, "checks": checks}, ensure_ascii=False, indent=2), encoding="utf-8")
if not all(checks.values()):
    sys.exit(2)
