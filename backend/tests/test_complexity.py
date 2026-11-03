"""Complexity estimation (FR-7.8, FR-7.9, AC-7.5) on labelled snippets and synthetic timing curves."""
import math
import random

import pytest

from app import complexity as cx

# (label, language, function, code) — 40 hand-labelled snippets (§12: "AST complexity on 40 labelled snippets")
SNIPPETS = [
    ("O(1)", "python", "f", "def f(nums):\n    return nums[0] + nums[-1]\n"),
    ("O(1)", "python", "f", "def f(nums):\n    for i in range(26):\n        pass\n    return 1\n"),
    ("O(n)", "python", "f", "def f(nums):\n    t = 0\n    for x in nums:\n        t += x\n    return t\n"),
    ("O(n)", "python", "f", "def f(nums):\n    return sum(x * x for x in nums)\n"),
    ("O(n)", "python", "f", "def f(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n"),
    ("O(n)", "python", "f", "def f(s):\n    st = []\n    for c in s:\n        if c == '(':\n            st.append(c)\n        elif st:\n            st.pop()\n    return not st\n"),
    ("O(n)", "python", "f", "def f(nums):\n    seen = set()\n    for x in nums:\n        if x in seen:\n            return True\n        seen.add(x)\n    return False\n"),
    ("O(n)", "python", "f", "def f(nums):\n    lo, hi = 0, len(nums) - 1\n    while lo < hi:\n        lo += 1\n        hi -= 1\n    return lo\n"),
    ("O(n^2)", "python", "f", "def f(nums):\n    for i in range(len(nums)):\n        for j in range(i + 1, len(nums)):\n            if nums[i] == nums[j]:\n                return True\n    return False\n"),
    ("O(n^2)", "python", "f", "def f(nums):\n    seen = []\n    for x in nums:\n        if x in seen:\n            return True\n        seen.append(x)\n    return False\n"),
    ("O(n^2)", "python", "f", "def f(nums):\n    out = []\n    for x in nums:\n        out.insert(0, x)\n    return out\n"),
    ("O(n^2)", "python", "f", "def f(nums):\n    best = 0\n    for i in range(len(nums)):\n        best = max(best, sum(nums[i:]))\n    return best\n"),
    ("O(n^2)", "python", "f", "def f(s):\n    best = 0\n    for i in range(len(s)):\n        if s[i] in s[:i]:\n            best += 1\n    return best\n"),
    ("O(n^2)", "python", "f", "def f(nums):\n    return [x for x in nums for y in nums if x < y]\n"),
    ("O(n^3)", "python", "f", "def f(nums):\n    c = 0\n    for a in nums:\n        for b in nums:\n            for d in nums:\n                c += 1\n    return c\n"),
    ("O(n log n)", "python", "f", "def f(nums):\n    nums.sort()\n    return nums[len(nums) // 2]\n"),
    ("O(n log n)", "python", "f", "def f(iv):\n    out = []\n    for a, b in sorted(iv):\n        out.append([a, b])\n    return out\n"),
    ("O(n^2 log n)", "python", "f", "def f(nums):\n    for x in nums:\n        nums.sort()\n    return nums\n"),
    ("O(log n)", "python", "f", "def f(nums, t):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] < t:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return lo\n"),
    ("O(log n)", "python", "f", "def f(n):\n    c = 0\n    while n > 1:\n        n //= 2\n        c += 1\n    return c\n"),
    ("O(n)", "python", "f", "def f(n):\n    return 1 if n <= 1 else n * f(n - 1)\n"),
    ("O(2^n)", "python", "f", "def f(n):\n    return n if n < 2 else f(n - 1) + f(n - 2)\n"),
    ("O(n log n)", "python", "f", "def f(a):\n    if len(a) < 2:\n        return a\n    mid = len(a) // 2\n    return sorted(f(a[:mid]) + f(a[mid:]))\n"),
    # Java
    ("O(n)", "java", "f", "class Solution { int f(int[] a) { int s = 0; for (int x : a) s += x; return s; } }"),
    ("O(n^2)", "java", "f", "class Solution { int f(int[] a) { int c = 0; for (int i = 0; i < a.length; i++) for (int j = 0; j < a.length; j++) c++; return c; } }"),
    ("O(n log n)", "java", "f", "import java.util.*;\nclass Solution { int f(int[] a) { Arrays.sort(a); return a[0]; } }"),
    ("O(n^2)", "java", "f", "import java.util.*;\nclass Solution { boolean f(int[] a) { List<Integer> seen = new ArrayList<>(); for (int x : a) { if (seen.contains(x)) return true; seen.add(x); } return false; } }"),
    ("O(n)", "java", "f", "import java.util.*;\nclass Solution { boolean f(int[] a) { Set<Integer> seen = new HashSet<>(); for (int x : a) { if (seen.contains(x)) return true; seen.add(x); } return false; } }"),
    ("O(log n)", "java", "f", "class Solution { int f(int[] a, int t) { int lo = 0, hi = a.length - 1; while (lo <= hi) { int mid = (lo + hi) / 2; if (a[mid] < t) lo = mid + 1; else hi = mid - 1; } return lo; } }"),
    # C++
    ("O(n)", "cpp", "f", "#include <vector>\nusing namespace std;\nclass Solution { public: int f(vector<int>& a) { int s = 0; for (int x : a) s += x; return s; } };"),
    ("O(n^2)", "cpp", "f", "#include <vector>\nusing namespace std;\nclass Solution { public: int f(vector<int>& a) { int c = 0; for (size_t i = 0; i < a.size(); i++) for (size_t j = i; j < a.size(); j++) c++; return c; } };"),
    ("O(n log n)", "cpp", "f", "#include <vector>\n#include <algorithm>\nusing namespace std;\nclass Solution { public: int f(vector<int>& a) { sort(a.begin(), a.end()); return a[0]; } };"),
    ("O(n^2)", "cpp", "f", "#include <vector>\n#include <algorithm>\nusing namespace std;\nclass Solution { public: int f(vector<int>& a) { int c = 0; for (int x : a) if (find(a.begin(), a.end(), x + 1) != a.end()) c++; return c; } };"),
    ("O(log n)", "cpp", "f", "class Solution { public: int f(int n) { int c = 0; for (int i = 1; i < n; i *= 2) c++; return c; } };"),
    ("O(n^3)", "cpp", "f", "#include <vector>\nusing namespace std;\nclass Solution { public: int f(vector<int>& a) { int c = 0; for (int x : a) for (int y : a) for (int z : a) c++; return c; } };"),
    # JavaScript
    ("O(n)", "javascript", "f", "function f(a) { let s = 0; for (const x of a) s += x; return s; }"),
    ("O(n^2)", "javascript", "f", "function f(a) { for (let i = 0; i < a.length; i++) { if (a.indexOf(a[i] + 1) >= 0) return true; } return false; }"),
    ("O(n)", "javascript", "f", "function f(a) { const seen = new Set(); for (const x of a) { if (seen.has(x)) return true; seen.add(x); } return false; }"),
    ("O(n log n)", "javascript", "f", "function f(a) { return a.slice().sort((x, y) => x - y)[0]; }"),
    ("O(2^n)", "javascript", "f", "function f(n) { return n < 2 ? n : f(n - 1) + f(n - 2); }"),
]


