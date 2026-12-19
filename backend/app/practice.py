"""Practice catalog. Structured inputs use ordinary judge-compatible arrays."""

import itertools
import json
import random
from pathlib import Path

from . import practice_refs

DATA = Path(__file__).with_name("data")
CATALOG = json.loads((DATA / "practice.json").read_text(encoding="utf8"))
TOPICS = {
    "Arrays and hashing": "two-sum contains-duplicate valid-anagram best-time-to-buy-and-sell-stock product-of-array-except-self longest-consecutive-sequence",
    "Two pointers and sliding window": "longest-unique-substring valid-palindrome container-with-most-water trapping-rain-water",
    "Binary search": "binary-search find-minimum-in-rotated-sorted-array search-in-rotated-sorted-array",
    "Stacks and queues": "valid-parentheses daily-temperatures",
    "Graphs": "number-of-islands",
    "Dynamic programming": "max-subarray house-robber coin-change",
    "Heaps and greedy algorithms": "merge-intervals",
}
TOPIC = {pid: topic for topic, ids in TOPICS.items() for pid in ids.split()}
TOPIC.update({p["fn"].replace("_", "-"): p["topic"] for p in CATALOG})

LINKS = {"links", "chain", "heads", "jumps", "rank"}
TREES = {"tree", "node"}
GRAPHS = {"graph", "directed"}
TEXT = {"text", "textk"}
SORTED = {"sorted", "sortedk", "locations"}
BST = {"bst", "bstk"}
SUBSETS = {"subset", "pick", "teams"}
EXTRA = {
    "locations": "1 ≤ k ≤ n",
    "textk": "0 ≤ k ≤ n",
    "width": "1 ≤ k ≤ n",
    "target": "1 ≤ k ≤ 100",
    "sortedk": "1 ≤ k ≤ 100",
    "hours": "n ≤ k ≤ 2n",
    "heads": "0 ≤ k < n",
    "node": "0 ≤ k < n",
    "rank": "1 ≤ k ≤ n + 1",
    "jumps": "0 ≤ k ≤ 10^9",
    "bstk": "0 ≤ k ≤ 100000",
    "subset": "0 ≤ k ≤ 100",
    "pick": "1 ≤ k ≤ n",
}


def limit(kind):
    if kind in SUBSETS:
        return 16
    if kind in GRAPHS:
        return 100
    if kind == "small":
        return 120
    return 10000


def domain(kind):
    if kind in TEXT:
        return "a is a string of lowercase English letters."
    if kind in LINKS:
        text = "a[i] is the next node index after i, or -1 for null. Nodes are numbered 0 through n - 1. Some nodes may be unreachable."
        return text + (
            " Cycles are allowed."
            if kind in {"links", "jumps"}
            else " All chains are acyclic."
        )
    if kind in TREES:
        return "a is a parent array. The root is 0, a[0] = -1 and 0 ≤ a[i] < i for every other node i."
    if kind in BST:
        return "a is a complete binary search tree in level order with distinct keys from 0 to 100000. Children of i are 2i + 1 and 2i + 2 when in bounds."
    if kind in GRAPHS:
        return (
            "a is an n by n binary adjacency matrix of a "
            + ("directed" if kind == "directed" else "simple undirected")
            + " graph without self-loops. Entry a[i][j] is 1 for an edge from i to j."
        )
    return "Values in a range from 0 to 100 inclusive." + (
        " The array is sorted in nondecreasing order." if kind in SORTED else ""
    )


def bst(keys):
    a = [0] * len(keys)
    it = iter(sorted(keys))

    def visit(i):
        if i < len(a):
            visit(2 * i + 1)
            a[i] = next(it)
            visit(2 * i + 2)

    visit(0)
    return a


def matrix(n, edges, directed):
    a = [[0] * n for _ in range(n)]
    for u, v in edges:
        a[u][v] = 1
        if not directed:
            a[v][u] = 1
    return a


