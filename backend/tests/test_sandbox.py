"""Multi-language execution (FR-7.1/7.3/7.4/7.5/7.12, EC-7.1/7.8) and the golden corpus (§12 integration)."""
import time

import pytest

from app.judge import grade
from app.problems import PROBLEMS
from app.sandbox import execute

from .conftest import needs_docker, run

LANGS = ["python", "java", "cpp", "javascript"]


def statuses(p, code, lang, tests=None):
    tests = tests or p.all_tests()
    ex = run(execute(code, p.function_name, tests, language=lang, problem=p))
    return ex, {g.id: g.status for g in grade(p, tests, ex, lang)}


@needs_docker
@pytest.mark.parametrize("lang", LANGS)
def test_reference_solutions_never_time_out_in_any_language(lang):
    """AC-7.4: correct reference solutions never TLE, across all 4 languages."""
    for p in PROBLEMS.values():
        ex, st = statuses(p, p.reference_source(lang), lang)
        assert ex.compiled, (p.id, ex.compile_error)
        assert set(st.values()) == {"pass"}, (p.id, lang, st)


# --------------------------------------------------------------------------- golden corpus
# (problem, language, source, expectation) — expectation maps a tier or test id to a status
GOLDEN = [
    ("two-sum", "java", """import java.util.*;
class Solution {
    public int[] twoSum(int[] nums, int target) {
        for (int i = 0; i < nums.length; i++)
            for (int j = i + 1; j < nums.length; j++)
                if (nums[i] + nums[j] == target) return new int[]{i, j};
        return new int[0];
    }
}""", {"visible": "pass", "hidden": "pass", "adversarial": "pass"}),
    ("two-sum", "javascript", """function twoSum(nums, target) {
  const seen = {};
  for (let i = 0; i < nums.length; i++) { seen[nums[i]] = i; if (seen[target - nums[i]] !== undefined) return [seen[target - nums[i]], i]; }
}""", {"a1": "fail"}),                                     # stores before checking: reuses one element
    ("two-sum", "cpp", """#include <vector>
using namespace std;
class Solution { public:
    vector<int> twoSum(vector<int>& nums, int target) { return {0, 1}; }
};""", {"v1": "pass", "v2": "fail"}),
    ("valid-parentheses", "python", """def valid_parentheses(s):
    n = 0
    for c in s:
        n += 1 if c in '([{' else -1
    return n == 0
""", {"v2": "fail", "a1": "fail", "h1": "pass"}),           # counter only
    ("valid-parentheses", "java", """class Solution {
    public boolean validParentheses(String s) {
        java.util.ArrayDeque<Character> st = new java.util.ArrayDeque<>();
        for (char c : s.toCharArray()) {
            if (c == '(' || c == '[' || c == '{') st.push(c);
            else { if (st.isEmpty()) return false; char o = st.pop();
                   if ((c == ')' && o != '(') || (c == ']' && o != '[') || (c == '}' && o != '{')) return false; }
        }
        return st.isEmpty();
    }
}""", {"visible": "pass", "hidden": "pass", "stress": "pass", "adversarial": "pass"}),
    ("longest-unique-substring", "python", """def longest_unique_substring(s):
    best = 0
    for i in range(len(s)):
        seen = set()
        for j in range(i, len(s)):
            if s[j] in seen: break
            seen.add(s[j])
        best = max(best, len(seen))
    return best
""", {"visible": "pass", "hidden": "pass", "stress": "timeout"}),
    ("longest-unique-substring", "cpp", """#include <string>
#include <unordered_map>
#include <algorithm>
using namespace std;
class Solution { public:
    int longestUniqueSubstring(string s) {
        unordered_map<char, int> last; int start = 0, best = 0;
        for (int i = 0; i < (int)s.size(); i++) {
            if (last.count(s[i])) start = last[s[i]] + 1;          // moves the left edge backwards
            last[s[i]] = i; best = max(best, i - start + 1);
        }
        return best;
    }
};""", {"h2": "fail", "a1": "fail"}),
    ("merge-intervals", "javascript", """function mergeIntervals(intervals) {
  const out = [];
  for (const [a, b] of intervals) {                          // forgot to sort
    if (out.length && a <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], b);
    else out.push([a, b]);
  }
  return out;
}""", {"v1": "pass", "v3": "fail"}),
    ("merge-intervals", "python", """def merge_intervals(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = b                                   # shrinks on a contained interval
        else:
            out.append([a, b])
    return out
""", {"v1": "pass", "a1": "fail", "h2": "fail"}),
    ("max-subarray", "java", """class Solution {
    public int maxSubarray(int[] nums) {
        int best = 0, cur = 0;
        for (int x : nums) { cur = Math.max(0, cur + x); best = Math.max(best, cur); }
        return best;
    }
}""", {"v1": "pass", "h1": "fail", "a1": "fail"}),
    ("max-subarray", "javascript", """function maxSubarray(nums) {
  let best = -Infinity;
  for (let i = 0; i < nums.length; i++) { let s = 0; for (let j = i; j < nums.length; j++) { s += nums[j]; best = Math.max(best, s); } }
  return best;
}""", {"visible": "pass", "hidden": "pass"}),
    ("binary-search", "cpp", """#include <vector>
using namespace std;
class Solution { public:
    int binarySearch(vector<int>& nums, int target) {
        int lo = 0, hi = (int)nums.size() - 2;               // off by one
        while (lo <= hi) { int mid = (lo + hi) / 2; if (nums[mid] == target) return mid;
            if (nums[mid] < target) lo = mid + 1; else hi = mid - 1; }
        return -1;
    }
};""", {"v1": "pass", "a1": "fail", "h2": "fail"}),
    ("binary-search", "python", """def binary_search(nums, target):
    return nums.index(target) if target in nums else -1
""", {"visible": "pass", "hidden": "pass", "adversarial": "pass"}),
]


