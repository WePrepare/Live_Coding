"""Narration alignment (FR-7.10, §6.7) on 20 hand-labelled transcript + edit pairs."""
import pytest

from app import narration

STUB = "def f(nums, target):\n    pass\n"
HASH = "def f(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n"
NESTED = "def f(nums, target):\n    for i in range(len(nums)):\n        for j in range(i + 1, len(nums)):\n            if nums[i] + nums[j] == target:\n                return [i, j]\n"
SORTED = "def f(iv):\n    out = []\n    for a, b in sorted(iv):\n        out.append([a, b])\n    return out\n"
STACK = "def f(s):\n    stack = []\n    for c in s:\n        if c == '(':\n            stack.append(c)\n        else:\n            stack.pop()\n    return not stack\n"
BSEARCH = "def f(nums, t):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] < t:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n"
KADANE = "def f(nums):\n    best = cur = nums[0]\n    for x in nums[1:]:\n        cur = max(x, cur + x)\n        best = max(best, cur)\n    return best\n"
WINDOW = "def f(s):\n    last, start, best = {}, 0, 0\n    for i, ch in enumerate(s):\n        if ch in last and last[ch] >= start:\n            start = last[ch] + 1\n        last[ch] = i\n        best = max(best, i - start + 1)\n    return best\n"

# (what they said during the window, code before, code after, aligned?) — labelled by hand
PAIRS = [
    ("I'll keep a hash map of values I've seen", STUB, HASH, True),
    ("store each number in a dictionary with its index", STUB, HASH, True),
    ("look up the complement as I go", STUB, HASH, True),
    ("let me just try every pair first, brute force", STUB, NESTED, True),
    ("two nested loops over the array", STUB, NESTED, True),
    ("sort them by start time", STUB, SORTED, True),
    ("push opening brackets on a stack and pop when they close", STUB, STACK, True),
    ("binary search, check the middle each time", STUB, BSEARCH, True),
    ("keep a running best ending here, kadane style", STUB, KADANE, True),
    ("sliding window, move the left edge past the repeat", STUB, WINDOW, True),
    ("I'll use a hash map", STUB, NESTED, False),                    # said one thing, typed another
    ("sort first then scan", STUB, HASH, False),
    ("a stack should do it", STUB, BSEARCH, False),
    ("binary search on the answer", STUB, NESTED, False),
    ("umm okay wait", STUB, HASH, False),                            # no concept
    ("", STUB, HASH, False),                                         # silence
    ("hmm let me think about this", STUB, NESTED, False),
    ("now the dictionary lookup", NESTED, HASH, True),               # switching approach, narrated
    ("I'm switching to a hash map instead", NESTED, HASH, True),
    ("this is going to be quadratic, every pair", HASH, NESTED, True),
]


def window_case(text, before, after):
    snaps = [{"t_ms": 0, "source": before, "language": "python"}, {"t_ms": 14000, "source": after, "language": "python"}]
    utter = [{"t_ms": 5000, "dur_ms": 3000, "text": text}] if text else []
    return narration.align(utter, [2000, 6000, 12000], snaps, "f")


def test_twenty_pairs():
    assert len(PAIRS) == 20


@pytest.mark.parametrize("text,before,after,aligned", PAIRS)
def test_window_alignment(text, before, after, aligned):
    a = window_case(text, before, after)
    assert a["total_coding_windows"] == 1
    assert (a["aligned_windows"] == 1) == aligned, a["windows"]


def _round(utterances, edit_times, source=HASH):
    snaps = [{"t_ms": 0, "source": STUB, "language": "python"}] + \
            [{"t_ms": t, "source": source, "language": "python"} for t in range(10000, max(edit_times) + 10000, 10000)]
    return narration.align(utterances, edit_times, snaps, "f")       # autosave snapshots every 10 s


def test_state_silent():
    a = _round([], list(range(0, 300000, 5000)))
    assert a["state"] == "silent" and a["alignment_ratio"] == 0


def test_state_talked_before_only():
    talk = [{"t_ms": 1000, "dur_ms": 20000, "text": "I'll use a hash map from value to index and look up the complement, one pass, O(n) " * 3}]
    a = _round(talk, list(range(60000, 300000, 5000)))
    assert a["state"] == "talked_before_only"


def test_state_good_when_narrating_throughout():
    edits = list(range(0, 120000, 3000))
    talk = [{"t_ms": t, "dur_ms": 3000, "text": "store it in the hash map and check the complement"} for t in range(0, 120000, 15000)]
    a = _round(talk, edits)
    assert a["state"] == "good" and a["alignment_ratio"] >= 0.5


def test_state_sparse():
    edits = list(range(0, 150000, 3000))
    talk = [{"t_ms": t, "dur_ms": 3000, "text": "hash map lookup"} for t in (0, 90000)]   # with the ±5 s grace these cover 3 of 10 windows
    talk += [{"t_ms": t, "dur_ms": 20000, "text": "okay hmm right so now I think this part is fine"} for t in (15000, 30000, 60000, 75000, 105000, 120000)]
    a = _round(talk, edits)
    assert a["state"] == "sparse", a
