from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
BASE = (ROOT / "empty_fp_source.txt").read_text(encoding="utf-8").rstrip("\n")
MM = 39.37007874015748
CLIENT = "61946b088a112273"


def normalize(line, title):
    if "||" not in line:
        return line
    head, payload = line.split("||", 1)
    payload = payload.rstrip("|")
    try:
        obj = json.loads(payload)
    except Exception:
        return line
    if '"type":"META"' in head:
        obj["title"] = title
        obj.setdefault("description", "")
        obj.setdefault("source", "")
    if '"type":"ATTR"' in head and obj.get("key") == "Footprint":
        obj["value"] = title
    if '"type":"PAD"' in head:
        for key, value in (("connectMode", None), ("spokeSpace", None), ("spokeWidth", None), ("spokeAngle", None), ("padLen", 0)):
            obj.setdefault(key, value)
    if '"type":"PRIMITIVE"' in head:
        obj.setdefault("display", True)
        obj.setdefault("pick", True)
    if '"type":"PREFERENCE"' in head:
        obj.setdefault("preferenceConfig", {})
    return head + "||" + json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "|"


def pad(eid, number, cx, width, height, z):
    payload = {
        "groupId": 0,
        "netName": "",
        "layerId": 1,
        "num": str(number),
        "centerX": round(cx, 3),
        "centerY": 0,
        "padAngle": 0,
        "hole": None,
        "defaultPad": {"padType": "RECT", "width": round(width, 3), "height": round(height, 3), "radius": 0},
        "specialPad": [],
        "padOffsetX": 0,
        "padOffsetY": 0,
        "relativeAngle": 0,
        "plated": True,
        "padType": "NORMAL",
        "topSolderExpansion": 1.969,
        "bottomSolderExpansion": 1.969,
        "topPasteExpansion": 0,
        "bottomPasteExpansion": 0,
        "locked": False,
        "zIndex": z,
        "connectMode": None,
        "spokeSpace": None,
        "spokeWidth": None,
        "spokeAngle": None,
        "padLen": 0,
    }
    return '{"type":"PAD","ticket":%d,"id":"%s","client":"%s"}||%s|' % (
        1400 + z, eid, CLIENT, json.dumps(payload, separators=(",", ":"))
    )


def generate(filename, title, pitch_mm, pad_width_mm, pad_height_mm):
    lines = [normalize(line, title) for line in BASE.split("\n") if line.strip()]
    lines = [line for line in lines if not line.startswith('{"type":"DOCHEAD"}||')]
    lines.extend([
        pad("P1", 1, -pitch_mm * MM / 2, pad_width_mm * MM, pad_height_mm * MM, 1),
        pad("P2", 2, pitch_mm * MM / 2, pad_width_mm * MM, pad_height_mm * MM, 2),
    ])
    text = "\n".join(lines) + "\n"
    (ROOT / filename).write_text(text, encoding="utf-8", newline="\n")
    print(title, "pads=2", "pitch_mm=", pitch_mm, "chars=", len(text))


generate("case3_coil_l31_source.txt", "AIR-COIL-SMD_4T-ID1.2-D0.4-P5.0", 5.0, 2.5, 3.0)
generate("case3_coil_l32_source.txt", "AIR-COIL-SMD_8T-ID1.5-D0.8-P10.0", 10.0, 3.0, 4.0)