def sample(kind, n, rng):
    if kind in TEXT:
        word = "".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=n))
        return [word, rng.randrange(n + 1)] if kind == "textk" else [word]
    if kind in GRAPHS:
        n = min(100, max(2, int(n**0.5) * 2))
        return [
            matrix(
                n,
                (
                    (i, j)
                    for i in range(n)
                    for j in range(n)
                    if i != j and rng.randrange(10) == 0
                ),
                kind == "directed",
            )
        ]
    if kind in SUBSETS:
        n = min(16, n.bit_length() + 4)
    if kind == "small":
        n = min(120, int(n**0.5) * 3)
    if kind in LINKS:
        order = list(range(n))
        rng.shuffle(order)
        a = [-1] * n
        for u, v in itertools.pairwise(order):
            a[u] = v
        if kind in {"links", "jumps"}:
            a[order[-1]] = rng.randrange(n)
    elif kind in TREES:
        a = [-1] + [rng.randrange(i) for i in range(1, n)]
    elif kind in BST:
        a = bst(rng.sample(range(100001), n))
    else:
        a = [rng.randrange(101) for _ in range(n)]
        if kind in SORTED:
            a.sort()
    if kind not in EXTRA:
        return [a]
    k = rng.randint(1, 100)
    if kind in {"heads", "node"}:
        k = rng.randrange(n)
    if kind in {"width", "rank", "pick", "locations"}:
        k = rng.randint(1, n)
    if kind == "hours":
        k = n + rng.randrange(n)
    if kind == "jumps":
        k = 10**9
    if kind == "bstk":
        k = rng.choice(a)
    return [a, k]


def cases(kind, fn):
    # Three worked examples, four private checks, one adversarial example.
    if kind in TEXT:
        words = [
            "ababc",
            "zabza",
            "aaaa",
            "x",
            "abcabc",
            "abcdef",
            "ccbbaacc",
            "ababaca",
        ]
        if kind == "textk":
            return [
                [word, k]
                for word, k in zip(words, [1, 2, 0, 1, 0, 6, 2, 1], strict=True)
            ]
        return [[word] for word in words]
    if kind == "locations":
        return [
            [[1, 2, 4, 8, 9], 3],
            [[2, 2, 2], 2],
            [[10], 1],
            [[0, 100], 2],
            [[1, 1, 5, 5], 3],
            [[2, 3, 4, 10], 4],
            [[1, 4, 7, 10], 2],
            [[0, 3, 4, 7, 8, 10], 4],
        ]
    arrays = [
        [2, 1, 2, 3, 1],
        [4, 4, 4],
        [0, 1, 0, 2],
        [0],
        [100, 0],
        [1, 2, 3, 4, 5],
        [9, 1, 3, 1, 9, 0],
        [0, 0, 1, 0, 0, 1, 0],
    ]
    if kind in LINKS:
        arrays = [
            [2, -1, 1, 1],
            [1, -1, 3, -1],
            [-1],
            [-1, 0],
            [1, 2, 3, -1],
            [3, 2, -1, 1],
            [2, 3, -1, 0],
            [4, 3, 1, -1, 2],
        ]
        if kind in {"links", "jumps"}:
            arrays[1] = [2, 2, 1, -1]
            arrays[3] = [0, -1]
            arrays[6] = [1, 2, 0]
            arrays[7] = [4, 3, 1, 3, 2]
    if kind in TREES:
        arrays = [
            [-1, 0, 0, 1, 1],
            [-1, 0, 1, 2],
            [-1],
            [-1, 0],
            [-1, 0, 0, 0, 0],
            [-1, 0, 0, 1, 1, 2, 2],
            [-1, 0, 1, 0, 3, 4],
            [-1, 0, 1, 2, 1, 4, 5, 1, 7],
        ]
    if kind in BST:
        arrays = [
            bst(x)
            for x in [
                [3, 7, 10, 20, 31],
                [1, 2, 4],
                [8],
                [0, 100000],
                [3, 9, 12, 13],
                [0, 5, 7, 8, 12, 14],
                [10, 15, 25],
                [1, 10, 20, 21, 31, 40, 50],
            ]
        ]
    if kind in GRAPHS:
        graphs = [
            (3, [(0, 1), (1, 2)]),
            (4, [(0, 1), (1, 2), (2, 0)]),
            (1, []),
            (2, []),
            (2, [(0, 1), (1, 0)]),
            (4, [(0, 3), (1, 3), (2, 3)]),
            (4, [(i, j) for i in range(4) for j in range(4) if i != j]),
            (6, [(0, 1), (1, 5), (2, 3), (3, 4), (4, 2)]),
        ]
        arrays = [matrix(n, e, kind == "directed") for n, e in graphs]
    if kind in {"sorted", "sortedk"}:
        arrays = list(map(sorted, arrays))
    extras = {
        "width": [2, 3, 1, 1, 2, 4, 2, 3],
        "target": [3, 4, 1, 1, 100, 9, 2, 1],
        "sortedk": [2, 4, 3, 1, 100, 5, 1, 1],
        "hours": [7, 3, 5, 1, 4, 6, 8, 7],
        "heads": [3, 2, 0, 1, 2, 1, 1, 4],
        "node": [1, 2, 0, 0, 3, 2, 1, 1],
        "rank": [2, 1, 2, 1, 4, 5, 3, 3],
        "jumps": [2, 9, 0, 100, 4, 1, 10**9, 999999999],
        "bstk": [7, 3, 8, 100000, 13, 5, 9, 1],
        "subset": [3, 4, 1, 0, 100, 9, 2, 0],
        "pick": [2, 2, 3, 1, 2, 5, 3, 2],
    }
    result = [
        [a] + ([extras[kind][i]] if kind in EXTRA else []) for i, a in enumerate(arrays)
    ]
    if fn == "shortest_degree":
        result[1] = [[1, 2, 2, 3, 1]]
    if fn == "shortest_sum":
        result[0] = [[2, 1, 2, 3, 1], 5]
    if fn == "mutual_links":
        result[0] = [[[0, 1, 0], [1, 0, 1], [0, 0, 0]]]
    if fn == "balanced_partition":
        result[0] = [[1, 5, 11, 5]]
    if fn == "noncrossing_chords":
        result[:3] = [[[1, 2, 2, 1]], [[1, 2, 1, 2]], [[1, 2, 3]]]
    if fn == "xor_ranges":
        result[:3] = [[[4, 2, 2, 6, 4], 6], [[1, 1, 1], 1], [[0, 0], 2]]
    if fn == "circular_peak_sum":
        result[:3] = [[[55, 40, 58]], [[49, 47, 48]], [[50, 52, 53]]]
    if fn == "shortest_path_count":
        result[0] = [matrix(4, [(0, 1), (0, 2), (1, 3), (2, 3)], False)]
    if fn == "euler_trail":
        result[1] = [matrix(4, [(0, 1), (0, 2), (0, 3)], False)]
        result[7] = [matrix(6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)], False)]
    if fn == "fuel_stops":
        result[:3] = [[[2, 4, 0, 0, 0]], [[1, 0, 3]], [[5, 0, 0]]]
    if fn == "patch_coverage":
        result[0] = [[1, 3], 6]
    if fn == "token_collisions":
        result[0] = [[4, 2, 5]]
    if fn == "list_rotation":
        result[0] = [[2, -1, 1], 1]
    if fn == "odd_even_link":
        result[0] = [[2, -1, 3, 1], 0]
    if fn == "swapped_pair_link":
        result[0] = [[2, -1, 3, 1], 0]
    return result


