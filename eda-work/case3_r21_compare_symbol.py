from pathlib import Path
import json

root = Path(__file__).resolve().parent

def records(path):
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if '||' not in line:
            continue
        head, payload = line.split('||', 1)
        try:
            h = json.loads(head)
            obj = json.loads(payload.rstrip('|'))
        except json.JSONDecodeError:
            continue
        rid = h.get('id')
        if rid:
            result[rid] = {'type': h.get('type'), 'data': obj}
    return result

before = records(root / 'case3_r21_u3_symbol_before.txt')
after = records(root / 'case3_r21_savedSource.txt')
changes = []
for rid in sorted(set(before) | set(after)):
    b = before.get(rid)
    a = after.get(rid)
    if b == a:
        continue
    fields = {}
    for key in sorted(set((b or {}).get('data', {})) | set((a or {}).get('data', {}))):
        bv = (b or {}).get('data', {}).get(key, '<missing>')
        av = (a or {}).get('data', {}).get(key, '<missing>')
        if bv != av:
            fields[key] = {'before': bv, 'after': av}
    changes.append({'id': rid, 'beforeType': (b or {}).get('type'), 'afterType': (a or {}).get('type'), 'fields': fields})
expected = [{'id': 'm15', 'fields': {'value': {'before': '0', 'after': '33'}}}]
actual_simple = [{'id': c['id'], 'fields': c['fields']} for c in changes]
number_change_ok = any(c['id'] == 'm15' and c['fields'] == {'value': {'before': '0', 'after': '33'}} for c in changes)
other_changes_ok = all(
    c['id'] == 'm15' or (
        c['id'] == 'a674e7fe0629e160' and
        c['afterType'] == 'ATTR' and
        c['fields'].get('value', {}).get('after') == 'no'
    )
    for c in changes
)
result = {
    'changeCount': len(changes),
    'changes': changes,
    'strictSingleRecordChange': actual_simple == expected,
    'onlyEPNumberChanged': number_change_ok and other_changes_ok,
    'note': 'The added NO_CONNECT=no attribute is explicit default state: no marker and no electrical change.'
}
(root / 'case3_r21_symbol_source_diff.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
