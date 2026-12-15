"""Rebuild the package and verify the BYTES INSIDE THE ZIP.

Verification reads js/index.js straight out of the zip, so "verified" and
"shipped" are the same bytes. This is the gate that was missing when a stale
build was delivered once.
"""
import hashlib
import io
import json
import os
import re
import sys
import zipfile

W = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace\eda-overlap-ext"
ZIP = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace\eda-overlap-ext.zip"
VERSION = "5.3.0"

REQUIRED_FIXES = [
    ("SVG path parser handles relative commands", "function pathExtent("),
    ("drawn outline preferred over bodyBBox", "function buildBodies("),
    ("text must cut across the symbol", "coversSymbol"),
    ("net symbols tested by segments", "netSyms[j].segs"),
    ("text width from AFM table", "function textWidth("),
    ("duplicate texts deduped", "seen[key]"),
    ("pin names identified by group", "inPinGroup"),
    ("pin positions from primitive API", "pins = primPins"),
    ("test points excluded from wire-through check", "body.pins && body.pins.length <= 1"),
    ("test points excluded from body overlap pairs", "pi <= 1 && pj <= 1"),
    ("wire end on a pin stub counts as attached", "pointOnSegment(p, stubs[st][0], stubs[st][1], PIN_TOL)"),
    ("net label must not touch a body", "kind: \"LBL-SYM\""),
    ("net label must not touch pin text", "kind: \"LBL-PIN\""),
    ("net labels must not overlap", "kind: \"LBL-LBL\""),
    ("part attr must not cover pin text", "kind: \"ATTR-PIN\""),
    ("redundant GND label beside a ground symbol", "kind: \"LBL-GND\""),
    ("net label must not cover designator/value", "kind: \"LBL-ATTR\""),
    ("net label must not touch a net symbol name", "kind: \"LBL-NET\""),
    ("net label must not touch net symbol geometry", "kind: \"LBL-NETSYM\""),
    ("net symbol geometry must not cross a wire", "kind: \"FLAG-WIRE\""),
    ("wire must not land on a pin stub", "kind: \"WIRE-PIN-STUB\""),
    ("ground name must not land on another net symbol", "kind: \"NET-NAME-OVER-NET\""),
]
REQUIRED_EXPORTS = ["runCheck", "clearMarkers", "lintJSON", "describePage",
                    "applyFix", "getRules", "getVersion"]
REQUIRED_CLI = ["cli-lint.js", "cli-describe.js", "cli-apply.js"]


def main():
    # 1) stamp version into source
    src_path = os.path.join(W, "js", "index.js")
    src = io.open(src_path, encoding="utf-8").read()
    src = re.sub(r'var EXT_VERSION = "[^"]*";', 'var EXT_VERSION = "%s";' % VERSION, src)
    io.open(src_path, "w", encoding="utf-8", newline="\n").write(src)

    # 2) manifest
    mp = os.path.join(W, "extension.json")
    man = json.load(io.open(mp, encoding="utf-8"))
    man["version"] = VERSION
    io.open(mp, "w", encoding="utf-8", newline="\n").write(
        json.dumps(man, ensure_ascii=False, indent=2))

    # 3) build
    if os.path.exists(ZIP):
        os.remove(ZIP)
    z = zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED)
    for rel in ("extension.json", "js/index.js", "README.md",
                "cli-lint.js", "cli-describe.js", "cli-apply.js"):
        z.write(os.path.join(W, rel.replace("/", os.sep)), rel)
    z.close()

    # 4) verify PACKED bytes
    z = zipfile.ZipFile(ZIP)
    names = z.namelist()
    packed = z.read("js/index.js").decode("utf-8")
    pman = json.loads(z.read("extension.json").decode("utf-8"))

    checks = [
        ("zip members use forward slashes", all("\\" not in n for n in names)),
        ("extension.json at zip root", "extension.json" in names),
        ("manifest entry exists in zip", pman.get("entry") in names),
        ("uuid matches the app rule",
         bool(re.fullmatch(r"[a-z0-9]{32}", pman.get("uuid", "")))
         and pman.get("uuid") != "0" * 32
         and not pman.get("uuid", "").startswith("builtin")),
        ("name/version/entry present",
         all(pman.get(k) for k in ("name", "version", "entry"))),
    ]
    for label, needle in REQUIRED_FIXES:
        checks.append(("packed source: " + label, needle in packed))

    m = re.search(r'var EXT_VERSION = "([^"]+)";', packed)
    checks.append(("packed EXT_VERSION equals manifest", bool(m) and m.group(1) == pman.get("version")))

    for fn in REQUIRED_EXPORTS:
        direct = ("    %s: %s," % (fn, fn)) in packed
        inline = re.search(r'^    %s:\s*function\b' % re.escape(fn), packed, re.M) is not None
        checks.append(("exports " + fn, direct or inline))

    for f in REQUIRED_CLI:
        present = f in names
        checks.append(("ships " + f, present))
        if present:
            checks.append(("  " + f + " calls the external API",
                           "external.figureCheck" in z.read(f).decode("utf-8")))

    checks.append(("no autoFix/planFixes leftovers",
                   "autoFix" not in packed and "planFixes" not in packed))

    print("=== %s v%s ===" % (pman.get("name"), pman.get("version")))
    bad = 0
    for label, ok in checks:
        print(("  PASS  " if ok else "  FAIL  ") + label)
        if not ok:
            bad += 1

    print("\nsha256(js/index.js in zip) =", hashlib.sha256(packed.encode("utf-8")).hexdigest()[:16])
    print("zip size =", os.path.getsize(ZIP), "bytes")
    print("\n" + ("PACKAGE OK - safe to deliver" if bad == 0
                  else "%d CHECK(S) FAILED - DO NOT DELIVER" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
