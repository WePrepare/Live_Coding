"""Company practice sets: importer rules, the additive API changes, and the frontend caller."""
import csv
import io
import sys
from pathlib import Path

import pytest

from app import company_index
from app.problems import PROBLEMS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import import_company_index as imp  # noqa: E402

FRONTEND = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text(encoding="utf-8")


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_importer_builds_and_dedupes():
    idx = imp.build(rows("company,problem_id,source,focus\nAcme,two-sum,x,Hashing\nAcme,two-sum,x,\nAcme,binary-search,x,\n"), set(PROBLEMS))
    assert idx["companies"]["Acme"] == {"focus": "Hashing", "problems": ["two-sum", "binary-search"]}


@pytest.mark.parametrize("text,msg", [
    ("company,problem_id,source,focus\nAcme,nope,x,\n", "unknown problem_id"),
    ("company,problem_id,source,focus\nAcme,two-sum,,\n", "source is required"),
    ("company,problem_id,source,focus\n,two-sum,x,\n", "required"),
])
def test_importer_rejects_bad_rows(text, msg):
    with pytest.raises(ValueError, match=msg):
        imp.build(rows(text), set(PROBLEMS))


def test_committed_json_matches_csv():
    with imp.CSV_FILE.open(newline="", encoding="utf-8") as f:
        want = imp.render(imp.build(csv.DictReader(f), set(PROBLEMS)))
    assert imp.JSON_FILE.read_text(encoding="utf-8") == want


def test_pattern_matches_reference_real_problems_and_sets_are_nonempty():
    with imp.CSV_FILE.open(newline="", encoding="utf-8") as f:
        matches = [row for row in csv.DictReader(f) if row["source"] == "pattern-match"]
    assert matches
    for row in matches:
        assert row["problem_id"] in PROBLEMS, row
    assert company_index.COMPANIES
    for name, entry in company_index.COMPANIES.items():
        assert entry["problems"], name


def test_index_only_references_real_problems():
    for c in company_index.COMPANIES.values():
        assert set(c["problems"]) <= set(PROBLEMS)


def test_list_is_unchanged_without_filter_and_only_gains_a_field(client):
    items = client.get("/v1/coding/problems").json()
    assert [p["id"] for p in items] == list(PROBLEMS)
    for p in items:
        assert {"id", "title", "difficulty"} <= set(p)       # nothing dropped
        assert isinstance(p["companies"], list)


def test_filter_by_company_is_case_insensitive(client):
    a = client.get("/v1/coding/problems?company=amazon").json()
    assert a and {p["id"] for p in a} == set(company_index.COMPANIES["Amazon"]["problems"])
    assert all("Amazon" in p["companies"] for p in a)


def test_unknown_company_gives_empty_list_not_an_error(client):
    r = client.get("/v1/coding/problems?company=Nonexistent")
    assert r.status_code == 200 and r.json() == []


def test_companies_route(client):
    d = client.get("/v1/coding/companies").json()
    names = {c["name"] for c in d}
    assert {"Google", "Amazon"} <= names
    assert all({"name", "focus", "problem_count"} <= set(c) for c in d)


def test_problem_detail_is_unchanged(client):
    assert "companies" not in client.get("/v1/coding/problems/two-sum").json()


def test_frontend_uses_company_filter():
    assert "/companies" in FRONTEND and "company=" in FRONTEND