def test_forty_labelled_snippets():
    assert len(SNIPPETS) == 40


def test_static_classification_agreement_at_least_080():
    """AC-7.5 proxy: agreement with the human label on the snippet set (target ≥ 0.80)."""
    misses = []
    for label, lang, fn, code in SNIPPETS:
        got = cx.static_estimate(code, fn, lang, [("nums", "int[]"), ("a", "int[]"), ("s", "str"), ("iv", "int[][]")]).complexity
        if got != label:
            misses.append((label, got, lang, code[:60]))
    agreement = 1 - len(misses) / len(SNIPPETS)
    assert agreement >= 0.80, misses
    assert agreement >= 0.95, f"regression: {misses}"          # where the estimator is today


def test_hotspot_points_at_the_hidden_linear_scan():
    est = cx.static_python(SNIPPETS[9][3], "f", [("nums", "int[]")])
    assert est.complexity == "O(n^2)" and est.hotspot_line == 4      # `if x in seen` on a list
    assert est.confidence < 0.9                                     # a hypothesis, not a fact


# --------------------------------------------------------------------------- empirical (§6.6)

def curve(fn, noise=0.03, seed=1):
    rng = random.Random(seed)
    return [(n, fn(n) * (1 + rng.uniform(-noise, noise))) for n in (100, 200, 400, 800, 1600)]


@pytest.mark.parametrize("fn,label", [
    (lambda n: 0.001 * n, "O(n)"),
    (lambda n: 0.00001 * n * n, "O(n^2)"),
    (lambda n: 0.0001 * n * math.log2(n), "O(n log n)"),
    (lambda n: 1e-8 * n ** 3, "O(n^3)"),
    (lambda n: 0.002 + 0.00001 * math.log2(n), "O(log n)"),
])
def test_fit_recovers_the_exponent(fn, label):
    est = cx.empirical_from_points(curve(fn))
    assert est.state == "measured" and est.complexity == label, est


def test_noisy_curve_is_inconclusive_never_a_guess():
    """EC-7.12: R² < 0.9 → 'couldn't measure reliably'."""
    pts = [(100, 0.9), (200, 0.15), (400, 2.4), (800, 0.3), (1600, 1.1)]
    est = cx.empirical_from_points(pts)
    assert est.state == "inconclusive" and est.complexity is None and est.r2 <= 0.9


def test_too_few_points_is_inconclusive():
    assert cx.empirical_from_points([(100, 1.0), (200, 2.0)]).state == "inconclusive"


# --------------------------------------------------------------------------- stated + agreement

@pytest.mark.parametrize("text,label", [
    ("I think this is O(n) because it's one pass", "O(n)"),
    ("this would be n squared", "O(n^2)"),
    ("sorting first so n log n overall", "O(n log n)"),
    ("it's linear time", "O(n)"),
    ("binary search, so log n", "O(log n)"),
    ("constant time lookup each, O(n) total", "O(n)"),
    ("brute force is O(n^2), but the hash map gets it to O(n)", "O(n)"),
    ("no idea yet", None),
])
def test_stated_complexity(text, label):
    assert cx.stated_complexity(text) == label


def test_agreement_directions():
    assert cx.agreement("O(n)", "O(n^2)") == "student_optimistic"
    assert cx.agreement("O(n^2)", "O(n)") == "student_pessimistic"
    assert cx.agreement("O(n)", "O(n)") == "agree"
    assert cx.agreement(None, "O(n)") == "unknown"


def test_phase_labels_from_snapshots():
    brute = SNIPPETS[8][3]
    hashed = SNIPPETS[4][3]
    assert cx.describe_approach(brute, "f", "python") == "brute force: nested loops"
    assert cx.describe_approach(hashed, "f", "python") == "hash map approach"