@needs_docker
@pytest.mark.parametrize("pid,lang,code,expect", GOLDEN, ids=[f"{g[0]}-{g[1]}-{i}" for i, g in enumerate(GOLDEN)])
def test_golden_corpus(pid, lang, code, expect):
    p = PROBLEMS[pid]
    ex, st = statuses(p, code, lang)
    assert ex.compiled, ex.compile_error
    tiers = {t.id: t.tier for t in p.all_tests()}
    for key, want in expect.items():
        ids = [i for i, tier in tiers.items() if tier == key] if key in ("visible", "hidden", "stress", "adversarial") else [key]
        for i in ids:
            assert st[i] == want, (i, st)


# --------------------------------------------------------------------------- compile errors (FR-7.12)

@needs_docker
@pytest.mark.parametrize("lang,code,line", [
    ("python", "def two_sum(nums, target):\n    return [0, 1\n", 2),
    ("java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        return new int[]{0, 1}\n    }\n}\n", 3),
    ("cpp", "#include <vector>\nusing namespace std;\nclass Solution { public:\n    vector<int> twoSum(vector<int>& nums, int target) {\n        return {0, 1}\n    }\n};\n", 6),   # g++ points at the token after the missing ';'
    ("javascript", "function twoSum(nums, target) {\n  return [0, 1;\n}\n", 2),
])
def test_compile_errors_point_at_the_students_line(lang, code, line):
    p = PROBLEMS["two-sum"]
    ex = run(execute(code, p.function_name, p.visible, language=lang, problem=p))
    assert not ex.compiled and ex.compile_error["line"] == line, ex.compile_error


@needs_docker
@pytest.mark.parametrize("lang,code", [
    ("java", "class Solution {\n    public int twoSum(String nums) { return 0; }\n}\n"),
    ("cpp", "#include <string>\nusing namespace std;\nclass Solution { public:\n    int twoSum(string nums) { return 0; }\n};\n"),
])
def test_changed_signature_is_reported_as_a_mismatch(lang, code):
    p = PROBLEMS["two-sum"]
    ex = run(execute(code, p.function_name, p.visible, language=lang, problem=p))
    assert not ex.compiled and ex.compile_error["type"] == "SignatureMismatch"
    assert "starter code" in ex.compile_error["message"]


