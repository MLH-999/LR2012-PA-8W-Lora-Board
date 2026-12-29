"""Run a frozen, offline TPS63020 placement comparison or check one new answer."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
import platform
import numpy
import shapely

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = ROOT / "tools/lceda-r3"
sys.path.insert(0, str(TOOLS))
from verify import F, baseline, load, save, rescue
from core import check, digest
from rescue import inputs

CASES = {"kimi1": F/"round1", "hy1": HERE/"hy/round1", "kimi2": F/"round2",
         "hy2": HERE/"hy/round2", "hy3": HERE/"hy/round3"}
VERSION = "RC30.2-R3"
SETTINGS = dict(attempts=4, limit=4, orient_banks=True)


def sha(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def manifest():
    paths = [F/n for n in ("board.json", "policy.json", "intent.json", "plan.json")]
    paths += [folder/n for folder in CASES.values() for n in ("answers.json", "question.txt")]
    paths += [HERE/"prompt.txt", HERE/"compare.py", TOOLS/"verify.py"]
    paths += sorted((TOOLS/"lceda-pcb/scripts").glob("*.py"))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}


def validate(board, answer):
    allowed = set(board["parts"]) - set(board["fixed"])
    inputs(board, answer, allowed)
    poses = answer["candidates"]
    check(len(poses) == 3, "EXPECTED_THREE_CANDIDATES")
    keys = {tuple((k, *p[k]) for k in sorted(p)) for p in poses}
    check(len(keys) == 3, "DUPLICATE_CANDIDATE")
    return allowed


def summarize(folder):
    r = load(folder/"report.json")
    result = dict(selected=r["selected"], status=r["status"], release=r["release"],
                  origin=r.get("origin"), reason=r.get("reason"))
    for kind in ("raw", "assisted"):
        if kind not in r:
            continue
        d = folder/kind
        trials = load(d/"trials.json")
        t = r[kind]
        check(t["routePassed"] == len({x["candidate"] for x in trials if x["status"] == "PASS"}),
              "DOUBLE_COUNT")
        result[kind] = dict(t, trialsHash=digest(trials))
        if t["winner"] is not None:
            result[kind]["routeHash"] = digest(load(d/"route.json"))
    check(r["release"] == "BLOCKED", "RELEASE")
    check(r["raw"]["placements"] == 3, "WRONG_DENOMINATOR")
    check(not r["raw"]["routePassed"] or ("assisted" not in r and r["selected"] == "raw"),
          "OVERRIDDEN")
    return result


def run_one(board, ans, out):
    allowed = validate(board, ans)
    out.mkdir()
    rescue(board, ans, allowed, out, policy=load(F/"policy.json"), **SETTINGS)
    return summarize(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="New output directory")
    ap.add_argument("--new", type=Path, help="Untouched JSON answer to prompt.txt")
    for key in ("vendor", "model", "host"):
        ap.add_argument("--"+key)
    args = ap.parse_args()
    meta = [args.vendor, args.model, args.host]
    if (args.new and not all(x and x.strip() for x in meta)) or (not args.new and any(meta)):
        ap.error("Use --new, --vendor, --model and --host together")
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(version=VERSION, settings=SETTINGS, status="INCOMPLETE", release="BLOCKED",
                  python=platform.python_version(), numpy=numpy.__version__, shapely=shapely.__version__,
                  cases={})
    try:
        frozen = manifest()
        check(frozen == load(HERE/"inputs.json"), "INPUTS_CHANGED")
        board = baseline()
        report.update(inputsHash=digest(frozen), baseline=digest(board))
        if args.new:
            report["metadata"] = dict(vendor=args.vendor, model=args.model, host=args.host,
                                      promptHash=sha(HERE/"prompt.txt"), attribution="self-reported")
            check(args.new.stat().st_size <= 128*1024, "ANSWER_TOO_LARGE")
            stored = args.out/"answer.json"
            stored.write_bytes(args.new.read_bytes())
            report["answerHash"] = sha256(stored.read_bytes()).hexdigest()
            old = [k for k, d in CASES.items() if load(d/"answers.json") == load(stored)]
            report["matchesHistoricalAnswer"] = old
            answers = {"new": stored}
        else:
            expected = load(HERE/"expected.json")
            check({k: summarize(HERE/"runs"/k) for k in CASES} == expected, "EVIDENCE_MISMATCH")
            answers = {k: d/"answers.json" for k, d in CASES.items()}
        for name, path in answers.items():
            report["active"] = name
            save(args.out/"summary.json", report)
            row = run_one(board, load(path), args.out/name)
            report["cases"][name] = row
            print(name, "ready", row["raw"]["ready"], "raw", row["raw"]["routePassed"],
                  "selected", row["selected"] or "NONE", flush=True)
        report.pop("active")
        if args.new:
            report["status"] = {"raw": "RAW_PASS", "assisted": "ASSISTED_ONLY",
                                None: "NO_ROUTE"}[row["selected"]]
        else:
            check(report["cases"] == expected, "REPLAY_MISMATCH")
            report["status"] = "REPLAY_MATCH"
    except Exception as exc:
        report.update(status="ERROR", reason=str(exc)[:300])
        raise
    finally:
        save(args.out/"summary.json", report)
    print(report["status"], "| release BLOCKED")
    return 0 if report["status"] in ("RAW_PASS", "REPLAY_MATCH") else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError) as exc:
        sys.exit("CHECK_FAILED " + str(exc))
