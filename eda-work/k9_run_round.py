from pathlib import Path
import json
import sys
from eda_local import run

root = Path(__file__).resolve().parent
stem = sys.argv[1]
result = run(code_file=str(root / f"{stem}.js"), timeout="180000")
netlist = result.pop("netlist", "")
(root / f"{stem}.net").write_text(netlist, encoding="utf-8")
(root / f"{stem}_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {
    "fatal": result.get("fatal"),
    "ercErrors": [e for e in result.get("erc", []) if e.get("type") in {"error", "fatalError"}],
    "fb1": result.get("fb1"),
    "netlistChars": len(netlist),
}
print(json.dumps(summary, ensure_ascii=False, indent=2))
if result.get("fatal"):
    sys.exit(2)
