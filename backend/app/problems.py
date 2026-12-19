"""Problem bank (the M5 stand-in: M5 owns problems on the platform).

Each problem carries four test tiers (FR-7.5, Trap 4):
  visible      3 sanity tests, shown and run on every Run
  hidden       edge cases, run on submit, results withheld until the report
  stress       large inputs with a calibrated time limit (efficiency; part of the hidden suite)
  adversarial  one case per problem, revealed only in the report

Expected values are computed at startup from the trusted Python reference, so the sandbox
never sees them: it only returns what the student's function produced.

Strings: inputs use code points below 256 so C++ (byte strings) agrees with the other languages.
"""
from __future__ import annotations

import inspect
import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import codegen
from . import practice
from .languages import EXECUTED, LANGUAGES

CALIBRATION_FILE = Path(__file__).with_name("calibration.json")
VISIBLE_LIMIT_MS = 2000          # tiny inputs: generous, same for every language
STRESS_DEFAULT_BASE_MS = 190     # uncalibrated: 1.5 s in Python at the default x8
STRESS_FLOOR_MS = 50              # x max(1, multiplier): absorbs timer noise and JIT warm-up on tiny reference times
SCALING_SIZES = (100, 200, 400, 800, 1600)


@dataclass
class TestCase:
    id: str
    args: list
    expected: Any = None
    tier: str = "visible"          # visible | hidden | stress | adversarial
    note: str = ""                 # what this case checks (shown in reports, never the input)
    base_ms: float | None = None   # stress only: calibrated C++-equivalent time (3 x median of the reference)

    @property
    def visibility(self) -> str:   # the spec's 3-way view: stress is part of the hidden suite
        return {"stress": "hidden"}.get(self.tier, self.tier)

    def public(self) -> dict:
        return {"id": self.id, "args": self.args, "expected": self.expected, "note": self.note}


@dataclass
class Problem:
    id: str
    title: str
    difficulty: str
    function_name: str               # snake_case; camelCase in Java / C++ / JS
    params: list[tuple[str, str]]
    returns: str
    statement: str
    constraints_text: str
    reference: Callable
    references: dict[str, str]       # java / cpp / javascript reference sources (python comes from `reference`)
    compare: str                     # exact | unordered
    expected_complexity: str
    expected_minutes: int
    hints: list[str]                 # fallback hint ladder, rungs 1-4
    approach_concepts: list[str]     # concepts that describe a good approach (narration partial credit)
    generator: Callable[[int, random.Random], list]   # scaled inputs for empirical complexity
    visible: list[TestCase] = field(default_factory=list)
    hidden: list[TestCase] = field(default_factory=list)
    stress: list[TestCase] = field(default_factory=list)
    adversarial: list[TestCase] = field(default_factory=list)
    stub_comment: str = ""
    time_multipliers: dict[str, float] = field(default_factory=dict)
    calibrated: bool = False

    @property
    def optimal_complexity(self) -> str:      # older name, used by the helper
        return self.expected_complexity

    # ------------------------------------------------------------ tests
    def all_tests(self) -> list[TestCase]:
        # stress last: Java and C++ stop at the first timeout, which must not cost correctness tests
        return self.visible + self.hidden + self.adversarial + self.stress

    def hidden_suite(self) -> list[TestCase]:
        return self.hidden + self.adversarial + self.stress

    def multiplier(self, lang: str) -> float:
        return self.time_multipliers.get(lang) or LANGUAGES[lang].multiplier

    def limit_ms(self, t: TestCase, lang: str) -> int:
        """FR-7.4: per-test limit = base_ms x time_multipliers[language]."""
        if t.tier != "stress":
            return VISIBLE_LIMIT_MS
        base = t.base_ms if t.base_ms else STRESS_DEFAULT_BASE_MS
        mult = self.multiplier(lang)
        floor = STRESS_FLOOR_MS * max(1.0, LANGUAGES[lang].multiplier)
        return int(min(VISIBLE_LIMIT_MS, max(floor, base * mult)))   # never beyond the per-test cap

    # ------------------------------------------------------------ code
    @property
    def starter_code(self) -> str:      # kept for the Python-only callers
        return self.stub("python")

    def stub(self, lang: str) -> str:
        return codegen.stub(lang, self.function_name, self.params, self.returns, self.stub_comment)

    def stubs(self) -> dict[str, str]:
        return {k: self.stub(k) for k in LANGUAGES}

    def reference_source(self, lang: str) -> str:
        if lang == "python":
            src = inspect.getsource(self.reference)
            return src.replace(self.reference.__name__, self.function_name, 1)
        return self.references[lang]

    def scaling_inputs(self, seed: int = 7) -> list[TestCase]:
        rng = random.Random(seed)
        return [TestCase(f"n{n}", self.generator(n, rng), tier="bench") for n in SCALING_SIZES]

    def signature_text(self, lang: str = "python") -> str:
        from .languages import function_name
        return f"{function_name(self.function_name, lang)}(" + ", ".join(f"{p}: {t}" for p, t in self.params) + f") -> {self.returns}"

    def public(self, lang: str = "python") -> dict:
        return {
            "id": self.id,
            "question_id": self.id,
            "title": self.title,
            "difficulty": self.difficulty,
            "function_name": self.function_name,
            "params": [{"name": p, "type": t} for p, t in self.params],
            "returns": self.returns,
            "statement": self.statement,
            "constraints_text": self.constraints_text,
            "signature": self.stubs(),
            "starter_code": self.stub(lang),
            "expected_minutes": self.expected_minutes,
            "examples": [t.public() for t in self.visible],
            "hidden_count": len(self.hidden) + len(self.stress),
            "stress_count": len(self.stress),
            "languages": [{"id": k, "label": v.label, "monaco": v.monaco, "executed": v.executed}
                          for k, v in LANGUAGES.items()],
        }

    def summary(self) -> dict:
        return {"id": self.id, "title": self.title, "difficulty": self.difficulty, "topic": practice.TOPIC[self.id]}


