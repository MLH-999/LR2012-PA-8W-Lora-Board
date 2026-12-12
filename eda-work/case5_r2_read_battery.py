from pathlib import Path
import json
import eda_local

root = Path(__file__).resolve().parent
eda_local.SID = "fd31b280-17a4-4471-b5de-cfe1e3a95d0b"
result = eda_local.run(code_file=str(root / "case5_r2_read_battery.js"), timeout="180000")
netlist = result.pop("netlist", "")
(root / "case5_existing_battery.net").write_text(netlist, encoding="utf-8", newline="")
(root / "case5_existing_battery.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
for page, parts in result["pages"].items():
    print(page, len(parts))
    for part in parts:
        print(part.get("designator"), part.get("name"))
