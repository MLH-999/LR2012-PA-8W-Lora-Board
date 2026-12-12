from pathlib import Path
import json
import eda_local

root = Path(__file__).resolve().parent
sessions = {
    "rf": "dcee805e-9c6a-4e82-9a3d-3e0c6539b4cb",
    "battery": "fd31b280-17a4-4471-b5de-cfe1e3a95d0b",
}
results = {}
for name, sid in sessions.items():
    eda_local.SID = sid
    results[name] = eda_local.run(code="""
const project = await eda.dmt_Project.getCurrentProjectInfo();
const pages = await eda.dmt_Schematic.getAllSchematicsInfo();
return {project, pages};
""", timeout="120000")
(root / "case5_r1_inspect.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(results, ensure_ascii=False, indent=2))
