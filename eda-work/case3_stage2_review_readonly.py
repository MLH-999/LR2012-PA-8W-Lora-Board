from pathlib import Path
import json
import re
from eda_local import run

root = Path(__file__).resolve().parent
result = run(code_file=str(root / "case3_stage2_review_readonly.js"), timeout="180000")
netlist = result.pop("netlist", "")
(root / "case3_stage2_review_current.net").write_text(netlist, encoding="utf-8", newline="")
(root / "case3_stage2_review_current.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

nets = {}
for block in re.findall(r"(?ms)^\(\s*\r?\n(.*?)^\)", netlist):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if lines:
        nets[lines[0]] = [line.split()[0] for line in lines[1:] if re.match(r"^[A-Za-z]+[A-Za-z0-9_]*-\S+", line)]

all_parts = []
for page, data in result.get("pages", {}).items():
    for part in data.get("parts", []):
        all_parts.append({"page": page, "designator": part.get("designator"), "name": part.get("name")})
all_parts.sort(key=lambda p: (p["page"], p["designator"] or ""))
summary = {
    "mode": result.get("mode"),
    "project": result.get("project"),
    "pageCounts": {page: data.get("partCount") for page, data in result.get("pages", {}).items()},
    "parts": all_parts,
    "keyNets": {name: nets.get(name) for name in ["PA_IN", "PA_OUT", "PA_EN", "DIO7", "3V6", "7V2"]},
    "netCount": len(nets),
    "netlistChars": len(netlist),
}
(root / "case3_stage2_review_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