def large(kind, rng):
    n = limit(kind)
    if kind in TEXT:
        return [
            sample(kind, n, rng),
            ["a" * (n - 1) + "b"] + ([0] if kind == "textk" else []),
        ]
    if kind == "locations":
        return [sample(kind, n, rng), [sorted(i % 101 for i in range(n)), 101]]
    if kind in GRAPHS:
        return [
            [matrix(n, [(i, i + 1) for i in range(n - 1)], kind == "directed")],
            sample(kind, 2500, rng),
        ]
    if kind in SUBSETS:
        return [
            sample(kind, 2048, rng),
            [[0] * n] + ([3] if kind == "pick" else [0] if kind == "subset" else []),
        ]
    if kind == "small":
        return [sample(kind, 1600, rng), [[1] * n]]
    if kind in LINKS or kind in TREES or kind in BST:
        a = (
            list(range(1, n)) + [-1]
            if kind in LINKS
            else [-1] + list(range(n - 1))
            if kind in TREES
            else bst(range(n))
        )
        if kind in {"links", "jumps"}:
            a[-1] = n // 3
        return [
            [a]
            + (
                [
                    {
                        "heads": n // 2,
                        "node": 0,
                        "rank": n,
                        "jumps": 10**9,
                        "bstk": n - 1,
                    }[kind]
                ]
                if kind in EXTRA
                else []
            ),
            sample(kind, n, rng),
        ]
    return [
        sample(kind, n, rng),
        [[1] * n] + ([n if kind in {"hours", "width"} else 1] if kind in EXTRA else []),
    ]


