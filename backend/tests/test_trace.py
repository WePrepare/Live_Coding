"""Trace capture and derived metrics (FR-7.7, FR-7.11, §6.5, §6.8, AC-7.6)."""
import pytest

from app import trace
from app.problems import PROBLEMS
from app.trace import EditEvent

P = PROBLEMS["two-sum"]
SCAFFOLDS = list(P.stubs().values())


def ev(t, kind="insert", line=1, chars=1, **kw):
    return EditEvent(t_ms=t, kind=kind, line_start=line, line_end=kw.pop("line_end", line), chars=chars, **kw)


def test_coalescing_merges_single_line_typing():
    events = [ev(i * 100, chars=1, seq=i) for i in range(100)]
    out = trace.coalesce(events)
    assert len(out) == 1 and out[0].chars == 100


def test_coalescing_splits_on_line_kind_and_gap():
    events = [ev(0), ev(100), ev(200, line=2), ev(300, "delete", 2), ev(5000, "delete", 2), ev(5100, "delete", 2)]
    out = trace.coalesce(events)
    assert [(e.kind, e.line_start, e.chars) for e in out] == [("insert", 1, 2), ("insert", 2, 1), ("delete", 2, 1), ("delete", 2, 2)]


def test_a_twelve_minute_round_stays_around_400_events():
    """§6.5: ~400 events after coalescing. Typing comes in runs; backspaces in short bursts."""
    import random
    rng = random.Random(0)
    raw, t, line = [], 0, 1
    while len(raw) < 3000:                                 # ~3000 keystrokes over ~12 minutes
        for _ in range(rng.randint(5, 30)):
            t += rng.randint(80, 250)
            raw.append(ev(t, "insert", line))
        if rng.random() < 0.3:
            for _ in range(rng.randint(1, 4)):
                t += rng.randint(60, 150)
                raw.append(ev(t, "delete", line))
        if rng.random() < 0.25:
            line += 1
        if rng.random() < 0.1:
            t += rng.randint(3000, 20000)                  # thinking pause
    n = len(trace.coalesce(raw))
    assert n <= 450, n


# 30 paste cases (§12): (text, copied_in_editor, earlier_buffers, expected)
EARLIER = ["def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n"]
PASTES = [
    ("x = 1", False, [], None),                                                       # < 40 chars: ignored
    ("return [seen[target - x], i]", False, [], None),
    ("short paste of thirty-nine characters!!", False, [], None),
    (SCAFFOLDS[0], False, [], "scaffold"),                                             # the python stub
    (P.stub("java"), False, [], "scaffold"),
    (P.stub("cpp"), False, [], "scaffold"),
    (P.stub("javascript"), False, [], "scaffold"),
    ("def two_sum(nums, target):\n    # return [i, j]\n    pass", False, [], "scaffold"),
    ("def two_sum(nums, target):\n    # return [i, j]\n    pass  ", False, [], "scaffold"),
    ("class Solution {\n    public int[] twoSum(int[] nums, int target) {", False, [], "scaffold"),
    ("    for i, x in enumerate(nums):\n        if target - x in seen:", False, EARLIER, "internal"),
    ("        if target - x in seen:\n            return [seen[target - x], i]", False, EARLIER, "internal"),
    ("seen = {}\n    for i, x in enumerate(nums):\n        if target", False, EARLIER, "internal"),
    ("anything at all that is longer than forty characters", True, [], "internal"),       # copied in this editor
    ("for (int i = 0; i < nums.length; i++) { int need = target - nums[i]; }", True, [], "internal"),
    ("    for i, x in enumerate(nums):\n        if target - x in seen:", True, [], "internal"),
    ("from collections import defaultdict\nd = defaultdict(list)\nfor i, x in enumerate(nums): d[x].append(i)", False, EARLIER, "external"),
    ("def two_sum(nums, target):\n    lookup = dict()\n    for idx, val in enumerate(nums):\n        if target - val in lookup: return [lookup[target - val], idx]\n        lookup[val] = idx", False, [], "external"),
    ("Map<Integer, Integer> map = new HashMap<>();\nfor (int i = 0; i < nums.length; i++) {", False, [], "external"),
    ("unordered_map<int,int> m; for (int i = 0; i < n; i++) { if (m.count(t - a[i])) return {m[t - a[i]], i}; m[a[i]] = i; }", False, [], "external"),
    ("const m = new Map(); for (let i = 0; i < nums.length; i++) { if (m.has(target - nums[i])) return [m.get(target - nums[i]), i]; m.set(nums[i], i); }", False, [], "external"),
    ("# solution from the internet\n" * 3, False, [], "external"),
    ("x" * 41, False, [], "external"),
    ("    for i, x in enumerate(nums):\n        if target - x in seen:", False, [], "external"),  # not in any earlier buffer
    ("for i in range(len(nums)):\n    for j in range(i + 1, len(nums)):\n        pass", False, EARLIER, "external"),
    ("    seen[x] = i\n    return []\n    # extra lines nobody wrote here before", False, EARLIER, "external"),
    ("print('debugging the two sum solution right now')", False, [], "external"),
    ("def helper(a, b):\n    return a + b  # some helper pasted from notes", False, [], "external"),
    ("seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:", False, EARLIER, "internal"),
    (P.stub("python").replace("pass", "pass\n"), False, [], "scaffold"),
]


