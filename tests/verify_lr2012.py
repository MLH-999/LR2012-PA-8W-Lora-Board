"""Offline check of versioned LR2012 netlists, ERC export and the unfinished R22 PCB.
Exit 0 means the historical evidence was reproduced, never a manufacturing release.
"""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / "eda-work"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def data(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8-sig"))


def parse_netlist(path):
    text = path.read_text(encoding="utf-8-sig")
    check(text.startswith("PROTEL NETLIST 2.0"), "NOT_PROTEL")
    parts = {}
    for block in re.findall(r"^\[\n(.*?)^\]$", text, re.M | re.S):
        fields = block.splitlines()
        check(fields[:1] == ["DESIGNATOR"] and len(fields) >= 6, "BAD_COMPONENT")
        ref = fields[1].strip()
        check(ref and ref not in parts, "DUPLICATE_PART " + ref)
        parts[ref] = (fields[fields.index("FOOTPRINT")+1], fields[fields.index("PARTTYPE")+1])
    pins, nets = {}, set()
    for name, block in re.findall(r"^\(\n([^\n]+)\n(.*?)^\)$", text, re.M | re.S):
        name = name.strip()
        check(name and name not in nets, "DUPLICATE_NET " + name)
        nets.add(name)
        for line in block.splitlines():
            if not line.strip():
                continue
            key = line.split()[0]
            check(key not in pins, "DUPLICATE_PIN " + key)
            check(key.rsplit("-", 1)[0] in parts, "UNKNOWN_REF " + key)
            pins[key] = name
    check((len(parts), len(nets), len(pins)) == (92, 52, 228), "SIZE_CHANGED")
    check(parts["U3"][1] == "LR2012IMLTRT" and pins["U3-33"] == "GND", "U3_CHANGED")
    return parts, pins


def audit_pins(pins):
    # Use the checked-in expectations, never the previously computed pass flags.
    checks = data("repair_r2_p23_audit")["checks"]
    pages = data("repair_p22p23_before")["pages"]
    check(len(checks) == 42, "RULE_COUNT")
    for row in checks:
        if "expectedNet" in row:
            ok = pins.get(row["ref"]) == row["expectedNet"]
        elif "refs" in row:
            connected = {pins.get(k) for k in row["refs"]}
            ok = len(connected) == 1 and None not in connected
        elif "missing" in row:
            page = row["check"][:3]
            expected = {p["designator"] + "-" + str(pin["pinNumber"])
                        for p in pages[page]["parts"] for pin in p.get("pins", [])}
            ok = bool(expected) and expected <= pins.keys()
        elif "pin1" in row and "pin2" in row:
            ok = all(pins.get(k) not in (None, "GND") for k in ("L30-1", "L30-2"))
        else:
            raise ValueError("UNKNOWN_CHECK")
        check(ok, row["check"])
    return len(checks)


def main():
    a = parse_netlist(ROOT / "repair_final_p22_p23.net")
    b = parse_netlist(ROOT / "repair_final_online_reopen.net")
    check(a == b, "SAVE_REOPEN_MISMATCH")
    parts, pins = b
    count = audit_pins(pins)
    damaged = dict(pins)
    damaged.pop("C56-1")
    try:
        audit_pins(damaged)
    except ValueError:
        pass
    else:
        raise ValueError("DISCONNECT_NOT_DETECTED")
    erc = data("repair_final_online_reopen")
    check(erc["saved"] and all(erc["closed"][page] for page in ["P22", "P23"]), "SAVE_INCOMPLETE")
    warnings = Counter(row["type"] for row in erc["erc"])
    check(warnings == {"warn": 10}, "ERC_CHANGED")
    raw = data("case4_r22_drc_four_layers")["drc"]
    groups = Counter()
    for row in raw:
        groups[row["name"]] += sum(len(child["list"]) for child in row["list"])
    summary = data("case4_r22_drc_summary")
    check(dict(groups) == {v["name"]: v["count"] for v in summary["groups"]}, "DRC_SUMMARY_MISMATCH")
    check(groups == {"Clearance Error": 40, "Connection Error": 238, "Netlist Error": 1}, "DRC_CHANGED")
    check(summary["passed"] is False and not summary["routingStarted"], "UNEXPECTED_BOARD_STATE")
    print(json.dumps(dict(replay="MATCH", parts=len(parts), nets=len(set(pins.values())), pinEntries=len(pins),
                          checks=count, injectedDisconnect="REJECTED", erc=warnings, historicR22=groups,
                          release="BLOCKED"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        sys.exit("REPLAY_FAILED " + str(error))
