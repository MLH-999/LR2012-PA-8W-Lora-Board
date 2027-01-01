"""Verify the three LR2012 downloads against their extracted EDA project sources, offline."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "hardware"
TARGETS = {
    "board1": ("Board1", "PCB1", ["P21", "P22", "P23"]),
    "board2": ("Board2", "PCB2", ["P1", "P2", "P3", "P4"]),
    "mini": ("Board1", "PCB1", ["P1", "P2"]),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def documents(data):
    result = {}
    for doc in re.split(r'(?m)(?=^\{"type":"DOCHEAD")', data.decode("utf-8-sig").replace("\r\n", "\n")):
        if not doc.strip():
            continue
        header = json.loads(doc.partition("\n")[0].split("||", 1)[1].removesuffix("|"))
        key = (header["docType"], header["uuid"])
        require(key not in result, "Duplicate document " + str(key))
        result[key] = doc.rstrip("|\n")
    return result


def single(mapping):
    entry, = mapping.values()
    return entry


def check_project(key):
    folder = ROOT / key
    review = json.loads((folder / "review.json").read_bytes())
    archive = folder / review["project"]
    project = folder / "source" / (archive.stem + ".eprj3")
    profile = json.loads(project.read_bytes())["profile"]
    board, pcb, sheets = TARGETS[key]
    require(single(profile["boards"])["title"] == board, "Board name")
    require(single(profile["pcbs"])["title"] == pcb, "PCB name")
    require(sorted(v["title"] for v in profile["sheets"].values()) == sheets, "Schematic pages")
    with ZipFile(archive) as z:
        require(z.testzip() is None, "Damaged EPRO2")
        require(json.loads(z.read("project2.json"))["title"] == archive.stem, "Project name")
        source = z.read(archive.stem + ".epru")
    docs = documents(source)
    if key == "mini":
        require(b"LR2021" not in source and b"LR2012" in source and b"REV B" in source, "MINI naming")
    for kind, group in [("BOARD", "boards"), ("SCH", "schematics"), ("SCH_PAGE", "sheets"), ("PCB", "pcbs")]:
        require({uid for tag, uid in docs if tag == kind} == set(profile[group]), "Tree " + kind)
    for kind, ext, group in [("SCH_PAGE", "esch2", "sheets"), ("PCB", "epcb2", "pcbs")]:
        for uid, row in profile[group].items():
            filename = row["title"] + "." + ext
            file, = project.parent.rglob(filename)
            require(documents(file.read_bytes())[kind, uid] == docs[kind, uid], "Changed " + filename)
    raw = docs["PCB", single(profile["pcbs"])["uuid"]]
    counts = Counter(json.loads(row.partition("||")[0])["type"] for row in raw.split("\n") if row)
    for primitive, expected in review["documentRecords"].items():
        require(counts[primitive] == expected, "Changed count " + primitive)
    print(key, pcb, ", ".join(sheets), "components", counts["COMPONENT"], "vias", counts["VIA"], "MATCH")


def main():
    files = {}
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, path = line.split("  ", 1)
        require(path not in files and re.fullmatch(r"[0-9a-f]{64}", expected), "Invalid checksum entry")
        files[path] = expected
    required = {f.relative_to(ROOT).as_posix() for board in TARGETS for f in (ROOT / board).rglob("*")
                if f.is_file() and f.suffix != ".md"}
    require(set(files) == required, "Inventory changed")
    for path in sorted(files):
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == files[path], "Changed " + path)
    for key in TARGETS:
        check_project(key)
    print("Files verified", len(files), "| design release BLOCKED")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit("CHECK_FAILED " + str(error))
