import json
import re
import sys
from pathlib import Path


def parse(path):
    text = Path(path).read_text(encoding='utf-8')
    lines = [line.strip() for line in re.split(r'[\r\n]+', text)]
    nets = {}
    i = 0
    while i < len(lines):
        if lines[i] == '(' and i + 2 < len(lines):
            name = lines[i + 1]
            pins = []
            j = i + 2
            while j < len(lines) and lines[j] != ')':
                m = re.match(r'^([A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)?)-([0-9]+)\s+', lines[j])
                if m:
                    pins.append(m.group(1) + '-' + m.group(2))
                j += 1
            if j < len(lines):
                nets[name] = pins
                i = j + 1
                continue
        i += 1
    return nets


if __name__ == '__main__':
    nets = parse(sys.argv[1])
    if len(sys.argv) > 2:
        wanted = sys.argv[2:]
        out = {k: nets.get(k) for k in wanted}
    else:
        out = nets
    print(json.dumps(out, ensure_ascii=False, indent=2))