def test_thirty_paste_cases():
    assert len(PASTES) == 30


@pytest.mark.parametrize("text,copied,earlier,want", PASTES)
def test_paste_classification(text, copied, earlier, want):
    assert trace.classify_paste(text, len(text), SCAFFOLDS, earlier, copied) == want


def test_approach_change_is_a_big_delete_within_20s():
    events = [ev(1000, "insert", 1, 300, buffer_chars=300),
              ev(60000, "delete", 3, 60, buffer_chars=240),
              ev(65000, "delete", 4, 80, buffer_chars=160),          # 140 of 300 = 47% within 20 s
              ev(70000, "insert", 2, 50, buffer_chars=210),
              ev(200000, "delete", 2, 10, buffer_chars=200)]
    assert trace.approach_changes(events) == [65000]


def test_small_edits_are_not_approach_changes():
    events = [ev(1000, "insert", 1, 300, buffer_chars=300)] + \
             [ev(10000 + i * 30000, "delete", 2, 20, buffer_chars=300 - 20 * (i + 1)) for i in range(5)]
    assert trace.approach_changes(events) == []


def test_thrash_counts_deletes_on_churned_lines():
    events = [ev(0, "insert", 5), ev(1, "delete", 5), ev(2, "insert", 5), ev(3, "delete", 5), ev(4, "insert", 9)]
    assert trace.thrash_score(events) == pytest.approx(2 / 5)


def test_read_time_and_first_run():
    events = [ev(0, "cursor"), ev(41000, "insert"), ev(90000, "run")]
    assert trace.read_time_ms(events) == 41000
    assert trace.first_run_ms(events, []) == 90000


def test_silent_stretches():
    events = [ev(t, "insert") for t in range(0, 100000, 5000)]
    utter = [{"t_ms": 40000, "dur_ms": 3000, "text": "now a hash map"}]
    stretches = trace.silent_stretches(events, utter)
    assert stretches == [(0, 40000), (45000, 95000)]


def test_buffer_cleared_detection():
    events = [ev(0, "insert", 1, 200, buffer_chars=200), ev(5000, "delete", 1, 198, buffer_chars=2)]
    assert trace.buffer_cleared(events) == 5000


def test_completeness():
    assert trace.completeness(set(range(98)), 100) == 0.98
    assert trace.completeness(set(), None) is None


def test_phases_split_at_approach_changes():
    snaps = [{"t_ms": 10000, "source": "def two_sum(nums, target):\n    for i in range(len(nums)):\n        for j in range(len(nums)):\n            pass\n", "language": "python"},
             {"t_ms": 90000, "source": EARLIER[0], "language": "python"}]
    from app.replay import _label
    out = trace.phases([60000], 120000, snaps, _label(P))
    assert [p["label"] for p in out] == ["brute force: nested loops", "hash map approach"]
