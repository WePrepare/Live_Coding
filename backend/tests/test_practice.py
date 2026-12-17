"""Practice bank coverage and independent answers, separate from reference generation."""

from collections import Counter
from itertools import combinations, pairwise, product

from app.company_index import COMPANIES
from app.practice import CATALOG
from app.problems import PROBLEMS


def test_practice_catalog(client):
    problems = client.get("/v1/coding/problems").json()
    counts = Counter(p["topic"] for p in problems)
    assert len({p["id"] for p in problems}) == len(problems) >= 150
    assert len(counts) >= 12 and all(counts)
    assert counts["Strings"] >= 8
    assert {"DoorDash", "Nvidia"} <= COMPANIES.keys()
    for item in CATALOG:
        p = PROBLEMS[item["fn"].replace("_", "-")]
        assert p.summary()["topic"] == item["topic"]
        assert len(set(p.hints)) == 4
        assert len({t.expected for t in p.all_tests()}) >= 2, p.id
        assert all(len(t.args) == len(p.params) for t in p.scaling_inputs())


def test_structured_problems():
    answers = [
        ("loop-entry", [[3, 2, 3, 1]], 3),
        ("jump-links", [[3, 2, 3, 1], 10**9], 3),
        ("first-merge", [[2, 3, 3, -1], 1], 3),
        ("tree-diameter", [[-1, 0, 0, 1, 2, 3]], 5),
        ("bst-min-gap", [[8, 3, 14, 1, 7]], 1),
        ("independent-nodes", [[-1, 0, 0, 0]], 3),
        ("two-teams", [[[0, 1, 1], [1, 0, 1], [1, 1, 0]]], 0),
        ("prerequisite-rounds", [[[0, 1], [1, 0]]], -1),
        ("merge-cost", [[4, 3, 2, 6]], 29),
        ("stone-remainder", [[2, 7, 4, 1, 8, 1]], 1),
        ("histogram-area", [[2, 1, 5, 6, 2, 3]], 10),
        ("shipping-capacity", [[1, 2, 3, 1, 1], 4], 3),
        ("cooldown-profit", [[1, 2, 3, 0, 2]], 3),
        ("bit-distance", [[4, 14, 2]], 6),
    ]
    for pid, args, expected in answers:
        assert PROBLEMS[pid].reference(*args) == expected, pid


def test_selection_and_window_counts_against_enumeration():
    for a in product(range(3), repeat=4):
        subsets = [s for n in range(5) for s in combinations(range(4), n)]
        for k in range(1, 4):
            exact = [s for s in subsets if sum(a[i] for i in s) == k]
            assert PROBLEMS["subset-target"].reference(a, k) == len(exact)
            independent = sum(all(j - i > 1 for i, j in pairwise(s)) for s in exact)
            assert PROBLEMS["independent-picks"].reference(a, k) == independent
            ranges = sum(sum(a[i:j]) == k for i, j in combinations(range(5), 2))
            assert PROBLEMS["exact-sum-ranges"].reference(a, k) == ranges


def test_expanded_practice_examples():
    diamond = [[0, 1, 1, 0], [1, 0, 0, 1], [1, 0, 0, 1], [0, 1, 1, 0]]
    dag = [[0, 1, 0], [0, 0, 1], [0, 0, 0]]
    answers = [
        ("palindrome-capacity", ["abccccdd"], 7),
        ("partition-labels-count", ["ababcbacadefegdehijhklij"], 3),
        ("prefix-border", ["ababab"], 4),
        ("distinct-subsequences", ["aba"], 6),
        ("alphabet-wrap", ["zab"], 6),
        ("uniform-replacements", ["aababba", 1], 4),
        ("ordered-triples", ["aabbcc"], 8),
        ("unique-letter-total", ["aba"], 8),
        ("reachable-pairs", [dag], 3),
        ("safe-vertices", [[[0, 1, 0], [1, 0, 0], [0, 0, 0]]], 1),
        ("shortest-path-count", [diamond], 2),
        ("network-radius", [diamond], 2),
        ("euler-trail", [diamond], 1),
        ("tree-distance-sum", [[-1, 0, 0, 1], 1], 4),
        ("matching-edges", [[-1, 0, 0, 1]], 2),
        ("leaf-pairs", [[-1, 0, 0, 1, 1, 2, 2]], 4),
        ("bst-floor", [[7, 2, 10, 1, 5], 6], 5),
        ("tree-balance", [[-1, 0, 1, 2]], 4),
        ("circular-loot", [[2, 3, 2]], 3),
        ("wiggle-length", [[1, 7, 4, 9, 2, 5]], 6),
        ("balloon-score", [[3, 1, 5, 8]], 167),
        ("longest-mountain", [[2, 1, 4, 7, 3, 2, 5]], 5),
        ("erase-groups", [[1, 2, 1, 2, 1]], 3),
        ("noncrossing-chords", [[1, 2, 1, 2]], 1),
        ("nearest-key", [[1, 5, 7], 6], 5),
        ("placement-gap", [[1, 2, 4, 8, 9], 3], 3),
        ("production-time", [[1, 2], 5], 6),
        ("pair-difference", [[1, 3, 1, 3], 2], 4),
        ("majority-vote", [[1, 1, 2, 2]], -1),
        ("circular-peak-sum", [[60, 20, 60]], 20),
        ("inversion-count", [[2, 4, 1, 3, 5]], 3),
        ("equal-parity-span", [[2, 3, 5, 6, 8]], 4),
        ("longest-bit-disjoint", [[1, 3, 8, 48, 10]], 3),
        ("xor-ranges", [[4, 2, 2, 6, 4], 6], 4),
        ("or-subsets", [[1, 2, 3]], 5),
        ("maximum-courses", [[6, 2, 3, 0], 5], 3),
        ("minimum-arrows", [[1, 3, 5], 2], 2),
        ("fuel-stops", [[2, 4, 0, 0, 0]], 2),
        ("patch-coverage", [[1, 3], 6], 1),
        ("sum-minima", [[3, 1, 2, 4]], 17),
        ("token-collisions", [[4, 2, 5]], 0),
        ("widest-ramp", [[6, 0, 8, 2, 1, 5]], 4),
        ("next-recovery-total", [[3, 1, 2, 3]], 5),
        ("odd-windows", [[1, 1, 2, 1, 1], 3], 2),
        ("balanced-window", [[8, 2, 4, 7], 4], 2),
        ("distinct-window-sum", [[1, 5, 4, 2, 9, 9, 9], 3], 15),
        ("end-picks", [[1, 2, 3, 4, 5, 6, 1], 3], 12),
        ("swapped-pair-link", [[2, -1, 3, 1], 0], 1),
        ("list-rotation", [[2, -1, 1], 1], 1),
        ("odd-even-link", [[2, -1, 3, 1], 0], 3),
    ]
    for pid, args, expected in answers:
        assert PROBLEMS[pid].reference(*args) == expected, pid


def test_string_counts_by_enumeration():
    for chars in product("abc", repeat=5):
        word = "".join(chars)
        subs = {
            "".join(word[i] for i in indices)
            for size in range(1, 6)
            for indices in combinations(range(5), size)
        }
        assert PROBLEMS["distinct-subsequences"].reference(word) == len(subs)
        total = sum(
            list(Counter(word[i:j]).values()).count(1)
            for i, j in combinations(range(6), 2)
        )
        assert PROBLEMS["unique-letter-total"].reference(word) == total
