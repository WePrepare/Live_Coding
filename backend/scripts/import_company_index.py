"""Rebuild app/data/company_index.json from app/data/company_problems.csv.

Columns: company, problem_id, source, focus (focus is optional; the first non-empty one per company wins).
Every problem_id must exist in the problem bank and every row needs a source, so the index never points
at a problem we can't serve or at data of unknown origin.

Run: cd backend && python scripts/import_company_index.py [--check]
--check exits 1 if the JSON on disk is not what the CSV would produce (used in tests / CI).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
CSV_FILE = DATA / "company_problems.csv"
JSON_FILE = DATA / "company_index.json"


def build(rows, known_ids) -> dict:
    companies: dict[str, dict] = {}
    for n, row in enumerate(rows, start=2):                     # line 1 is the header
        company = (row.get("company") or "").strip()
        pid = (row.get("problem_id") or "").strip()
        source = (row.get("source") or "").strip()
        if not company or not pid:
            raise ValueError(f"line {n}: company and problem_id are required")
        if not source:
            raise ValueError(f"line {n}: source is required (where did this mapping come from?)")
        if pid not in known_ids:
            raise ValueError(f"line {n}: unknown problem_id '{pid}'")
        c = companies.setdefault(company, {"focus": "", "problems": []})
        if not c["focus"]:
            c["focus"] = (row.get("focus") or "").strip()
        if pid not in c["problems"]:
            c["problems"].append(pid)
    return {"version": 1, "companies": dict(sorted(companies.items()))}


def render(index: dict) -> str:
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    from app.problems import PROBLEMS
    with CSV_FILE.open(newline="", encoding="utf-8") as f:
        index = build(csv.DictReader(f), set(PROBLEMS))
    text = render(index)
    if "--check" in argv:
        ok = JSON_FILE.exists() and JSON_FILE.read_text(encoding="utf-8") == text
        print("company_index.json is up to date" if ok else "company_index.json is stale: run scripts/import_company_index.py")
        return 0 if ok else 1
    JSON_FILE.write_text(text, encoding="utf-8")
    print(f"wrote {JSON_FILE.name}: {len(index['companies'])} companies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
