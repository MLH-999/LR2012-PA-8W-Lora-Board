from pathlib import Path
import json
import sys
from eda_local import run

root = Path(__file__).resolve().parent
script, stem = sys.argv[1:3]
result = run(code_file=str(root / script), timeout="240000")
netlist = result.pop("netlist", "") if isinstance(result, dict) else ""
if netlist:
    (root / (stem + ".net")).write_text(netlist, encoding="utf-8", newline="")
(root / (stem + ".json")).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
erc = result.get("erc", []) if isinstance(result, dict) else []
summary = {
    "script": script,
    "fatal": result.get("fatal") if isinstance(result, dict) else None,
    "errors": result.get("errors") if isinstance(result, dict) else None,
    "ercErrors": [e for e in erc if e.get("type") == "error"],
    "fatalErrors": [{"rule": e.get("rule"), "net": e.get("net"), "message": e.get("message")} for e in erc if e.get("type") == "fatalError"],
    "netlistChars": len(netlist),
}
if isinstance(result, dict):
    for key in ("page", "created", "added", "replaced", "renamed", "saved", "consistent"):
        if key in result:
            value = result[key]
            summary[key] = value if key not in ("added", "replaced") else list(value) if isinstance(value, dict) else value
print(json.dumps(summary, ensure_ascii=False, indent=2))
if summary["fatal"] or summary["ercErrors"]:
    raise SystemExit(2)
