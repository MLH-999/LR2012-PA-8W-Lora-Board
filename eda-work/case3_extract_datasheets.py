from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
JOBS = [
    ("HTL7G06S009P_datasheet.pdf", "case3_htl_datasheet_text.txt"),
    ("LR2012_eval_module_sch_layout.pdf", "case3_lr2012_eval_text.txt"),
    ("SKY13330-397LF_datasheet.pdf", "case3_sky13330_datasheet_text.txt"),
]
KEYWORDS = ("7.2", "idq", "p1db", "thermal", "bom", "pin", "quiescent", "maximum", "input power", "p0.1db")

for pdf_name, text_name in JOBS:
    reader = PdfReader(ROOT / "docs" / pdf_name)
    pages = [page.extract_text() or "" for page in reader.pages]
    output = ROOT / "eda-work" / text_name
    output.write_text("\n\n".join(f"===== PAGE {i} =====\n{text}" for i, text in enumerate(pages, 1)), encoding="utf-8")
    matches = {}
    for keyword in KEYWORDS:
        found = [i for i, text in enumerate(pages, 1) if keyword.lower() in text.lower()]
        if found:
            matches[keyword] = found
    print(pdf_name, "pages=", len(pages), "output=", output.name)
    print(matches)
