from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent
text = (root / "k10_fix_vpax.net").read_text(encoding="utf-8", errors="replace")
result = json.loads((root / "k10_fix_vpax_result.json").read_text(encoding="utf-8"))
nets = {}
for block in re.findall(r"(?ms)^\(\s*\r?\n(.*?)^\)", text):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if lines:
        nets[lines[0]] = [line.split()[0] for line in lines[1:] if re.match(r"^[A-Za-z]+\d*-\S+", line)]

def net_with(pin):
    return next((name for name, pins in nets.items() if pin in pins), None)

fb = result["source"]["FB3"]
left = min(fb["pins"], key=lambda p: p["x"])["pinNumber"]
right = max(fb["pins"], key=lambda p: p["x"])["pinNumber"]
checks = {
    "VPAX1_pin13_C54_FB3": all(p in nets.get("VPAX1", []) for p in ["U3-13", "C54-1", "FB3-" + left]),
    "VPAX_pin2_C55_FB3": all(p in nets.get("VPAX", []) for p in ["U3-2", "C55-1", "FB3-" + right]),
    "VPAX_split_by_FB3": net_with("U3-13") != net_with("U3-2"),
    "both_caps_grounded": net_with("C54-2") == "GND" and net_with("C55-2") == "GND",
    "both_caps_2_2uF": all(c.get("properties", {}).get("Value") == "2.2uF" for c in [result["source"]["C54"], result["source"]["C55"]]),
    "both_caps_correct_device": all(c.get("properties", {}).get("Manufacturer Part") == "CL05A225MQ5NSNC" for c in [result["source"]["C54"], result["source"]["C55"]]),
    "values_visible": all(v.get("valueVisible") is True for v in result.get("values", [])),
    "ERC_zero_error": not any(e.get("type") == "error" for e in result.get("erc", [])),
    "no_missdevice": not any(e.get("rule") == "MISSDEVICE" for e in result.get("erc", [])),
    "saved": result.get("saved") is True,
    "VDCC_unchanged": all(p in nets.get("VDCC1", []) for p in ["U3-12", "FB1-1"]) and all(p in nets.get("VDCC", []) for p in ["U3-26", "FB1-2", "C16-2", "C17-2"]),
    "VBAT_unchanged": all(p in nets.get("VBAT", []) for p in ["U3-17", "FB2-2", "C52-1", "C53-1"]),
    "NC31_32_unchanged": net_with("U3-31") is None and net_with("U3-32") is None,
}
summary = {"VPAX1": nets.get("VPAX1"), "VPAX": nets.get("VPAX"), "checks": checks, "allPassed": all(checks.values())}
(root / "k10_fix_vpax_checks.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
raise SystemExit(0 if all(checks.values()) else 2)