# --------------------------------------------------------------------------- python references

def _two_sum_ref(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i]
        seen[x] = i
    return []


def _valid_parens_ref(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return not stack


def _longest_unique_ref(s):
    last, start, best = {}, 0, 0
    for i, ch in enumerate(s):
        if ch in last and last[ch] >= start:
            start = last[ch] + 1
        last[ch] = i
        best = max(best, i - start + 1)
    return best


def _merge_intervals_ref(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _max_subarray_ref(nums):
    best = cur = nums[0]
    for x in nums[1:]:
        cur = max(x, cur + x)
        best = max(best, cur)
    return best


def _binary_search_ref(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


REFS = {
    "two-sum": {
        "java": """import java.util.*;

class Solution {
    public int[] twoSum(int[] nums, int target) {
        Map<Integer, Integer> seen = new HashMap<>();
        for (int i = 0; i < nums.length; i++) {
            Integer j = seen.get(target - nums[i]);
            if (j != null) return new int[]{j, i};
            seen.put(nums[i], i);
        }
        return new int[0];
    }
}
""",
        "cpp": """#include <vector>
#include <unordered_map>
using namespace std;

class Solution {
public:
    vector<int> twoSum(vector<int>& nums, int target) {
        unordered_map<int, int> seen;
        for (int i = 0; i < (int)nums.size(); i++) {
            auto it = seen.find(target - nums[i]);
            if (it != seen.end()) return {it->second, i};
            seen[nums[i]] = i;
        }
        return {};
    }
};
""",
        "javascript": """function twoSum(nums, target) {
  const seen = new Map();
  for (let i = 0; i < nums.length; i++) {
    if (seen.has(target - nums[i])) return [seen.get(target - nums[i]), i];
    seen.set(nums[i], i);
  }
  return [];
}
""",
    },
    "valid-parentheses": {
        "java": """import java.util.*;

class Solution {
    public boolean validParentheses(String s) {
        Deque<Character> stack = new ArrayDeque<>();
        for (char c : s.toCharArray()) {
            if (c == '(' || c == '[' || c == '{') stack.push(c);
            else {
                char open = c == ')' ? '(' : c == ']' ? '[' : '{';
                if (stack.isEmpty() || stack.pop() != open) return false;
            }
        }
        return stack.isEmpty();
    }
}
""",
        "cpp": """#include <string>
#include <vector>
using namespace std;

class Solution {
public:
    bool validParentheses(string s) {
        vector<char> st;
        for (char c : s) {
            if (c == '(' || c == '[' || c == '{') st.push_back(c);
            else {
                char open = c == ')' ? '(' : c == ']' ? '[' : '{';
                if (st.empty() || st.back() != open) return false;
                st.pop_back();
            }
        }
        return st.empty();
    }
};
""",
        "javascript": """function validParentheses(s) {
  const pairs = {")": "(", "]": "[", "}": "{"};
  const stack = [];
  for (const ch of s) {
    if ("([{".includes(ch)) stack.push(ch);
    else if (!stack.length || stack.pop() !== pairs[ch]) return false;
  }
  return stack.length === 0;
}
""",
    },
    "longest-unique-substring": {
        "java": """import java.util.*;

class Solution {
    public int longestUniqueSubstring(String s) {
        Map<Character, Integer> last = new HashMap<>();
        int start = 0, best = 0;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            Integer p = last.get(c);
            if (p != null && p >= start) start = p + 1;
            last.put(c, i);
            best = Math.max(best, i - start + 1);
        }
        return best;
    }
}
""",
        "cpp": """#include <string>
#include <vector>
#include <algorithm>
using namespace std;

class Solution {
public:
    int longestUniqueSubstring(string s) {
        vector<int> last(256, -1);
        int start = 0, best = 0;
        for (int i = 0; i < (int)s.size(); i++) {
            unsigned char c = s[i];
            if (last[c] >= start) start = last[c] + 1;
            last[c] = i;
            best = max(best, i - start + 1);
        }
        return best;
    }
};
""",
        "javascript": """function longestUniqueSubstring(s) {
  const last = new Map();
  let start = 0, best = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (last.has(ch) && last.get(ch) >= start) start = last.get(ch) + 1;
    last.set(ch, i);
    best = Math.max(best, i - start + 1);
  }
  return best;
}
""",
    },
    "merge-intervals": {
        "java": """import java.util.*;

class Solution {
    public int[][] mergeIntervals(int[][] intervals) {
        Arrays.sort(intervals, (a, b) -> a[0] != b[0] ? Integer.compare(a[0], b[0]) : Integer.compare(a[1], b[1]));
        List<int[]> out = new ArrayList<>();
        for (int[] iv : intervals) {
            if (!out.isEmpty() && iv[0] <= out.get(out.size() - 1)[1])
                out.get(out.size() - 1)[1] = Math.max(out.get(out.size() - 1)[1], iv[1]);
            else out.add(new int[]{iv[0], iv[1]});
        }
        return out.toArray(new int[0][]);
    }
}
""",
        "cpp": """#include <vector>
#include <algorithm>
using namespace std;

class Solution {
public:
    vector<vector<int>> mergeIntervals(vector<vector<int>>& intervals) {
        sort(intervals.begin(), intervals.end());
        vector<vector<int>> out;
        for (auto& iv : intervals) {
            if (!out.empty() && iv[0] <= out.back()[1]) out.back()[1] = max(out.back()[1], iv[1]);
            else out.push_back({iv[0], iv[1]});
        }
        return out;
    }
};
""",
        "javascript": """function mergeIntervals(intervals) {
  const sorted = intervals.map(x => [x[0], x[1]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const out = [];
  for (const [a, b] of sorted) {
    if (out.length && a <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], b);
    else out.push([a, b]);
  }
  return out;
}
""",
    },
    "max-subarray": {
        "java": """class Solution {
    public int maxSubarray(int[] nums) {
        int best = nums[0], cur = nums[0];
        for (int i = 1; i < nums.length; i++) {
            cur = Math.max(nums[i], cur + nums[i]);
            best = Math.max(best, cur);
        }
        return best;
    }
}
""",
        "cpp": """#include <vector>
#include <algorithm>
using namespace std;

class Solution {
public:
    int maxSubarray(vector<int>& nums) {
        int best = nums[0], cur = nums[0];
        for (size_t i = 1; i < nums.size(); i++) {
            cur = max(nums[i], cur + nums[i]);
            best = max(best, cur);
        }
        return best;
    }
};
""",
        "javascript": """function maxSubarray(nums) {
  let best = nums[0], cur = nums[0];
  for (let i = 1; i < nums.length; i++) {
    cur = Math.max(nums[i], cur + nums[i]);
    best = Math.max(best, cur);
  }
  return best;
}
""",
    },
    "binary-search": {
        "java": """class Solution {
    public int binarySearch(int[] nums, int target) {
        int lo = 0, hi = nums.length - 1;
        while (lo <= hi) {
            int mid = lo + (hi - lo) / 2;
            if (nums[mid] == target) return mid;
            if (nums[mid] < target) lo = mid + 1; else hi = mid - 1;
        }
        return -1;
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    int binarySearch(vector<int>& nums, int target) {
        int lo = 0, hi = (int)nums.size() - 1;
        while (lo <= hi) {
            int mid = lo + (hi - lo) / 2;
            if (nums[mid] == target) return mid;
            if (nums[mid] < target) lo = mid + 1; else hi = mid - 1;
        }
        return -1;
    }
};
""",
        "javascript": """function binarySearch(nums, target) {
  let lo = 0, hi = nums.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (nums[mid] === target) return mid;
    if (nums[mid] < target) lo = mid + 1; else hi = mid - 1;
  }
  return -1;
}
""",
    },
}


# --------------------------------------------------------------------------- input generators (§6.6)

def _gen_two_sum(n, rng):
    evens = [2 * i for i in range(n - 2)]
    rng.shuffle(evens)
    return [evens + [4 * n + 1, 4 * n + 3], 8 * n + 4]      # the only odd pair is at the end


def _gen_parens(n, rng):
    out, stack = [], []
    for i in range(n):
        if stack and (rng.random() < 0.5 or len(stack) >= n - i):
            out.append({"(": ")", "[": "]", "{": "}"}[stack.pop()])
        else:
            c = rng.choice("([{")
            stack.append(c)
            out.append(c)
    while stack:
        out.append({"(": ")", "[": "]", "{": "}"}[stack.pop()])
    return ["".join(out)]


def _gen_unique(n, rng):
    # all-distinct characters: the worst case for a re-scan; bench only, so code points may exceed 255
    chars = [chr(0x100 + i) for i in range(n)]
    return ["".join(chars)]


def _gen_intervals(n, rng):
    return [[[a, a + rng.randint(0, 5)] for a in (rng.randint(0, 4 * n) for _ in range(n))]]


def _gen_max_sub(n, rng):
    return [[rng.randint(-100, 100) for _ in range(n)]]


def _gen_bsearch(n, rng):
    return [list(range(0, 2 * n, 2)), 2 * rng.randint(0, n - 1)]


def _cycle_string(n: int, period: int) -> str:
    return "".join(chr(33 + (i % period)) for i in range(n))


# --------------------------------------------------------------------------- bank

def _build() -> dict[str, Problem]:
    rng = random.Random(42)
    problems = [
        Problem(
            id="two-sum", title="Two sum", difficulty="Easy", function_name="two_sum",
            params=[("nums", "int[]"), ("target", "int")], returns="int[]",
            statement=(
                "Given a list of integers `nums` and an integer `target`, return the indices "
                "of the two numbers that add up to `target`.\n\n"
                "Exactly one valid pair exists, and you may not use the same element twice. "
                "Return the two indices in any order.\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="2 ≤ len(nums) ≤ 10^5 · values fit in a 32-bit int · exactly one answer",
            reference=_two_sum_ref, references=REFS["two-sum"], compare="unordered",
            expected_complexity="O(n)", expected_minutes=12, stub_comment="return [i, j]",
            approach_concepts=["hash_map"], generator=_gen_two_sum,
            hints=[
                "For each number, think about which other value it would need to reach the target.",
                "If you could instantly check whether `target - x` has appeared earlier, one pass "
                "over the list would be enough. Which data structure gives instant lookups?",
                "Outline: create an empty map from value to index. Walk the list. If target - x is "
                "in the map, return both indices. Otherwise store x.",
                "seen = {}\nfor i, x in enumerate(nums):\n    if target - x in seen: return [seen[target - x], i]",
            ],
            visible=[
                TestCase("v1", [[2, 7, 11, 15], 9], note="basic pair"),
                TestCase("v2", [[3, 2, 4], 6], note="pair not at the start"),
                TestCase("v3", [[3, 3], 6], note="duplicate values"),
            ],
            hidden=[
                TestCase("h1", [[-4, 1, 9, -2, 8], 6], note="negative numbers"),
                TestCase("h2", [[0, 5, 0], 0], note="zeros"),
                TestCase("h3", [[1, 2], 3], note="smallest input"),
                TestCase("h4", [[5, 75, 25, -10, 100], 15], note="negative partner"),
            ],
            stress=[
                TestCase("s1", [list(range(20000)), 39997], note="20k elements, pair at the end"),
                TestCase("s2", [list(range(0, 60000, 3)) + [1], 59998], note="20k elements, partner appended last"),
            ],
            adversarial=[TestCase("a1", [[3, 2, 3], 6], note="same value twice: must not reuse one element")],
        ),
        Problem(
            id="valid-parentheses", title="Valid brackets", difficulty="Easy", function_name="valid_parentheses",
            params=[("s", "str")], returns="bool",
            statement=(
                "Given a string `s` containing only the characters `()[]{}`, return `True` if "
                "every bracket is closed by the same type of bracket in the correct order, "
                "and `False` otherwise.\n\nAn empty string is valid.\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="0 ≤ len(s) ≤ 10^5 · only ()[]{}",
            reference=_valid_parens_ref, references=REFS["valid-parentheses"], compare="exact",
            expected_complexity="O(n)", expected_minutes=10,
            approach_concepts=["stack"], generator=_gen_parens,
            hints=[
                "The most recently opened bracket must be the first one to close. "
                "What structure works in last-in, first-out order?",
                "Push opening brackets onto a stack. On a closing bracket, the top of the stack "
                "must be its matching opener. At the end, the stack must be empty.",
                "Outline: map each closer to its opener. Loop over characters; push openers; "
                "for closers, fail if the stack is empty or the popped value doesn't match. "
                "Return whether the stack is empty.",
                "pairs = {')': '(', ']': '[', '}': '{'}\nif not stack or stack.pop() != pairs[ch]:\n    return False",
            ],
            visible=[
                TestCase("v1", ["()[]{}"], note="simple pairs"),
                TestCase("v2", ["(]"], note="mismatched type"),
                TestCase("v3", ["{[()]}"], note="nested"),
            ],
            hidden=[
                TestCase("h1", [""], note="empty string"),
                TestCase("h2", ["(("], note="unclosed openers"),
                TestCase("h3", ["))"], note="closer with empty stack"),
                TestCase("h4", ["([)]"], note="interleaved"),
            ],
            stress=[
                TestCase("s1", ["(" * 50000 + ")" * 50000], note="100k deeply nested"),
                TestCase("s2", ["()[]{}" * 20000 + "("], note="120k with one unclosed at the end"),
            ],
            adversarial=[TestCase("a1", [")("], note="closer before opener: a counter alone says valid")],
        ),
        Problem(
            id="longest-unique-substring", title="Longest substring without repeats", difficulty="Medium",
            function_name="longest_unique_substring", params=[("s", "str")], returns="int",
            statement=(
                "Given a string `s`, return the length of the longest substring that contains "
                "no repeated characters.\n\nFor example, in `\"abcabcbb\"` the answer is `3` (`\"abc\"`).\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="0 ≤ len(s) ≤ 10^5 · characters have code points below 256",
            reference=_longest_unique_ref, references=REFS["longest-unique-substring"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["sliding_window", "hash_map"], generator=_gen_unique,
            hints=[
                "Think of a window over the string that only ever contains unique characters. "
                "What should happen to the window when a repeat arrives?",
                "Use a sliding window: extend the right edge one character at a time. When the new "
                "character is already inside the window, move the left edge just past its "
                "previous position. Track the best window length.",
                "Outline: last_seen = {}, start = 0, best = 0. For each i, ch: if ch was seen at or after "
                "start, set start = last_seen[ch] + 1. Update last_seen[ch] = i and best = max(best, i - start + 1).",
                "if ch in last and last[ch] >= start:\n    start = last[ch] + 1\nbest = max(best, i - start + 1)",
            ],
            visible=[
                TestCase("v1", ["abcabcbb"], note="classic"),
                TestCase("v2", ["bbbbb"], note="all same"),
                TestCase("v3", ["pwwkew"], note="answer in the middle"),
            ],
            hidden=[
                TestCase("h1", [""], note="empty string"),
                TestCase("h2", ["abba"], note="left edge must not move backwards"),
                TestCase("h3", [" "], note="single space"),
                TestCase("h4", ["dvdf"], note="restart inside window"),
            ],
            stress=[
                TestCase("s1", [_cycle_string(100000, 200)], note="100k chars, repeats every 200"),
                TestCase("s2", [_cycle_string(60000, 180)], note="60k chars, long unique runs"),
            ],
            adversarial=[TestCase("a1", ["tmmzuxt"], note="an old repeat outside the window must be ignored")],
        ),
        Problem(
            id="merge-intervals", title="Merge intervals", difficulty="Medium", function_name="merge_intervals",
            params=[("intervals", "int[][]")], returns="int[][]",
            statement=(
                "Given a list of intervals `[start, end]`, merge all overlapping intervals and "
                "return the merged list sorted by start.\n\n"
                "Intervals that touch, like `[1, 4]` and `[4, 5]`, count as overlapping.\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="0 ≤ len(intervals) ≤ 10^5 · start ≤ end",
            reference=_merge_intervals_ref, references=REFS["merge-intervals"], compare="exact",
            expected_complexity="O(n log n)", expected_minutes=20,
            approach_concepts=["sorting", "linear_scan"], generator=_gen_intervals,
            hints=[
                "Overlaps are hard to spot in random order. Is there an order that puts every "
                "interval next to the ones it could merge with?",
                "Sort by start. Then walk through once: each interval either extends the last "
                "merged interval or starts a new one.",
                "Outline: sort intervals. result = []. For each [a, b]: if result and a <= "
                "result[-1][1], set result[-1][1] = max(result[-1][1], b); else append [a, b].",
                "if out and a <= out[-1][1]:\n    out[-1][1] = max(out[-1][1], b)\nelse: out.append([a, b])",
            ],
            visible=[
                TestCase("v1", [[[1, 3], [2, 6], [8, 10], [15, 18]]], note="basic overlap"),
                TestCase("v2", [[[1, 4], [4, 5]]], note="touching intervals"),
                TestCase("v3", [[[5, 6], [1, 2]]], note="unsorted input"),
            ],
            hidden=[
                TestCase("h1", [[]], note="empty list"),
                TestCase("h2", [[[1, 10], [2, 3], [4, 5]]], note="fully contained"),
                TestCase("h3", [[[1, 4], [0, 0]]], note="zero-length interval"),
                TestCase("h4", [[[2, 3], [4, 5], [6, 7], [1, 10]]], note="one swallows all"),
            ],
            stress=[
                TestCase("s1", [[[i * 2, i * 2 + 1] for i in range(30000, 0, -1)]], note="30k disjoint, reversed"),
                TestCase("s2", [[[i, i + 2] for i in range(40000)]], note="40k chained overlaps"),
            ],
            adversarial=[TestCase("a1", [[[1, 4], [2, 3]]], note="a contained interval must not shrink the end")],
        ),
        Problem(
            id="max-subarray", title="Maximum subarray", difficulty="Medium", function_name="max_subarray",
            params=[("nums", "int[]")], returns="int",
            statement=(
                "Given a non-empty list of integers `nums`, return the largest sum of any "
                "contiguous, non-empty subarray.\n\n"
                "For `[-2, 1, -3, 4, -1, 2, 1, -5, 4]` the answer is `6` (`[4, -1, 2, 1]`).\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="1 ≤ len(nums) ≤ 10^5 · -10^4 ≤ nums[i] ≤ 10^4",
            reference=_max_subarray_ref, references=REFS["max-subarray"], compare="exact",
            expected_complexity="O(n)", expected_minutes=15,
            approach_concepts=["dynamic_programming", "linear_scan"], generator=_gen_max_sub,
            hints=[
                "Think about the best subarray that ends exactly at each position.",
                "Walk left to right keeping the best sum ending here: either extend the previous "
                "run or start fresh at the current number. Track the best you've seen.",
                "Outline: cur = best = nums[0]. For each later x: cur = max(x, cur + x); best = max(best, cur).",
                "cur = max(x, cur + x)\nbest = max(best, cur)",
            ],
            visible=[
                TestCase("v1", [[-2, 1, -3, 4, -1, 2, 1, -5, 4]], note="classic"),
                TestCase("v2", [[1]], note="single element"),
                TestCase("v3", [[5, 4, -1, 7, 8]], note="whole array"),
            ],
            hidden=[
                TestCase("h1", [[-3, -1, -2]], note="all negative"),
                TestCase("h2", [[0]], note="zero"),
                TestCase("h3", [[-1, 2]], note="drop the prefix"),
                TestCase("h4", [[2, -1, 2, -1, 2]], note="carry through small dips"),
            ],
            stress=[
                TestCase("s1", [[rng.randint(-100, 100) for _ in range(20000)]], note="20k random values"),
                TestCase("s2", [[(-1) ** i * (i % 97) for i in range(30000)]], note="30k alternating"),
            ],
            adversarial=[TestCase("a1", [[-7]], note="one negative number: starting best at 0 is wrong")],
        ),
        Problem(
            id="binary-search", title="Binary search", difficulty="Easy", function_name="binary_search",
            params=[("nums", "int[]"), ("target", "int")], returns="int",
            statement=(
                "Given a list `nums` sorted in ascending order with distinct values, return the index "
                "of `target`, or `-1` if it isn't there.\n\n"
                "Aim for better than checking every element.\n\n"
                "Talk me through your approach before you code."
            ),
            constraints_text="0 ≤ len(nums) ≤ 10^5 · sorted ascending · distinct",
            reference=_binary_search_ref, references=REFS["binary-search"], compare="exact",
            expected_complexity="O(log n)", expected_minutes=10,
            approach_concepts=["binary_search"], generator=_gen_bsearch,
            hints=[
                "The list is sorted. What does comparing the target with the middle element tell you?",
                "Keep a range [lo, hi] that must contain the target. Check the middle and throw away "
                "the half that can't contain it.",
                "Outline: lo = 0, hi = len - 1. While lo <= hi: mid = (lo + hi) // 2; return mid on a match; "
                "move lo or hi past mid. Return -1.",
                "mid = (lo + hi) // 2\nif nums[mid] < target: lo = mid + 1\nelse: hi = mid - 1",
            ],
            visible=[
                TestCase("v1", [[-1, 0, 3, 5, 9, 12], 9], note="present"),
                TestCase("v2", [[-1, 0, 3, 5, 9, 12], 2], note="absent"),
                TestCase("v3", [[5], 5], note="single element"),
            ],
            hidden=[
                TestCase("h1", [[], 5], note="empty list"),
                TestCase("h2", [[1, 3], 3], note="last element"),
                TestCase("h3", [[1, 3], 0], note="smaller than everything"),
                TestCase("h4", [[2, 4, 6, 8, 10], 2], note="first element"),
            ],
            stress=[
                TestCase("s1", [list(range(0, 200000, 2)), 199998], note="100k elements, last one"),
                TestCase("s2", [list(range(0, 200000, 2)), 7], note="100k elements, absent"),
            ],
            adversarial=[TestCase("a1", [[1, 2, 3, 4, 5, 6, 7, 8], 8], note="off-by-one at the upper bound")],
        ),
    ]

    from . import problems_neetcode          # NeetCode 150 problems that fit the typed signatures
    problems += problems_neetcode.build(Problem, TestCase)
    problems += practice.build(Problem, TestCase)

    calibration = load_calibration()
    for p in problems:
        for tier in ("visible", "hidden", "stress", "adversarial"):   # the list a test sits in decides its tier
            for t in getattr(p, tier):
                t.tier = tier
        for t in p.all_tests():
            t.expected = p.reference(*[_clone(a) for a in t.args])
        cal = calibration.get(p.id)
        if cal:
            p.calibrated = True
            p.time_multipliers = dict(cal.get("multipliers", {}))
            for t in p.stress:
                if t.id in cal.get("base_ms", {}):
                    t.base_ms = float(cal["base_ms"][t.id])
    return {p.id: p for p in problems}


def load_calibration() -> dict:
    try:
        return json.loads(CALIBRATION_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _clone(x):
    import copy
    return copy.deepcopy(x)


PROBLEMS: dict[str, Problem] = _build()


def get_problem(problem_id: str) -> Problem | None:
    return PROBLEMS.get(problem_id)


assert all(set(p.references) == set(EXECUTED) - {"python"} for p in PROBLEMS.values())
