import json
import re
from collections import Counter
from pathlib import Path
from k6_parse_netlist import parse

root = Path(__file__).resolve().parent
old_path = root / "k9_finalize.net"
new_path = root / "k9_online_reopen.net"

def components(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    result = {}
    for block in re.findall(r"\[\r?\n(.*?)\r?\n\]", text, flags=re.S):
        lines = [line.strip() for line in re.split(r"[\r\n]+", block) if line.strip()]
        if "DESIGNATOR" not in lines:
            continue
        designator = lines[lines.index("DESIGNATOR") + 1]
        result[designator] = Counter(lines)
    return result

old_nets = parse(str(old_path))
new_nets = parse(str(new_path))
old_components = components(old_path)
new_components = components(new_path)
net_differences = {
    name: {"before": old_nets.get(name), "after": new_nets.get(name)}
    for name in sorted(set(old_nets) | set(new_nets))
    if old_nets.get(name) != new_nets.get(name)
}
component_differences = {
    name: {"beforePresent": name in old_components, "afterPresent": name in new_components, "sameContent": old_components.get(name) == new_components.get(name)}
    for name in sorted(set(old_components) | set(new_components))
    if old_components.get(name) != new_components.get(name)
}
result = {
    "byteIdentical": old_path.read_bytes() == new_path.read_bytes(),
    "sameNetworks": not net_differences,
    "networkCountBefore": len(old_nets),
    "networkCountAfter": len(new_nets),
    "networkDifferences": net_differences,
    "sameComponents": not component_differences,
    "componentCountBefore": len(old_components),
    "componentCountAfter": len(new_components),
    "componentDifferences": component_differences,
}
(root / "k9_online_reopen_compare.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["sameNetworks"] and result["sameComponents"] else 1)