# --------------------------------------------------------------------------- runtime behaviour

@needs_docker
@pytest.mark.parametrize("lang,code,err_type,line", [
    ("java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        return new int[]{nums[99], 0};\n    }\n}\n",
     "ArrayIndexOutOfBoundsException", 3),
    ("javascript", "function twoSum(nums, target) {\n  const x = null;\n  return x.length;\n}\n", "TypeError", 3),
])
def test_runtime_errors_carry_type_and_line(lang, code, err_type, line):
    p = PROBLEMS["two-sum"]
    ex = run(execute(code, p.function_name, p.visible, language=lang, problem=p))
    e = ex.tests["v1"].error
    assert e["type"] == err_type and e["line"] == line, e


@needs_docker
def test_cpp_segfault_is_a_crash_not_a_hang():
    p = PROBLEMS["two-sum"]
    code = ("#include <vector>\nusing namespace std;\nclass Solution { public:\n"
            "    vector<int> twoSum(vector<int>& nums, int target) { int* q = nullptr; *q = 1; return {}; }\n};\n")
    ex = run(execute(code, p.function_name, p.visible, language="cpp", problem=p))
    assert ex.crashed and "segmentation" in ex.crashed


@needs_docker
@pytest.mark.parametrize("lang,code", [
    ("python", "def two_sum(nums, target):\n    while True:\n        pass\n"),
    ("java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        while (true) {}\n    }\n}\n"),
    ("cpp", "#include <vector>\nusing namespace std;\nclass Solution { public:\n    vector<int> twoSum(vector<int>& nums, int target) { volatile int x = 0; while (true) { x++; } }\n};\n"),
    ("javascript", "function twoSum(nums, target) {\n  while (true) {}\n}\n"),
])
def test_infinite_loop_is_a_timeout_within_the_wall_clock(lang, code):
    """EC-7.1: wall-clock kill at 8 s; scored as timeout."""
    p = PROBLEMS["two-sum"]
    t = time.time()
    ex, st = statuses(p, code, lang, p.visible)
    assert time.time() - t < 12
    assert st["v1"] == "timeout" and set(st.values()) <= {"timeout", "not_run"}


@needs_docker
@pytest.mark.parametrize("lang,code", [
    ("python", "def two_sum(nums, target):\n    for _ in range(200000):\n        print('x' * 50)\n    return [0, 1]\n"),
    ("javascript", "function twoSum(nums, target) {\n  for (let i = 0; i < 200000; i++) console.log('x'.repeat(50));\n  return [0, 1];\n}\n"),
    ("java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        for (int i = 0; i < 200000; i++) System.out.println(\"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\");\n        return new int[]{0, 1};\n    }\n}\n"),
    ("cpp", "#include <vector>\n#include <cstdio>\nusing namespace std;\nclass Solution { public:\n    vector<int> twoSum(vector<int>& nums, int target) { for (int i = 0; i < 200000; i++) printf(\"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\n\"); return {0, 1}; }\n};\n"),
])
def test_output_flood_is_truncated_without_crashing(lang, code):
    """EC-7.8: 10 MB of prints → truncated at 64 KB, run marked, no crash."""
    p = PROBLEMS["two-sum"]
    ex = run(execute(code, p.function_name, p.visible[:1], language=lang, problem=p))
    assert ex.stdout_truncated and len(ex.stdout) <= 64 * 1024 and not ex.crashed
    assert ex.tests["v1"].status == "ok"


@needs_docker
def test_streaming_reports_each_test_as_it_finishes():
    p = PROBLEMS["two-sum"]
    seen = []
    run(execute(p.reference_source("python"), p.function_name, p.visible, problem=p, on_test=seen.append))
    assert [s["id"] for s in seen] == ["v1", "v2", "v3"]


def test_language_we_dont_execute_is_unavailable_not_failed():
    """EC-7.16: allowed for writing, scored by reading."""
    p = PROBLEMS["two-sum"]
    ex = run(execute("func twoSum() {}", p.function_name, p.visible, language="go", problem=p))
    assert ex.unavailable == "language_not_executed" and not ex.tests
