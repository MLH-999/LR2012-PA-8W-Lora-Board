"""Replay TPS63020 PCB generation, revision and regression with public, de-identified inputs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "acceptance" / "20261228-kimi-r3"
F = DATA / "fixtures"
OBS = DATA / "observations"
sys.path.insert(0, str(ROOT / "lceda-pcb" / "scripts"))
from core import audit, check, digest, load, save
from finish import budgets
from grouping import stats
from inputs import reconcile
import nudge
import pcb
from readback import compare
from rescue import run as rescue
from router import compete
from screen import scan


def baseline():
    b = load(F / "board.json")
    check(not b["candidates"], "BASELINE_HAS_ANSWERS")
    h = reconcile(b, load(F / "plan.json"), load(F / "intent.json"))
    check(h == b["sourcePlanHash"], "SOURCE_CHANGED")
    return b


def generate(out):
    b = baseline()
    answers = load(F / "round2/answers.json")
    current = dict(b, **answers)
    screen = scan(current, b)
    check(screen["ready"] == 3 and not screen["blockers"], "SCREEN_FAILED")
    out.mkdir()
    save(out / "screen.json", screen)
    save(out / "input.json", current)
    run = out / "run"
    result = pcb.run(SimpleNamespace(cmd="route", board=out / "input.json", template=F / "blank.epcb2",
                                     plan=F / "plan.json", intent=F / "intent.json", attempts=4, out=run))
    check(result["status"] == "OFFLINE_OK" and result["release"] == "BLOCKED", "BAD_STATUS")
    check(pcb.run(SimpleNamespace(cmd="audit", run=run))["status"] == "AUDIT_OK", "FILE_AUDIT")
    r = load(run / "route.json")
    check(r["placement"] == {**b["fixed"], **answers["candidates"][2]}, "POSE_CHANGED")
    check(r.pop("inputHash") == digest(current), "INPUT_CHANGED")
    check(r == load(F / "reference-route.json"), "ROUTE_REGRESSION")
    trials = load(run / "trials.json")
    check(trials == load(OBS / "round2/trials.json"), "TRIALS_CHANGED")
    m = result["metrics"]
    return dict(ready=3, attempts=stats(trials)["routeAttempts"], choice=r["choice"],
                lengthMm=m["length"], vias=m["vias"], cli=load(run / "state.json")["stages"]["cli_format"])


def revise(out):
    b = baseline()
    a = load(F / "round1/answers.json")
    frozen = digest([b, a])
    allow = set(b["parts"]) - set(b["fixed"])
    raw = scan(dict(b, **a), b)
    counts = [r["detail"]["count"] for r in raw["placements"]]
    check(counts == [14, 14, 20] and raw["ready"] == 0, "UNEXPECTED_SOURCE")
    out.mkdir()
    save(out / "before.json", raw)
    versions = {}
    for mode, turn in [("nudgecheck", False), ("turncheck", True)]:
        proposals, log = nudge.run(b, a, allow, 3, True, turn)
        poses = proposals["candidates"]
        check(len(poses) == 4, "EXPECTED_FOUR_SUGGESTIONS")
        for row in log["attempts"]:
            if "index" not in row:
                continue
            before, after = a["candidates"][row["seed"]], poses[row["index"]]
            check(set(before) == set(after) == allow, "FIXED_OVERRIDE")
            check(all(abs(before[k][i] - after[k][i]) <= 3.000001 for k in allow for i in (0, 1)), "RADIUS")
            changed = {k for k in allow if before[k][2] != after[k][2]}
            check(changed == ({"C1", "C2"} if turn else set()), "TURN_SCOPE")
            if turn:
                previous = versions["nudgecheck"][row["index"]]
                check(all(previous[k][:2] == after[k][:2] for k in allow), "TURN_MOVED_CENTER")
        board = dict(b, **proposals)
        review = scan(board, b)
        check(not review["blockers"] and review["ready"] == 4, "REGRESSION")
        route, trials = compete(board, 4)
        check(trials == load(OBS / "round1" / (mode + "-trials.json")), "REPLAY_MISMATCH")
        check(stats(trials)["routePassed"] == (2 if turn else 0), "ROUTE_COUNT")
        save(out / (mode + ".json"), dict(placements=poses, changes=log, trials=trials))
        versions[mode] = poses
    check(digest([b, a]) == frozen, "MUTATED_BASELINE")
    m = audit(board, route)
    check(m["status"] == budgets(board, route, m)["status"] == "PASS", "QUALITY")
    check(m["length"] == 100.025 and m["vias"] == 6, "UNEXPECTED_RESULT")
    save(out / "route.json", route)
    return dict(conflicts=counts, originalAnglePass=0, turnedPass=2, fixed=sorted(b["fixed"]),
                lengthMm=m["length"], vias=m["vias"])


def regression(out):
    b = baseline()
    route = load(F / "reference-route.json")
    m = audit(b, route)
    check(m == load(OBS / "geometry.json") and m["status"] == "PASS", "BASE_GEOMETRY")
    check(budgets(b, route, m) == load(OBS / "quality.json"), "BASE_QUALITY")
    evidence = load(OBS / "editor.json")
    check(evidence["sessionsDistinct"] and evidence["sameProject"] and
          evidence["persistence"] == "SNAPSHOTS_MATCH", "CAPTURES")
    results = {}
    for step in ["saved", "reopened"]:
        snapshot = load(F / (step + ".json"))
        results[step] = compare(b, route, snapshot)
        check(results[step]["status"] == "READBACK_MATCH", step)
        check(evidence["sessions"][step]["schDRC"] == 1 and evidence["release"] == "BLOCKED",
              "SOURCE_WARNING_MISSING")
    caught = []
    for ref, failure, value in [("placement", "FIXED_MOVED", None), ("tracks", "TRACK_RULE", 0.01),
                                ("vias", "VIA_RULE", 0.01)]:
        bad = deepcopy(route)
        if ref == "placement":
            bad[ref]["J1"][0] += 0.1
        else:
            bad[ref][0][-1] = value
        try:
            audit(b, bad)
        except ValueError as exc:
            check(str(exc).startswith(failure), "WRONG_FAILURE " + str(exc))
            caught.append(failure)
        else:
            raise ValueError("MISSED " + failure)
    for failure in ["DRC", "RATLINES", "NETLIST", "POUR_FILL_EMPTY"]:
        bad = deepcopy(snapshot)
        if failure == "DRC":
            bad["drc"] = [{"rule": "synthetic-fault"}]
        elif failure == "RATLINES":
            bad["rat"]["total"] = 1
        elif failure == "NETLIST":
            bad["parts"][0]["pins"][0][1] = "synthetic-net"
        else:
            bad["fills"] = []
        result = compare(b, route, bad)
        check(result["status"] == "BLOCKED" and failure in result["issues"], "MISSED " + failure)
        caught.append(failure)
    out.mkdir()
    save(out / "comparisons.json", results)
    return dict(snapshotsMatched=2, rejected=caught, schematicWarnings=1, hardwareVerified=False)


def recover(out):
    b = baseline()
    allowed = set(b["parts"]) - set(b["fixed"])
    out.mkdir()
    selected = []
    for name in ("round1", "round2"):
        (out / name).mkdir()
        r = rescue(b, load(F / name / "answers.json"), allowed, out / name,
                   policy=load(F / "policy.json"), orient_banks=True)
        check(r["status"] == "OFFLINE_OK" and r["release"] == "BLOCKED", "RESCUE_FAILED")
        selected.append(r["selected"])
        if name == "round1":
            check(r["origin"]["keptCenters"] == ["C1", "C2"] and not r["origin"]["kept"], "PROVENANCE")
            check(r["assisted"]["length"] == 101.48, "LENGTH")
        else:
            check("assisted" not in r and not (out / name / "assisted").exists(), "ORIGINAL_OVERWRITTEN")
    check(selected == ["assisted", "raw"], "SELECTION")
    return dict(selected=selected)


def main():
    cases = dict(generate=generate, revise=revise, regression=regression, recover=recover)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*cases, "all"])
    parser.add_argument("--out", type=Path, required=True, help="A new output directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(status="INCOMPLETE", release="BLOCKED", cases={})
    for name, func in cases.items():
        if args.case not in (name, "all"):
            continue
        try:
            report["cases"][name] = func(args.out / name)
        except Exception as exc:
            report.update(status="FAILED", failedCase=name, reason=str(exc))
            save(args.out / "report.json", report)
            raise
        save(args.out / "report.json", report)
        print(name, "PASS", json.dumps(report["cases"][name], ensure_ascii=False), flush=True)
    report["status"] = "REPLAY_OK"
    save(args.out / "report.json", report)
    print("REPLAY_OK | release BLOCKED")


if __name__ == "__main__":
    main()
