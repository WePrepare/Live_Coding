"""Add pattern-based company practice sets to app/data/company_problems.csv.

Source of the company -> pattern data: the README table of github.com/nishant-Tiwari24/company-wise-dsa
(one pattern tip per company; the repo's per-company question lists are off-repo and not used).
The tips below are paraphrased. A company's set is every problem in our bank that practises one of
the patterns its tip names. That is practice for the company's focus, NOT a record of questions the
company asked, so every row written here has source "pattern-match".

Rows from other sources (for example "weprepare-curated") are kept as they are. Only "pattern-match"
rows are rebuilt, so the script can be re-run after adding problems or editing PATTERN_PROBLEMS.

Run: cd backend && python scripts/derive_pattern_sets.py && python scripts/import_company_index.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.problems import PROBLEMS  # noqa: E402
from app.practice import CATALOG  # noqa: E402

CSV_FILE = Path(__file__).resolve().parents[1] / "app" / "data" / "company_problems.csv"
SOURCE = "pattern-match"

# The original bank has multiple patterns per exercise.
PATTERN_PROBLEMS: dict[str, list[str]] = {
    "arrays": ["two-sum", "contains-duplicate", "best-time-to-buy-and-sell-stock",
               "product-of-array-except-self", "max-subarray"],
    "hashing": ["two-sum", "contains-duplicate", "valid-anagram", "longest-consecutive-sequence",
                "longest-unique-substring"],
    "strings": ["valid-anagram", "valid-palindrome", "longest-unique-substring", "valid-parentheses"],
    "prefix sums": ["product-of-array-except-self", "max-subarray"],
    "sliding window": ["longest-unique-substring"],
    "two pointers": ["valid-palindrome", "container-with-most-water", "trapping-rain-water"],
    "stack": ["valid-parentheses", "daily-temperatures"],
    "dp": ["max-subarray", "house-robber", "coin-change"],
    "binary search": ["binary-search", "find-minimum-in-rotated-sorted-array", "search-in-rotated-sorted-array"],
    "sorting": ["merge-intervals"],
    "intervals": ["merge-intervals"],
    "greedy": ["best-time-to-buy-and-sell-stock", "container-with-most-water"],
    "graph": ["number-of-islands"],          # graph and matrix traversal, BFS / DFS
    "recursion": ["number-of-islands"],
    "divide and conquer": ["binary-search", "max-subarray"],
    "backtracking": [], "heap": [], "bit": [], "linked lists": [], "trees": [],
}

for item in CATALOG:
    PATTERN_PROBLEMS[item["pattern"]].append(item["fn"].replace("_", "-"))

# company, focus (paraphrase of the repo's tip), patterns the tip names
TIPS: list[tuple[str, str, list[str]]] = [
    ("Google", "Backtracking and dynamic programming.", ["backtracking", "dp"]),
    ("Microsoft", "Binary search and greedy algorithms.", ["binary search", "greedy"]),
    ("Amazon", "Sliding window, heaps and DFS/BFS.", ["sliding window", "heap", "graph"]),
    ("Facebook", "Recursion, graphs and bit manipulation.", ["recursion", "graph", "bit"]),
    ("Apple", "Dynamic programming and divide and conquer.", ["dp", "divide and conquer"]),
    ("Adobe", "Sorting and searching.", ["sorting", "binary search"]),
    ("Goldman Sachs", "Arrays, hashing and strings.", ["arrays", "hashing", "strings"]),
    ("Uber", "Graphs, BFS/DFS and shortest paths.", ["graph"]),
    ("LinkedIn", "Two pointers and sliding window.", ["two pointers", "sliding window"]),
    ("Netflix", "Dynamic programming, including on trees.", ["dp", "trees"]),
    ("Twitter", "Greedy algorithms and intervals.", ["greedy", "intervals"]),
    ("Dropbox", "Recursion and binary search on sorted arrays.", ["recursion", "binary search"]),
    ("Airbnb", "Graph traversal and backtracking.", ["graph", "backtracking"]),
    ("Salesforce", "Greedy algorithms and dynamic programming.", ["greedy", "dp"]),
    ("Oracle", "Matrix traversal and dynamic programming.", ["graph", "dp"]),
    ("PayPal", "Binary search and sorting.", ["binary search", "sorting"]),
    ("Walmart", "Hashing, prefix sums and arrays.", ["hashing", "prefix sums", "arrays"]),
    ("Expedia", "Stack problems and recursion.", ["stack", "recursion"]),
    ("Snap", "Graphs and dynamic programming.", ["graph", "dp"]),
    ("Yahoo", "Linked lists and recursion.", ["linked lists", "recursion"]),
    ("DoorDash", "Binary trees and backtracking.", ["trees", "backtracking"]),
    ("Stripe", "Greedy algorithms and string manipulation.", ["greedy", "strings"]),
    ("Lyft", "Two pointers and sliding window.", ["two pointers", "sliding window"]),
    ("Intuit", "Backtracking and dynamic programming.", ["backtracking", "dp"]),
    ("IBM", "Dynamic programming and recursion.", ["dp", "recursion"]),
    ("Atlassian", "Graph traversal and dynamic programming.", ["graph", "dp"]),
    ("Reddit", "Hashing and bit manipulation.", ["hashing", "bit"]),
    ("Pinterest", "Recursion and divide and conquer.", ["recursion", "divide and conquer"]),
    ("Spotify", "Sorting, searching and heaps.", ["sorting", "binary search", "heap"]),
    ("Bloomberg", "Arrays, dynamic programming and graphs.", ["arrays", "dp", "graph"]),
    ("Cisco", "Linked lists and dynamic programming.", ["linked lists", "dp"]),
    ("ByteDance", "Sorting and binary search.", ["sorting", "binary search"]),
    ("Tesla", "Graph traversal and dynamic programming.", ["graph", "dp"]),
    ("TikTok", "Dynamic programming and recursion.", ["dp", "recursion"]),
    ("Nvidia", "Bit manipulation and backtracking.", ["bit", "backtracking"]),
]


def main() -> int:
    for pat, ids in PATTERN_PROBLEMS.items():
        for pid in ids:
            if pid not in PROBLEMS:
                print(f"pattern '{pat}' lists unknown problem '{pid}'", file=sys.stderr)
                return 1
    with CSV_FILE.open(newline="", encoding="utf-8") as f:
        kept = [r for r in csv.DictReader(f) if r["source"] != SOURCE]
    have = {(r["company"], r["problem_id"]) for r in kept}
    has_focus = {r["company"] for r in kept if r["focus"]}
    added, empty = [], []
    for company, focus, patterns in TIPS:
        ids = list(dict.fromkeys(pid for p in patterns for pid in PATTERN_PROBLEMS[p]))
        if not ids and not any(c == company for c, _ in have):
            empty.append((company, patterns))
            continue
        for pid in ids:
            if (company, pid) in have:
                continue
            added.append({"company": company, "problem_id": pid, "source": SOURCE,
                          "focus": focus if company not in has_focus else ""})
            have.add((company, pid))
            has_focus.add(company)
    with CSV_FILE.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["company", "problem_id", "source", "focus"], lineterminator="\n")
        w.writeheader()
        w.writerows(kept + added)
    print(f"kept {len(kept)} rows from other sources, wrote {len(added)} {SOURCE} rows")
    for company, patterns in empty:
        print(f"no set for {company}: its tip ({', '.join(patterns)}) has no problem in the bank yet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
