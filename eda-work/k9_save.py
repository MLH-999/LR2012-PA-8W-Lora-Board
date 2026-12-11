import json
from eda_local import run

result = run(code="return await eda.sch_Document.save();", timeout="120000")
print(json.dumps(result, ensure_ascii=False, indent=2))