def complexity(fn, kind):
    if fn in {
        "network_radius",
        "reachable_pairs",
        "balloon_score",
        "erase_groups",
        "noncrossing_chords",
    }:
        return "O(n^3)"
    if fn in {"bst_floor", "nearest_key"}:
        return "O(log n)"
    if fn in {"maximum_courses", "minimum_arrows"}:
        return "O(n log n)"
    if kind in SUBSETS:
        return "O(2^n)"
    if fn in {"insertion_point", "last_match", "citation_index", "bst_search_cost"}:
        return "O(log n)"
    if fn in {
        "shipping_capacity",
        "increasing_length",
        "merge_cost",
        "stone_remainder",
        "rescue_boats",
    }:
        return "O(n log n)"
    if fn == "triangle_count":
        return "O(n^3)"
    if kind == "small" or (kind in GRAPHS and fn != "terminal_vertex"):
        return "O(n^2)"
    return "O(n)"


def build(Problem, TestCase):
    refs = json.loads((DATA / "practice_refs.json").read_text(encoding="utf-8"))
    bank = []
    for item in CATALOG:
        fn, kind = item["fn"], item["kind"]
        pid = fn.replace("_", "-")
        pattern = item["pattern"]
        difficulty, minutes = {
            "E": ("Easy", 10),
            "M": ("Medium", 20),
            "H": ("Hard", 35),
        }[item["diff"]]
        params = [
            ("a", "str" if kind in TEXT else "int[][]" if kind in GRAPHS else "int[]")
        ]
        constraint = f"1 ≤ n ≤ {limit(kind)}, where n = len(a). Indices start at 0."
        if kind in EXTRA:
            params.append(("k", "int"))
            constraint += " " + EXTRA[kind] + "."
        inputs = cases(kind, fn)
        big = large(kind, random.Random(fn))
        question, step, edge = item["hints"]
        bank.append(
            Problem(
                id=pid,
                title=pid.replace("-", " ")
                .capitalize()
                .replace("Bst ", "BST ")
                .replace("Xor ", "XOR "),
                difficulty=difficulty,
                function_name=fn,
                params=params,
                returns="int",
                statement=domain(kind)
                + " "
                + item["statement"]
                + "\n\nTalk me through your approach before you code.",
                constraints_text=constraint,
                reference=getattr(practice_refs, fn),
                references=refs[fn],
                compare="exact",
                expected_complexity=complexity(fn, kind),
                expected_minutes=minutes,
                hints=[
                    "Trace the first example by hand. " + question,
                    "Consider the " + pattern + " pattern. " + edge,
                    step,
                    step + " " + edge,
                ],
                approach_concepts=concepts(fn, pattern),
                generator=lambda n, rng, kind=kind: sample(kind, n, rng),
                visible=[
                    TestCase(f"v{i + 1}", args) for i, args in enumerate(inputs[:3])
                ],
                hidden=[
                    TestCase(f"h{i + 1}", args) for i, args in enumerate(inputs[3:7])
                ],
                adversarial=[TestCase("a1", inputs[7])],
                stress=[TestCase(f"s{i + 1}", args) for i, args in enumerate(big)],
            )
        )
    return bank


def concepts(fn, pattern):
    if fn in {"maximum_courses", "minimum_arrows"}:
        return ["sorting"]
    if fn in {
        "reachable_pairs",
        "network_radius",
        "shortest_path_count",
        "safe_vertices",
        "euler_trail",
        "balanced_window",
    }:
        return ["queue"]
    if fn in {
        "tree_distance_sum",
        "matching_edges",
        "or_subsets",
        "prefix_border",
        "alphabet_wrap",
    }:
        return ["dynamic_programming"]
    if fn == "bst_floor":
        return ["binary_search"]
    if fn in {"longest_bit_disjoint", "uniform_replacements"}:
        return ["sliding_window"]
    if fn in {
        "queue_peak",
        "window_max_total",
        "component_count",
        "shortest_route",
        "two_teams",
        "prerequisite_rounds",
    }:
        return ["queue"]
    if fn == "rescue_boats":
        return ["sorting", "two_pointers"]
    if fn == "bst_search_cost":
        return ["binary_search"]
    if fn == "bst_min_gap":
        return ["stack"]
    if fn in {"loop_entry", "chain_length", "loop_size", "first_merge", "jump_links"}:
        return ["hash_map", "set"]
    if fn == "increasing_length":
        return ["binary_search", "dynamic_programming"]
    return {
        "dp": ["dynamic_programming"],
        "backtracking": ["recursion", "stack"],
        "hashing": ["hash_map"],
        "linked lists": ["two_pointers"],
        "trees": ["linear_scan", "recursion"],
        "graph": ["nested_loops"],
        "heap": ["queue"],
        "binary search": ["binary_search"],
        "stack": ["stack"],
        "sliding window": ["sliding_window"],
        "two pointers": ["two_pointers"],
    }.get(pattern, ["linear_scan"])
