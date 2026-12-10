# 极简CLI包装：eda_local.run(code=..., timeout=...) -> value
import subprocess, json, re, tempfile, os
CLI = "G:/工作/JLCDFMApp-setup-x86_64-3.1.6/lceda-pro/lceda-pro.exe"
SID = "12b99d8f-242c-4808-ae74-6a8718685c02"
def run(code=None, code_file=None, timeout="120000", args=None):
    path = None
    cmd = [CLI, "invoke", "--session", SID, "--timeout", timeout]
    if code is not None:
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(code); path = f.name
        cmd += ["--code-file", path]
    else:
        cmd += ["--code-file", code_file]
    if args: cmd += ["--args", json.dumps(args)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    raw = p.stdout
    m = re.search(r'\{"ok".*', raw, re.S)
    if not m: raise RuntimeError("no json: " + raw[-500:] + p.stderr[-300:])
    d = json.loads(m.group(0))
    if not d.get('ok'): raise RuntimeError(json.dumps(d.get('error'), ensure_ascii=False))
    if path and os.path.exists(path): os.unlink(path)
    return d.get('value')
