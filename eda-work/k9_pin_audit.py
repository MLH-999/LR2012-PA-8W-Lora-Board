from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent
text = (root / "k9_finalize.net").read_text(encoding="utf-8", errors="replace")
nets = {}
for block in re.findall(r"(?ms)^\(\s*\r?\n(.*?)^\)", text):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if lines:
        nets[lines[0]] = [line.split()[0] for line in lines[1:] if re.match(r"^[A-Za-z]+\d*-\S+", line)]

def net_with(pin):
    return next((name for name, pins in nets.items() if pin in pins), None)

pin_names = {
    "0": "GND(EP)", "1": "VR_PA", "2": "VPAX2", "3": "NTC", "4": "XTA", "5": "XTB",
    "6": "VTCXO/VNTC", "7": "DIO11", "8": "DIO10", "9": "DIO9", "10": "DIO8", "11": "DIO7",
    "12": "VDCC1", "13": "VPAX1", "14": "LXB", "15": "GND_DCC", "16": "LXA", "17": "VBAT",
    "18": "DIO6", "19": "DIO5", "20": "NRESET", "21": "MISO", "22": "MOSI", "23": "SCK",
    "24": "NSS", "25": "BUSY", "26": "VDCC2", "27": "RFO_LF2", "28": "RFO_LF1", "29": "RFI_LF",
    "30": "GND", "31": "NC", "32": "NC",
}
rows = []
for number in [str(i) for i in range(33)]:
    pin = "U3-" + number
    net = net_with(pin)
    rows.append({"pin": number, "name": pin_names[number], "net": net, "connections": nets.get(net, []) if net else []})

checks = {
    "ground_0_15_30": all(net_with("U3-" + p) == "GND" for p in ["0", "15", "30"]),
    "VR_PA_decoupling": all(p in nets.get("VR_PA", []) for p in ["U3-1", "C18-2", "C11-2"]) and all(net_with(p) == "GND" for p in ["C18-1", "C11-1"]),
    "VPAX_connected_and_decoupled": all(p in nets.get("VPAX", []) for p in ["U3-2", "U3-13", "C54-1", "C55-1"]) and all(net_with(p) == "GND" for p in ["C54-2", "C55-2"]),
    "NTC_unused_open": net_with("U3-3") is None,
    "crystal_XTA_XTB": all(p in nets.get(net_with("U3-4"), []) for p in ["Y2-1", "C19-2"]) and all(p in nets.get(net_with("U3-5"), []) for p in ["Y2-3", "C20-2"]),
    "crystal_caps_and_case_grounded": all(net_with(p) == "GND" for p in ["C19-1", "C20-1", "Y2-2", "Y2-4"]),
    "VTCXO_VNTC_unused_open": net_with("U3-6") is None,
    "unused_DIO11_DIO10_DIO9_open": all(net_with("U3-" + p) is None for p in ["7", "8", "9"]),
    "used_DIO8_DIO7_nets": all(net_with("U3-" + p) == n for p, n in [("10", "DIO8"), ("11", "DIO7")]),
    "VDCC1_to_VDCC2_via_FB1": net_with("U3-12") == "VDCC1" and net_with("U3-26") == "VDCC" and all(p in nets.get("VDCC1", []) for p in ["U3-12", "FB1-1"]) and all(p in nets.get("VDCC", []) for p in ["U3-26", "FB1-2", "C16-2", "C17-2"]),
    "VDCC_caps_grounded": all(net_with(p) == "GND" for p in ["C16-1", "C17-1"]),
    "SIMO_inductor_L7": net_with("U3-14") is not None and net_with("U3-16") is not None and net_with("U3-14") != net_with("U3-16") and (("L7-1" in nets.get(net_with("U3-14"), []) and "L7-2" in nets.get(net_with("U3-16"), [])) or ("L7-2" in nets.get(net_with("U3-14"), []) and "L7-1" in nets.get(net_with("U3-16"), []))),
    "VBAT_pin17_via_FB2": net_with("U3-17") == "VBAT" and all(p in nets.get("VBAT", []) for p in ["FB2-2", "C52-1", "C53-1"]) and "FB2-1" in nets.get("P3V3", []),
    "VBAT_caps_grounded": all(net_with(p) == "GND" for p in ["C52-2", "C53-2"]),
    "control_pins_direct_named_nets": all(net_with("U3-" + p) == n for p, n in [("18", "DIO6"), ("19", "DIO5"), ("20", "NRESET"), ("21", "MISO"), ("22", "MOSI"), ("23", "SCK"), ("24", "NSS"), ("25", "BUSY")]),
    "RF_pins_connected": all(net_with("U3-" + p) is not None for p in ["27", "28", "29"]),
    "NC_31_32_open": net_with("U3-31") is None and net_with("U3-32") is None,
}
result = {"source": "k9_finalize.net", "u3Pins": rows, "checks": checks, "allConnectivityChecksPassed": all(checks.values())}
(root / "k9_pin_audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"source": result["source"], "checks": checks, "allConnectivityChecksPassed": result["allConnectivityChecksPassed"]}, ensure_ascii=False, indent=2))
if not all(checks.values()):
    raise SystemExit(2)
