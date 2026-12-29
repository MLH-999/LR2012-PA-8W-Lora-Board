"""Read-only recheck of retained TPS63020 evidence. No cloud access, generation or live DRC."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
sys.path.insert(0, str(HERE.parents[1]/"tools/lceda-r3"))
from verify import F, OBS, baseline
from core import audit, check, load, digest
from finish import budgets, legend
from readback import compare
from screen import scan

ARCHIVES = ("gemini", "deepseek", "hy-flash", "hy-test02", "hy-job02", "hy-revision", "mimo", "qwen")


def read(name):
    return load(DATA/(name+".json"))


def check_board(doc):
    b, r, live = doc["board"], doc["route"], doc["live"]
    metrics = audit(b, r)
    check(metrics == doc["metrics"] and metrics["status"] == "PASS", "GEOMETRY")
    check(metrics["pads"] == 39 and metrics["nets"] == 8 and len(b["parts"]) == 13, "SCOPE")
    check(budgets(b, r, metrics)["status"] == "PASS", "LENGTH_OR_PLACEMENT")
    check(len(legend(b, r)) >= 13, "LABELS")
    check(compare(b, r, live)["status"] == "READBACK_MATCH", "EDITOR_SNAPSHOT")
    if "archiveCopper" in doc:
        copper = doc["archiveCopper"]
        check(set(copper) == {"lines", "vias"}, "EXTRA_ARCHIVE_FIELD")
        # Only replace tracks and vias, not the saved DRC, placement or other editor fields.
        archived = dict(live, **copper)
        check(compare(b, r, archived)["status"] == "READBACK_MATCH", "ARCHIVE_COPPER")
    return metrics


def step():
    d = read("step5")
    check(len(d["candidates"]) == 4 and all(sum(map(sum, row["errors"])) == 21
          and row["rat"] == 0 for row in d["candidates"]), "STEP_EARLY")
    pcb = sorted((p["ref"], p["pin"], p["net"]) for p in d["pads"])
    sch = sorted((p["ref"], p["pin"], p["schematic_net"]) for p in d["crosscheck"])
    check(pcb == sch and len(pcb) == len(set(pcb)) == 41 and len(d["components"]) == 14, "STEP_PINS")
    check(d["readbackMatch"] and not d["drc"] and d["rat"]["total"] == 0, "STEP_FINAL")
    print("step5    | 4 x DRC 21 -> corrected | 41 pins MATCH")


def failures():
    cases = read("m31")
    check(len(cases) == 5, "REJECTIONS_MISSING")
    for case in cases:
        r = scan(case["board"], case["board"])
        check(r["status"] == "BLOCKED" and r["ready"] == 0 and
              r["placements"][0]["reason"] == case["reason"], "REJECTION_CHANGED")
    print("m31      | 5 preflight failures reproduced")
    hist = read("history")
    g = hist["geminiProcess"]
    check(len(g["runs"]) == 11 and
          all(sum(run[k] for run in g["runs"]) == n for k, n in g["totals"].items()), "GEMINI_TOTALS")
    for key in ("deepseekWires", "hy-flashWires"):
        row = hist[key]
        check(row["saved"]["wireGroups"] > 0 and row["reopened"]["wireGroups"] == 0
              and row["reopened"]["orphanNetAttrs"] > 0, "WIRE_HISTORY")
    backup = hist["kimiBackup"]["copper"]
    check(len(backup["lines"]) == 78 and len(backup["vias"]) == 4, "KIMI_BACKUP")
    print("history  | Gemini totals, 2 wire-loss records, separate Kimi backup MATCH")


def pictures():
    gallery = HERE.parent/"20261229-model-gallery"
    rows = load(gallery/"manifest.json")
    check(Counter(r["mark"] for r in rows) == {"PASS": 9, "FAIL": 8}, "GALLERY_COUNT")
    for row in rows:
        check(sha256((gallery/row["file"]).read_bytes()).hexdigest() == row["sha256"], "IMAGE_HASH")
    print("gallery  | 17 original files MATCH")


def negative():
    for name, msg in [("archive", "ARCHIVE_COPPER"), ("drc", "EDITOR_SNAPSHOT"),
                      ("rat", "EDITOR_SNAPSHOT"), ("via", "ARCHIVE_COPPER")]:
        d = deepcopy(read("gemini"))
        if name == "archive":
            d["archiveCopper"]["lines"][0][0] = "WRONG_NET"
        elif name == "via":
            d["archiveCopper"]["vias"].pop()
        elif name == "drc":
            d["live"]["drc"] = ["synthetic"]
        else:
            d["live"]["rat"]["total"] = 1
        try:
            check_board(d)
        except ValueError as exc:
            check(str(exc) == msg, "UNEXPECTED_REJECTION")
        else:
            raise ValueError("MISSED_" + name)
    print("control  | wrong net, deleted via, DRC and ratline rejected")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case", choices=(*ARCHIVES, "kimi", "step5", "m31", "all"), default="all")
    case = p.parse_args().case
    files = {f.name: digest(load(f)) for f in DATA.glob("*.json")}
    check(files == load(HERE/"checksums.json"), "DATA_CHANGED")
    for key in (*ARCHIVES, "kimi"):
        if case not in (key, "all"):
            continue
        doc = read(key) if key != "kimi" else dict(board=baseline(), route=load(F/"reference-route.json"),
              live=load(F/"reopened.json"), metrics=load(OBS/"geometry.json"))
        m = check_board(doc)
        print(f"{key:11} {m['length']:7.3f} mm  {m['vias']:2} vias  snapshot MATCH",
              "+ archive copper MATCH" if key != "kimi" else "(R3)")
    if case in ("step5", "all"):
        step()
    if case in ("m31", "all"):
        failures()
    if case == "all":
        pictures()
        negative()
    print("HISTORY_MATCH | release BLOCKED")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as e:
        sys.exit("CHECK_FAILED " + str(e))
