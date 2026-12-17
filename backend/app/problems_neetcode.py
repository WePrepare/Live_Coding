"""NeetCode 150 problems that fit the typed-signature system (int, bool, str, int[], int[][]).

These are the classic interview problems from the NeetCode 150 list. The statements are written
for this module, not copied from LeetCode. Problems that need linked lists, trees, graphs or
string arrays are left out until codegen supports those types.

Each problem follows the bank rules in problems.py: references in 4 languages (Python sources are
self-contained because they are shipped into the sandbox), 3 visible / 4 hidden / 2 stress /
1 adversarial test, a 4-rung hint ladder, approach concepts and a scaling generator.
Expected values are computed from the Python reference at startup.

Integer results are kept inside 32 bits so Java and C++ agree with Python; each statement's
constraints say so.
"""
from __future__ import annotations

import math
import random

TALK = "\n\nTalk me through your approach before you code."


# --------------------------------------------------------------------------- python references

def _contains_duplicate_ref(nums):
    seen = set()
    for x in nums:
        if x in seen:
            return True
        seen.add(x)
    return False


def _is_anagram_ref(s, t):
    if len(s) != len(t):
        return False
    counts = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    for ch in t:
        if counts.get(ch, 0) == 0:
            return False
        counts[ch] -= 1
    return True


def _is_palindrome_ref(s):
    chars = [c.lower() for c in s if ("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9")]
    return chars == chars[::-1]


def _max_profit_ref(prices):
    low, best = prices[0], 0
    for p in prices:
        low = min(low, p)
        best = max(best, p - low)
    return best


def _product_except_self_ref(nums):
    n = len(nums)
    out = [1] * n
    pre = 1
    for i in range(n):
        out[i] = pre
        pre *= nums[i]
    suf = 1
    for i in range(n - 1, -1, -1):
        out[i] *= suf
        suf *= nums[i]
    return out


def _longest_consecutive_ref(nums):
    s = set(nums)
    best = 0
    for x in s:
        if x - 1 not in s:
            y = x
            while y + 1 in s:
                y += 1
            best = max(best, y - x + 1)
    return best


def _max_area_ref(height):
    i, j, best = 0, len(height) - 1, 0
    while i < j:
        best = max(best, min(height[i], height[j]) * (j - i))
        if height[i] < height[j]:
            i += 1
        else:
            j -= 1
    return best


def _daily_temperatures_ref(temperatures):
    out = [0] * len(temperatures)
    stack = []
    for i, t in enumerate(temperatures):
        while stack and temperatures[stack[-1]] < t:
            j = stack.pop()
            out[j] = i - j
        stack.append(i)
    return out


def _rob_ref(nums):
    a = b = 0
    for x in nums:
        a, b = b, max(b, a + x)
    return b


def _coin_change_ref(coins, amount):
    inf = amount + 1
    dp = [0] + [inf] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] != inf else -1


def _find_min_ref(nums):
    lo, hi = 0, len(nums) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if nums[mid] > nums[hi]:
            lo = mid + 1
        else:
            hi = mid
    return nums[lo]


def _search_ref(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[lo] <= nums[mid]:
            if nums[lo] <= target < nums[mid]:
                hi = mid - 1
            else:
                lo = mid + 1
        else:
            if nums[mid] < target <= nums[hi]:
                lo = mid + 1
            else:
                hi = mid - 1
    return -1


def _num_islands_ref(grid):
    rows = len(grid)
    if rows == 0:
        return 0
    cols = len(grid[0])
    seen = [[False] * cols for _ in range(rows)]
    count = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == 1 and not seen[r][c]:
                count += 1
                seen[r][c] = True
                stack = [(r, c)]
                while stack:
                    y, x = stack.pop()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < rows and 0 <= nx < cols and grid[ny][nx] == 1 and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((ny, nx))
    return count


def _trap_ref(height):
    i, j = 0, len(height) - 1
    left_max = right_max = total = 0
    while i < j:
        if height[i] < height[j]:
            left_max = max(left_max, height[i])
            total += left_max - height[i]
            i += 1
        else:
            right_max = max(right_max, height[j])
            total += right_max - height[j]
            j -= 1
    return total


# --------------------------------------------------------------------------- other-language references

REFS = {
    "contains-duplicate": {
        "java": """import java.util.*;

class Solution {
    public boolean containsDuplicate(int[] nums) {
        Set<Integer> seen = new HashSet<>();
        for (int x : nums) if (!seen.add(x)) return true;
        return false;
    }
}
""",
        "cpp": """#include <vector>
#include <unordered_set>
using namespace std;

class Solution {
public:
    bool containsDuplicate(vector<int>& nums) {
        unordered_set<int> seen;
        for (int x : nums) if (!seen.insert(x).second) return true;
        return false;
    }
};
""",
        "javascript": """function containsDuplicate(nums) {
  return new Set(nums).size !== nums.length;
}
""",
    },
    "valid-anagram": {
        "java": """class Solution {
    public boolean isAnagram(String s, String t) {
        if (s.length() != t.length()) return false;
        int[] c = new int[26];
        for (int i = 0; i < s.length(); i++) { c[s.charAt(i) - 'a']++; c[t.charAt(i) - 'a']--; }
        for (int v : c) if (v != 0) return false;
        return true;
    }
}
""",
        "cpp": """#include <string>
#include <vector>
using namespace std;

class Solution {
public:
    bool isAnagram(string s, string t) {
        if (s.size() != t.size()) return false;
        vector<int> c(26, 0);
        for (size_t i = 0; i < s.size(); i++) { c[s[i] - 'a']++; c[t[i] - 'a']--; }
        for (int v : c) if (v != 0) return false;
        return true;
    }
};
""",
        "javascript": """function isAnagram(s, t) {
  if (s.length !== t.length) return false;
  const c = new Array(26).fill(0);
  for (let i = 0; i < s.length; i++) { c[s.charCodeAt(i) - 97]++; c[t.charCodeAt(i) - 97]--; }
  return c.every((v) => v === 0);
}
""",
    },
    "valid-palindrome": {
        "java": """class Solution {
    private boolean alnum(char c) {
        return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
    }

    public boolean isPalindrome(String s) {
        int i = 0, j = s.length() - 1;
        while (i < j) {
            while (i < j && !alnum(s.charAt(i))) i++;
            while (i < j && !alnum(s.charAt(j))) j--;
            if (Character.toLowerCase(s.charAt(i)) != Character.toLowerCase(s.charAt(j))) return false;
            i++; j--;
        }
        return true;
    }
}
""",
        "cpp": """#include <string>
#include <cctype>
using namespace std;

class Solution {
public:
    bool isPalindrome(string s) {
        int i = 0, j = (int)s.size() - 1;
        auto alnum = [](char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); };
        while (i < j) {
            while (i < j && !alnum(s[i])) i++;
            while (i < j && !alnum(s[j])) j--;
            if (tolower((unsigned char)s[i]) != tolower((unsigned char)s[j])) return false;
            i++; j--;
        }
        return true;
    }
};
""",
        "javascript": """function isPalindrome(s) {
  const alnum = (c) => (c >= "a" && c <= "z") || (c >= "A" && c <= "Z") || (c >= "0" && c <= "9");
  let i = 0, j = s.length - 1;
  while (i < j) {
    while (i < j && !alnum(s[i])) i++;
    while (i < j && !alnum(s[j])) j--;
    if (s[i].toLowerCase() !== s[j].toLowerCase()) return false;
    i++; j--;
  }
  return true;
}
""",
    },
    "best-time-to-buy-and-sell-stock": {
        "java": """class Solution {
    public int maxProfit(int[] prices) {
        int low = prices[0], best = 0;
        for (int p : prices) {
            low = Math.min(low, p);
            best = Math.max(best, p - low);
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
    int maxProfit(vector<int>& prices) {
        int low = prices[0], best = 0;
        for (int p : prices) {
            low = min(low, p);
            best = max(best, p - low);
        }
        return best;
    }
};
""",
        "javascript": """function maxProfit(prices) {
  let low = prices[0], best = 0;
  for (const p of prices) {
    low = Math.min(low, p);
    best = Math.max(best, p - low);
  }
  return best;
}
""",
    },
    "product-of-array-except-self": {
        "java": """class Solution {
    public int[] productExceptSelf(int[] nums) {
        int n = nums.length;
        int[] out = new int[n];
        int pre = 1;
        for (int i = 0; i < n; i++) { out[i] = pre; pre *= nums[i]; }
        int suf = 1;
        for (int i = n - 1; i >= 0; i--) { out[i] *= suf; suf *= nums[i]; }
        return out;
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    vector<int> productExceptSelf(vector<int>& nums) {
        int n = nums.size();
        vector<int> out(n, 1);
        int pre = 1;
        for (int i = 0; i < n; i++) { out[i] = pre; pre *= nums[i]; }
        int suf = 1;
        for (int i = n - 1; i >= 0; i--) { out[i] *= suf; suf *= nums[i]; }
        return out;
    }
};
""",
        "javascript": """function productExceptSelf(nums) {
  const n = nums.length;
  const out = new Array(n).fill(1);
  let pre = 1;
  for (let i = 0; i < n; i++) { out[i] = pre; pre *= nums[i]; }
  let suf = 1;
  for (let i = n - 1; i >= 0; i--) { out[i] *= suf; suf *= nums[i]; }
  return out;
}
""",
    },
    "longest-consecutive-sequence": {
        "java": """import java.util.*;

class Solution {
    public int longestConsecutive(int[] nums) {
        Set<Integer> s = new HashSet<>();
        for (int x : nums) s.add(x);
        int best = 0;
        for (int x : s) {
            if (!s.contains(x - 1)) {
                int y = x;
                while (s.contains(y + 1)) y++;
                best = Math.max(best, y - x + 1);
            }
        }
        return best;
    }
}
""",
        "cpp": """#include <vector>
#include <unordered_set>
#include <algorithm>
using namespace std;

class Solution {
public:
    int longestConsecutive(vector<int>& nums) {
        unordered_set<int> s(nums.begin(), nums.end());
        int best = 0;
        for (int x : s) {
            if (!s.count(x - 1)) {
                int y = x;
                while (s.count(y + 1)) y++;
                best = max(best, y - x + 1);
            }
        }
        return best;
    }
};
""",
        "javascript": """function longestConsecutive(nums) {
  const s = new Set(nums);
  let best = 0;
  for (const x of s) {
    if (!s.has(x - 1)) {
      let y = x;
      while (s.has(y + 1)) y++;
      best = Math.max(best, y - x + 1);
    }
  }
  return best;
}
""",
    },
    "container-with-most-water": {
        "java": """class Solution {
    public int maxArea(int[] height) {
        int i = 0, j = height.length - 1, best = 0;
        while (i < j) {
            best = Math.max(best, Math.min(height[i], height[j]) * (j - i));
            if (height[i] < height[j]) i++; else j--;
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
    int maxArea(vector<int>& height) {
        int i = 0, j = (int)height.size() - 1, best = 0;
        while (i < j) {
            best = max(best, min(height[i], height[j]) * (j - i));
            if (height[i] < height[j]) i++; else j--;
        }
        return best;
    }
};
""",
        "javascript": """function maxArea(height) {
  let i = 0, j = height.length - 1, best = 0;
  while (i < j) {
    best = Math.max(best, Math.min(height[i], height[j]) * (j - i));
    if (height[i] < height[j]) i++; else j--;
  }
  return best;
}
""",
    },
    "daily-temperatures": {
        "java": """import java.util.*;

class Solution {
    public int[] dailyTemperatures(int[] temperatures) {
        int n = temperatures.length;
        int[] out = new int[n];
        Deque<Integer> st = new ArrayDeque<>();
        for (int i = 0; i < n; i++) {
            while (!st.isEmpty() && temperatures[st.peek()] < temperatures[i]) {
                int j = st.pop();
                out[j] = i - j;
            }
            st.push(i);
        }
        return out;
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    vector<int> dailyTemperatures(vector<int>& temperatures) {
        int n = temperatures.size();
        vector<int> out(n, 0), st;
        for (int i = 0; i < n; i++) {
            while (!st.empty() && temperatures[st.back()] < temperatures[i]) {
                int j = st.back(); st.pop_back();
                out[j] = i - j;
            }
            st.push_back(i);
        }
        return out;
    }
};
""",
        "javascript": """function dailyTemperatures(temperatures) {
  const out = new Array(temperatures.length).fill(0);
  const st = [];
  for (let i = 0; i < temperatures.length; i++) {
    while (st.length && temperatures[st[st.length - 1]] < temperatures[i]) {
      const j = st.pop();
      out[j] = i - j;
    }
    st.push(i);
  }
  return out;
}
""",
    },
    "house-robber": {
        "java": """class Solution {
    public int rob(int[] nums) {
        int a = 0, b = 0;
        for (int x : nums) {
            int c = Math.max(b, a + x);
            a = b;
            b = c;
        }
        return b;
    }
}
""",
        "cpp": """#include <vector>
#include <algorithm>
using namespace std;

class Solution {
public:
    int rob(vector<int>& nums) {
        int a = 0, b = 0;
        for (int x : nums) {
            int c = max(b, a + x);
            a = b;
            b = c;
        }
        return b;
    }
};
""",
        "javascript": """function rob(nums) {
  let a = 0, b = 0;
  for (const x of nums) {
    const c = Math.max(b, a + x);
    a = b;
    b = c;
  }
  return b;
}
""",
    },
    "coin-change": {
        "java": """import java.util.*;

class Solution {
    public int coinChange(int[] coins, int amount) {
        int inf = amount + 1;
        int[] dp = new int[amount + 1];
        Arrays.fill(dp, inf);
        dp[0] = 0;
        for (int a = 1; a <= amount; a++)
            for (int c : coins)
                if (c <= a && dp[a - c] + 1 < dp[a]) dp[a] = dp[a - c] + 1;
        return dp[amount] == inf ? -1 : dp[amount];
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    int coinChange(vector<int>& coins, int amount) {
        int inf = amount + 1;
        vector<int> dp(amount + 1, inf);
        dp[0] = 0;
        for (int a = 1; a <= amount; a++)
            for (int c : coins)
                if (c <= a && dp[a - c] + 1 < dp[a]) dp[a] = dp[a - c] + 1;
        return dp[amount] == inf ? -1 : dp[amount];
    }
};
""",
        "javascript": """function coinChange(coins, amount) {
  const inf = amount + 1;
  const dp = new Array(amount + 1).fill(inf);
  dp[0] = 0;
  for (let a = 1; a <= amount; a++)
    for (const c of coins)
      if (c <= a && dp[a - c] + 1 < dp[a]) dp[a] = dp[a - c] + 1;
  return dp[amount] === inf ? -1 : dp[amount];
}
""",
    },
    "find-minimum-in-rotated-sorted-array": {
        "java": """class Solution {
    public int findMin(int[] nums) {
        int lo = 0, hi = nums.length - 1;
        while (lo < hi) {
            int mid = (lo + hi) / 2;
            if (nums[mid] > nums[hi]) lo = mid + 1; else hi = mid;
        }
        return nums[lo];
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    int findMin(vector<int>& nums) {
        int lo = 0, hi = (int)nums.size() - 1;
        while (lo < hi) {
            int mid = (lo + hi) / 2;
            if (nums[mid] > nums[hi]) lo = mid + 1; else hi = mid;
        }
        return nums[lo];
    }
};
""",
        "javascript": """function findMin(nums) {
  let lo = 0, hi = nums.length - 1;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (nums[mid] > nums[hi]) lo = mid + 1; else hi = mid;
  }
  return nums[lo];
}
""",
    },
    "search-in-rotated-sorted-array": {
        "java": """class Solution {
    public int search(int[] nums, int target) {
        int lo = 0, hi = nums.length - 1;
        while (lo <= hi) {
            int mid = (lo + hi) / 2;
            if (nums[mid] == target) return mid;
            if (nums[lo] <= nums[mid]) {
                if (nums[lo] <= target && target < nums[mid]) hi = mid - 1; else lo = mid + 1;
            } else {
                if (nums[mid] < target && target <= nums[hi]) lo = mid + 1; else hi = mid - 1;
            }
        }
        return -1;
    }
}
""",
        "cpp": """#include <vector>
using namespace std;

class Solution {
public:
    int search(vector<int>& nums, int target) {
        int lo = 0, hi = (int)nums.size() - 1;
        while (lo <= hi) {
            int mid = (lo + hi) / 2;
            if (nums[mid] == target) return mid;
            if (nums[lo] <= nums[mid]) {
                if (nums[lo] <= target && target < nums[mid]) hi = mid - 1; else lo = mid + 1;
            } else {
                if (nums[mid] < target && target <= nums[hi]) lo = mid + 1; else hi = mid - 1;
            }
        }
        return -1;
    }
};
""",
        "javascript": """function search(nums, target) {
  let lo = 0, hi = nums.length - 1;
  while (lo <= hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (nums[mid] === target) return mid;
    if (nums[lo] <= nums[mid]) {
      if (nums[lo] <= target && target < nums[mid]) hi = mid - 1; else lo = mid + 1;
    } else {
      if (nums[mid] < target && target <= nums[hi]) lo = mid + 1; else hi = mid - 1;
    }
  }
  return -1;
}
""",
    },
    "number-of-islands": {
        "java": """import java.util.*;

class Solution {
    public int numIslands(int[][] grid) {
        int rows = grid.length;
        if (rows == 0) return 0;
        int cols = grid[0].length, count = 0;
        boolean[][] seen = new boolean[rows][cols];
        int[] dy = {1, -1, 0, 0}, dx = {0, 0, 1, -1};
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (grid[r][c] != 1 || seen[r][c]) continue;
                count++;
                seen[r][c] = true;
                Deque<int[]> st = new ArrayDeque<>();
                st.push(new int[]{r, c});
                while (!st.isEmpty()) {
                    int[] p = st.pop();
                    for (int k = 0; k < 4; k++) {
                        int ny = p[0] + dy[k], nx = p[1] + dx[k];
                        if (ny >= 0 && ny < rows && nx >= 0 && nx < cols && grid[ny][nx] == 1 && !seen[ny][nx]) {
                            seen[ny][nx] = true;
                            st.push(new int[]{ny, nx});
                        }
                    }
                }
            }
        }
        return count;
    }
}
""",
        "cpp": """#include <vector>
#include <utility>
using namespace std;

class Solution {
public:
    int numIslands(vector<vector<int>>& grid) {
        int rows = grid.size();
        if (rows == 0) return 0;
        int cols = grid[0].size(), count = 0;
        vector<vector<char>> seen(rows, vector<char>(cols, 0));
        int dy[4] = {1, -1, 0, 0}, dx[4] = {0, 0, 1, -1};
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (grid[r][c] != 1 || seen[r][c]) continue;
                count++;
                seen[r][c] = 1;
                vector<pair<int, int>> st;
                st.push_back({r, c});
                while (!st.empty()) {
                    auto p = st.back(); st.pop_back();
                    for (int k = 0; k < 4; k++) {
                        int ny = p.first + dy[k], nx = p.second + dx[k];
                        if (ny >= 0 && ny < rows && nx >= 0 && nx < cols && grid[ny][nx] == 1 && !seen[ny][nx]) {
                            seen[ny][nx] = 1;
                            st.push_back({ny, nx});
                        }
                    }
                }
            }
        }
        return count;
    }
};
""",
        "javascript": """function numIslands(grid) {
  const rows = grid.length;
  if (rows === 0) return 0;
  const cols = grid[0].length;
  const seen = Array.from({ length: rows }, () => new Array(cols).fill(false));
  const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
  let count = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      if (grid[r][c] !== 1 || seen[r][c]) continue;
      count++;
      seen[r][c] = true;
      const st = [[r, c]];
      while (st.length) {
        const [y, x] = st.pop();
        for (const [dy, dx] of dirs) {
          const ny = y + dy, nx = x + dx;
          if (ny >= 0 && ny < rows && nx >= 0 && nx < cols && grid[ny][nx] === 1 && !seen[ny][nx]) {
            seen[ny][nx] = true;
            st.push([ny, nx]);
          }
        }
      }
    }
  }
  return count;
}
""",
    },
    "trapping-rain-water": {
        "java": """class Solution {
    public int trap(int[] height) {
        int i = 0, j = height.length - 1, leftMax = 0, rightMax = 0, total = 0;
        while (i < j) {
            if (height[i] < height[j]) {
                leftMax = Math.max(leftMax, height[i]);
                total += leftMax - height[i];
                i++;
            } else {
                rightMax = Math.max(rightMax, height[j]);
                total += rightMax - height[j];
                j--;
            }
        }
        return total;
    }
}
""",
        "cpp": """#include <vector>
#include <algorithm>
using namespace std;

class Solution {
public:
    int trap(vector<int>& height) {
        int i = 0, j = (int)height.size() - 1, leftMax = 0, rightMax = 0, total = 0;
        while (i < j) {
            if (height[i] < height[j]) {
                leftMax = max(leftMax, height[i]);
                total += leftMax - height[i];
                i++;
            } else {
                rightMax = max(rightMax, height[j]);
                total += rightMax - height[j];
                j--;
            }
        }
        return total;
    }
};
""",
        "javascript": """function trap(height) {
  let i = 0, j = height.length - 1, leftMax = 0, rightMax = 0, total = 0;
  while (i < j) {
    if (height[i] < height[j]) {
      leftMax = Math.max(leftMax, height[i]);
      total += leftMax - height[i];
      i++;
    } else {
      rightMax = Math.max(rightMax, height[j]);
      total += rightMax - height[j];
      j--;
    }
  }
  return total;
}
""",
    },
}


# --------------------------------------------------------------------------- input generators

def _letters(rng, n):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(n))


def _gen_contains_dup(n, rng):
    xs = list(range(n))
    rng.shuffle(xs)
    return [xs]


def _gen_anagram(n, rng):
    s = _letters(rng, n)
    t = list(s)
    rng.shuffle(t)
    return [s, "".join(t)]


def _gen_palindrome(n, rng):
    half = _letters(rng, max(1, n // 2))
    return [half + ", " + half[::-1]]


def _gen_prices(n, rng):
    return [[rng.randint(0, 1000) for _ in range(n)]]


def _gen_product(n, rng):
    xs = [rng.choice([-1, 1]) for _ in range(n)]
    xs[rng.randrange(n)] = 2
    return [xs]


def _gen_consecutive(n, rng):
    return [rng.sample(range(2 * n), n)]


def _gen_heights(n, rng):
    return [[rng.randint(0, 1000) for _ in range(n)]]


def _gen_temps(n, rng):
    return [[rng.randint(30, 100) for _ in range(n)]]


def _gen_rob(n, rng):
    return [[rng.randint(0, 400) for _ in range(n)]]


def _gen_coins(n, rng):
    return [[2, 5, 7, 11], n]


def _rotated(n, rng):
    xs = list(range(0, 2 * n, 2))
    k = rng.randrange(n)
    return xs[k:] + xs[:k]


def _gen_find_min(n, rng):
    return [_rotated(n, rng)]


def _gen_search(n, rng):
    xs = _rotated(n, rng)
    return [xs, rng.choice(xs)]


def _gen_islands(n, rng):
    side = max(2, math.isqrt(n))
    return [[[1 if rng.random() < 0.45 else 0 for _ in range(side)] for _ in range(side)]]


def _gen_trap(n, rng):
    return [[rng.randint(0, 50) for _ in range(n)]]


# --------------------------------------------------------------------------- bank

def build(Problem, TestCase) -> list:
    rng = random.Random(11)
    T = TestCase

    def rotate(xs, k):
        return xs[k:] + xs[:k]

    def checker(side):
        return [[(r + c) % 2 for c in range(side)] for r in range(side)]

    def palin(n):
        half = _letters(rng, n)
        return half + " ,:" + half[::-1]

    s_anagram = _letters(rng, 50000)
    shuffled = list(s_anagram)
    rng.shuffle(shuffled)
    shuffled = "".join(shuffled)
    near = shuffled[:-1] + ("a" if shuffled[-1] != "a" else "b")
    pal_big = palin(30000)
    near_pal = pal_big[:100] + ("a" if pal_big[100] != "a" else "b") + pal_big[101:]
    prod_pm = [rng.choice([-1, 1]) for _ in range(20000)]
    prod_pm[137] = 2
    prod_pm[9001] = 3
    prod_zero = [1] * 20000
    prod_zero[5], prod_zero[17000] = 0, 0
    shuf_range = list(range(30000))
    rng.shuffle(shuf_range)
    rot_big = rotate(list(range(0, 200000, 2)), 31337)

    return [
        Problem(
            id="contains-duplicate", title="Contains duplicate", difficulty="Easy",
            function_name="contains_duplicate", params=[("nums", "int[]")], returns="bool",
            statement=("Given a list of integers `nums`, return `True` if any value appears at least "
                       "twice, and `False` if every value is distinct." + TALK),
            constraints_text="0 ≤ len(nums) ≤ 10^5 · values fit in a 32-bit int",
            reference=_contains_duplicate_ref, references=REFS["contains-duplicate"], compare="exact",
            expected_complexity="O(n)", expected_minutes=8,
            approach_concepts=["set", "hash_map"], generator=_gen_contains_dup,
            hints=[
                "Comparing every pair works but is slow. What could you remember about numbers you've already looked at?",
                "A set answers 'have I seen this value?' in constant time. Walk the list once.",
                "Outline: seen = empty set. For each x: if x is in seen, return True; otherwise add it. Return False at the end.",
                "if x in seen: return True\nseen.add(x)",
            ],
            visible=[T("v1", [[1, 2, 3, 1]], note="duplicate present"),
                     T("v2", [[1, 2, 3, 4]], note="all distinct"),
                     T("v3", [[1, 1, 1, 3, 3, 4, 3, 2, 4, 2]], note="many duplicates")],
            hidden=[T("h1", [[]], note="empty list"),
                    T("h2", [[7]], note="single element"),
                    T("h3", [[-5, 5, -5]], note="negative duplicate"),
                    T("h4", [[0, 0]], note="two zeros")],
            stress=[T("s1", [list(range(30000))], note="30k distinct values"),
                    T("s2", [list(range(30000)) + [0]], note="30k values, duplicate at the very end")],
            adversarial=[T("a1", [[3, 1, 4, 1, 5]], note="duplicates that are not next to each other")],
        ),
        Problem(
            id="valid-anagram", title="Valid anagram", difficulty="Easy",
            function_name="is_anagram", params=[("s", "str"), ("t", "str")], returns="bool",
            statement=("Given two strings `s` and `t` made of lowercase letters, return `True` if `t` can be "
                       "made by rearranging the letters of `s`, using every letter exactly as many times as it "
                       "appears, and `False` otherwise." + TALK),
            constraints_text="0 ≤ len(s), len(t) ≤ 10^5 · lowercase a-z only",
            reference=_is_anagram_ref, references=REFS["valid-anagram"], compare="exact",
            expected_complexity="O(n)", expected_minutes=8,
            approach_concepts=["hash_map"], generator=_gen_anagram,
            hints=[
                "Two strings are anagrams when they contain the same letters the same number of times. What can you count?",
                "Count the letters of `s`, then use up those counts with the letters of `t`. A different length fails at once.",
                "Outline: if the lengths differ, return False. Build counts from s. For each letter in t, decrement; "
                "a count that would go below zero means False.",
                "counts[ch] = counts.get(ch, 0) + 1\nif counts.get(ch, 0) == 0: return False",
            ],
            visible=[T("v1", ["anagram", "nagaram"], note="a valid anagram"),
                     T("v2", ["rat", "car"], note="different letters"),
                     T("v3", ["a", "a"], note="single letter")],
            hidden=[T("h1", ["", ""], note="two empty strings"),
                    T("h2", ["ab", "abc"], note="different lengths"),
                    T("h3", ["aacc", "ccac"], note="repeated letters, counts differ"),
                    T("h4", ["listen", "silent"], note="common example")],
            stress=[T("s1", [s_anagram, shuffled], note="50k letters, a rearrangement"),
                    T("s2", [s_anagram, near], note="50k letters, one letter changed")],
            adversarial=[T("a1", ["aab", "abb"], note="same length and same letter set, different counts")],
        ),
        Problem(
            id="valid-palindrome", title="Valid palindrome", difficulty="Easy",
            function_name="is_palindrome", params=[("s", "str")], returns="bool",
            statement=("A phrase is a palindrome if, after making every letter lowercase and removing everything "
                       "that is not a letter or a digit, it reads the same forwards and backwards.\n\n"
                       "Given a string `s`, return `True` if it is a palindrome and `False` otherwise. "
                       "An empty phrase counts as a palindrome." + TALK),
            constraints_text="0 ≤ len(s) ≤ 10^5 · printable ASCII only",
            reference=_is_palindrome_ref, references=REFS["valid-palindrome"], compare="exact",
            expected_complexity="O(n)", expected_minutes=10,
            approach_concepts=["two_pointers"], generator=_gen_palindrome,
            hints=[
                "Punctuation and spaces are noise. How can you compare the first and last meaningful characters?",
                "Put one pointer at each end. Move each inward past anything that isn't a letter or digit, then compare lowercase versions.",
                "Outline: i = 0, j = len - 1. While i < j: skip non-alphanumerics on both sides; if the lowercase "
                "characters differ return False; move both inward. Return True.",
                "while i < j and not s[i].isalnum(): i += 1\nif s[i].lower() != s[j].lower(): return False",
            ],
            visible=[T("v1", ["A man, a plan, a canal: Panama"], note="classic phrase"),
                     T("v2", ["race a car"], note="not a palindrome"),
                     T("v3", [" "], note="only a space")],
            hidden=[T("h1", [""], note="empty string"),
                    T("h2", ["a."], note="one letter and a symbol"),
                    T("h3", ["No 'x' in Nixon"], note="apostrophes and mixed case"),
                    T("h4", ["ab_a"], note="underscore is not alphanumeric")],
            stress=[T("s1", [pal_big], note="60k characters, a palindrome with punctuation"),
                    T("s2", [near_pal], note="60k characters, one letter off near the start")],
            adversarial=[T("a1", ["0P"], note="a digit and a letter 32 code points apart must not match as a case pair")],
        ),
        Problem(
            id="best-time-to-buy-and-sell-stock", title="Best time to buy and sell stock", difficulty="Easy",
            function_name="max_profit", params=[("prices", "int[]")], returns="int",
            statement=("`prices[i]` is the price of a stock on day `i`. You may buy on one day and sell on a "
                       "later day, once.\n\nReturn the largest profit you can make, or `0` if no profit is possible." + TALK),
            constraints_text="1 ≤ len(prices) ≤ 10^5 · 0 ≤ prices[i] ≤ 10^4",
            reference=_max_profit_ref, references=REFS["best-time-to-buy-and-sell-stock"], compare="exact",
            expected_complexity="O(n)", expected_minutes=10,
            approach_concepts=["linear_scan", "dynamic_programming"], generator=_gen_prices,
            hints=[
                "For each possible selling day, which buying day would be best?",
                "The best day to buy before day i is the cheapest price seen so far. Track it as you go in one pass.",
                "Outline: low = prices[0], best = 0. For each price p: low = min(low, p); best = max(best, p - low).",
                "low = min(low, p)\nbest = max(best, p - low)",
            ],
            visible=[T("v1", [[7, 1, 5, 3, 6, 4]], note="buy low, sell later"),
                     T("v2", [[7, 6, 4, 3, 1]], note="prices only fall"),
                     T("v3", [[2, 4, 1]], note="the low comes after the high")],
            hidden=[T("h1", [[5]], note="single day"),
                    T("h2", [[1, 2]], note="two days"),
                    T("h3", [[3, 3, 3]], note="flat prices"),
                    T("h4", [[2, 1, 2, 1, 0, 1, 2]], note="several dips")],
            stress=[T("s1", [[rng.randint(0, 10000) for _ in range(50000)]], note="50k random prices"),
                    T("s2", [list(range(50000, 0, -1))], note="50k falling prices")],
            adversarial=[T("a1", [[3, 2, 6, 1]], note="the global low comes after the global high")],
        ),
        Problem(
            id="product-of-array-except-self", title="Product of array except self", difficulty="Medium",
            function_name="product_except_self", params=[("nums", "int[]")], returns="int[]",
            statement=("Given a list `nums`, return a list `out` where `out[i]` is the product of every "
                       "element of `nums` except `nums[i]`.\n\nDo not use division, and aim for a single pass "
                       "from each side rather than recomputing the product for every index." + TALK),
            constraints_text="2 ≤ len(nums) ≤ 10^5 · the product of all elements fits in a 32-bit int",
            reference=_product_except_self_ref, references=REFS["product-of-array-except-self"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["linear_scan", "dynamic_programming"], generator=_gen_product,
            hints=[
                "out[i] is everything to the left of i multiplied by everything to the right. Can you build each side separately?",
                "Make one pass left to right storing the running product of what's before each index, then a pass "
                "right to left multiplying in the running product of what's after.",
                "Outline: out = [1] * n. pre = 1: for i from the left, out[i] = pre, then pre *= nums[i]. "
                "suf = 1: for i from the right, out[i] *= suf, then suf *= nums[i].",
                "out[i] = pre; pre *= nums[i]\nout[i] *= suf; suf *= nums[i]",
            ],
            visible=[T("v1", [[1, 2, 3, 4]], note="basic"),
                     T("v2", [[-1, 1, 0, -3, 3]], note="one zero and negatives"),
                     T("v3", [[2, 5]], note="two elements")],
            hidden=[T("h1", [[0, 0]], note="two zeros"),
                    T("h2", [[1, 1, 1, 1]], note="all ones"),
                    T("h3", [[-2, 3, -4]], note="negative result"),
                    T("h4", [[5, 0, 2]], note="zero in the middle")],
            stress=[T("s1", [prod_pm], note="20k values of -1 and 1 with a 2 and a 3"),
                    T("s2", [prod_zero], note="20k ones with two zeros")],
            adversarial=[T("a1", [[1, 0, 3, 0]], note="two zeros: every product is zero, so dividing by the total fails")],
        ),
        Problem(
            id="longest-consecutive-sequence", title="Longest consecutive sequence", difficulty="Medium",
            function_name="longest_consecutive", params=[("nums", "int[]")], returns="int",
            statement=("Given an unsorted list of integers `nums`, return the length of the longest run of "
                       "consecutive values, such as `4, 5, 6, 7`. The run does not need to appear in order in "
                       "the list.\n\nAim for linear time: sorting is a good first idea but not the best one." + TALK),
            constraints_text="0 ≤ len(nums) ≤ 10^5 · |nums[i]| ≤ 10^9 · duplicates allowed",
            reference=_longest_consecutive_ref, references=REFS["longest-consecutive-sequence"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["set", "hash_map"], generator=_gen_consecutive,
            hints=[
                "Order in the list doesn't matter, only which values exist. What lets you ask 'is x+1 present?' instantly?",
                "Put everything in a set. A run can only start at a value whose predecessor x-1 is missing; "
                "count upwards from each start.",
                "Outline: s = set(nums). For x in s: if x-1 is not in s, count y = x, x+1, ... while y+1 is in s; "
                "keep the longest.",
                "if x - 1 not in s:\n    y = x\n    while y + 1 in s: y += 1",
            ],
            visible=[T("v1", [[100, 4, 200, 1, 3, 2]], note="1 to 4"),
                     T("v2", [[0, 3, 7, 2, 5, 8, 4, 6, 0, 1]], note="0 to 8 with a repeat"),
                     T("v3", [[]], note="empty list")],
            hidden=[T("h1", [[5]], note="single value"),
                    T("h2", [[1, 3, 5, 7]], note="no two consecutive"),
                    T("h3", [[-2, -1, 0, 1]], note="crosses zero"),
                    T("h4", [[9, 1, 4, 7, 3, -1, 0, 5, 8, -1, 6]], note="longest run is not the first one")],
            stress=[T("s1", [shuf_range], note="30k shuffled consecutive values"),
                    T("s2", [rng.sample(range(10 ** 9), 30000)], note="30k sparse random values")],
            adversarial=[T("a1", [[1, 2, 2, 3]], note="a repeated value must not break or lengthen the run")],
        ),
        Problem(
            id="container-with-most-water", title="Container with most water", difficulty="Medium",
            function_name="max_area", params=[("height", "int[]")], returns="int",
            statement=("`height[i]` is the height of a vertical wall at position `i`. Pick any two walls: together "
                       "with the floor they hold water up to the shorter wall's height, across the distance "
                       "between them.\n\nReturn the largest amount of water any pair can hold." + TALK),
            constraints_text="0 ≤ len(height) ≤ 10^5 · 0 ≤ height[i] ≤ 10^4",
            reference=_max_area_ref, references=REFS["container-with-most-water"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["two_pointers"], generator=_gen_heights,
            hints=[
                "Checking all pairs is O(n^2). What if you start with the widest pair and shrink the width?",
                "Start with pointers at both ends. The area is limited by the shorter wall, so moving the taller "
                "wall inward can never help. Move the shorter one.",
                "Outline: i = 0, j = n - 1. Each step: best = max(best, min(h[i], h[j]) * (j - i)); "
                "advance the pointer at the shorter wall.",
                "if height[i] < height[j]: i += 1\nelse: j -= 1",
            ],
            visible=[T("v1", [[1, 8, 6, 2, 5, 4, 8, 3, 7]], note="classic"),
                     T("v2", [[1, 1]], note="two walls"),
                     T("v3", [[4, 3, 2, 1, 4]], note="tall walls far apart")],
            hidden=[T("h1", [[]], note="no walls"),
                    T("h2", [[5]], note="one wall"),
                    T("h3", [[0, 0, 0]], note="no height"),
                    T("h4", [[1, 2, 4, 3]], note="best pair is not the widest")],
            stress=[T("s1", [[rng.randint(0, 10000) for _ in range(30000)]], note="30k random heights"),
                    T("s2", [[i % 10000 for i in range(30000)]], note="30k rising ramps")],
            adversarial=[T("a1", [[2, 3, 4, 5, 18, 17, 6]], note="the best pair is two adjacent tall walls")],
        ),
        Problem(
            id="daily-temperatures", title="Daily temperatures", difficulty="Medium",
            function_name="daily_temperatures", params=[("temperatures", "int[]")], returns="int[]",
            statement=("`temperatures[i]` is the temperature on day `i`. For each day, return how many days you "
                       "must wait until a strictly warmer day. If no warmer day ever comes, return `0` for "
                       "that day." + TALK),
            constraints_text="0 ≤ len(temperatures) ≤ 10^5 · 0 ≤ temperatures[i] ≤ 10^5",
            reference=_daily_temperatures_ref, references=REFS["daily-temperatures"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["stack"], generator=_gen_temps,
            hints=[
                "Scanning forward from every day is slow. Which earlier days are still waiting for a warmer one?",
                "Keep a stack of day indexes that haven't found a warmer day yet. A new day resolves every waiting day that is colder than it.",
                "Outline: stack = []. For each day i: while stack and temps[stack top] < temps[i]: pop j, "
                "set answer[j] = i - j. Then push i.",
                "while stack and temps[stack[-1]] < t:\n    j = stack.pop(); out[j] = i - j",
            ],
            visible=[T("v1", [[73, 74, 75, 71, 69, 72, 76, 73]], note="classic"),
                     T("v2", [[30, 40, 50, 60]], note="always warming"),
                     T("v3", [[30, 60, 90]], note="steady climb")],
            hidden=[T("h1", [[]], note="no days"),
                    T("h2", [[50]], note="one day"),
                    T("h3", [[90, 80, 70]], note="always cooling"),
                    T("h4", [[55, 38, 53, 81, 61, 93, 97, 32, 43, 78]], note="mixed")],
            stress=[T("s1", [[rng.randint(30, 100) for _ in range(30000)]], note="30k random temperatures"),
                    T("s2", [list(range(100000, 70000, -1))], note="30k falling temperatures: nothing is warmer")],
            adversarial=[T("a1", [[70, 70, 70]], note="equal temperatures are not warmer")],
        ),
        Problem(
            id="house-robber", title="House robber", difficulty="Medium",
            function_name="rob", params=[("nums", "int[]")], returns="int",
            statement=("`nums[i]` is the money in house `i` along a street. If you rob two neighbouring houses "
                       "the alarm goes off, so you can never rob two houses next to each other.\n\n"
                       "Return the most money you can take." + TALK),
            constraints_text="0 ≤ len(nums) ≤ 10^5 · 0 ≤ nums[i] ≤ 400",
            reference=_rob_ref, references=REFS["house-robber"], compare="exact",
            expected_complexity="O(n)", expected_minutes=20,
            approach_concepts=["dynamic_programming"], generator=_gen_rob,
            hints=[
                "At each house you either rob it or skip it. What do you need to know about the earlier houses to decide?",
                "Let best(i) be the most you can take from the first i houses. Then best(i) = max(best(i-1), best(i-2) + nums[i]). "
                "Only the last two values are needed.",
                "Outline: a = 0, b = 0. For each x: a, b = b, max(b, a + x). Return b.",
                "a, b = b, max(b, a + x)",
            ],
            visible=[T("v1", [[1, 2, 3, 1]], note="rob the first and third"),
                     T("v2", [[2, 7, 9, 3, 1]], note="rob 2, 9 and 1"),
                     T("v3", [[5]], note="single house")],
            hidden=[T("h1", [[]], note="no houses"),
                    T("h2", [[3, 10]], note="two houses"),
                    T("h3", [[0, 0, 0]], note="empty houses"),
                    T("h4", [[10, 1, 1, 10, 1, 1, 10]], note="skip two in a row")],
            stress=[T("s1", [[rng.randint(0, 400) for _ in range(30000)]], note="30k random values"),
                    T("s2", [[400] * 30000], note="30k equal values")],
            adversarial=[T("a1", [[2, 1, 1, 2]], note="taking every other house gives 3; the best is the two ends, 4")],
        ),
        Problem(
            id="coin-change", title="Coin change", difficulty="Medium",
            function_name="coin_change", params=[("coins", "int[]"), ("amount", "int")], returns="int",
            statement=("`coins` lists coin values, and you have an unlimited supply of each. Return the fewest "
                       "coins that add up to exactly `amount`, or `-1` if it can't be done.\n\n"
                       "An `amount` of `0` needs `0` coins." + TALK),
            constraints_text="1 ≤ len(coins) ≤ 12 · 1 ≤ coins[i] ≤ 10^4 · 0 ≤ amount ≤ 10^4",
            reference=_coin_change_ref, references=REFS["coin-change"], compare="exact",
            expected_complexity="O(n)", expected_minutes=25,
            approach_concepts=["dynamic_programming"], generator=_gen_coins,
            hints=[
                "Taking the largest coin first doesn't always work. What small sub-problems does the answer depend on?",
                "Let fewest(a) be the answer for amount a. Then fewest(a) = 1 + min of fewest(a - c) over the coins c that fit. "
                "Build the table from 0 upwards.",
                "Outline: dp[0] = 0 and every other entry starts at infinity. For a in 1..amount, for each coin c <= a: "
                "dp[a] = min(dp[a], dp[a - c] + 1). Return -1 if dp[amount] is still infinity.",
                "dp[a] = min(dp[a], dp[a - c] + 1)",
            ],
            visible=[T("v1", [[1, 2, 5], 11], note="5 + 5 + 1"),
                     T("v2", [[2], 3], note="impossible"),
                     T("v3", [[1], 0], note="zero amount")],
            hidden=[T("h1", [[5], 10], note="one coin repeated"),
                    T("h2", [[2, 5, 10, 1], 27], note="mixed coins"),
                    T("h3", [[3, 7], 5], note="no combination"),
                    T("h4", [[186, 419, 83, 408], 6249], note="large coins")],
            stress=[T("s1", [[1, 5, 10, 25, 50], 9999], note="amount 9999"),
                    T("s2", [[7, 13, 29, 101], 9973], note="amount 9973 with awkward coins")],
            adversarial=[T("a1", [[1, 3, 4], 6], note="greedy gives 4+1+1 (3 coins); the best is 3+3 (2 coins)")],
        ),
        Problem(
            id="find-minimum-in-rotated-sorted-array", title="Find minimum in rotated sorted array",
            difficulty="Medium", function_name="find_min", params=[("nums", "int[]")], returns="int",
            statement=("A list of distinct integers was sorted ascending and then rotated, so that something like "
                       "`[0, 1, 2, 4, 5, 6, 7]` became `[4, 5, 6, 7, 0, 1, 2]`.\n\n"
                       "Given the rotated list, return its smallest value. It should take far fewer steps than "
                       "looking at every element." + TALK),
            constraints_text="1 ≤ len(nums) ≤ 10^5 · distinct values · rotated at any point, including not at all",
            reference=_find_min_ref, references=REFS["find-minimum-in-rotated-sorted-array"], compare="exact",
            expected_complexity="O(log n)", expected_minutes=20,
            approach_concepts=["binary_search"], generator=_gen_find_min,
            hints=[
                "The smallest value sits where the order 'breaks'. How can the middle element tell you which half holds the break?",
                "Compare the middle with the last element. If mid is larger, the break (and the minimum) is to the right; "
                "otherwise it is at mid or to the left.",
                "Outline: lo = 0, hi = n - 1. While lo < hi: mid = (lo + hi) // 2; if nums[mid] > nums[hi]: lo = mid + 1, "
                "else hi = mid. Return nums[lo].",
                "if nums[mid] > nums[hi]: lo = mid + 1\nelse: hi = mid",
            ],
            visible=[T("v1", [[3, 4, 5, 1, 2]], note="rotated"),
                     T("v2", [[4, 5, 6, 7, 0, 1, 2]], note="rotated at the middle"),
                     T("v3", [[11, 13, 15, 17]], note="not rotated")],
            hidden=[T("h1", [[1]], note="single element"),
                    T("h2", [[2, 1]], note="two elements, rotated"),
                    T("h3", [[1, 2]], note="two elements, not rotated"),
                    T("h4", [[6, 7, 8, 9, 10, 1, 2, 3, 4, 5]], note="even length")],
            stress=[T("s1", [rot_big], note="100k values rotated by 31337"),
                    T("s2", [list(range(100000))], note="100k values, not rotated")],
            adversarial=[T("a1", [[5, 1, 2, 3, 4]], note="the minimum is at index 1")],
        ),
        Problem(
            id="search-in-rotated-sorted-array", title="Search in rotated sorted array", difficulty="Medium",
            function_name="search", params=[("nums", "int[]"), ("target", "int")], returns="int",
            statement=("A list of distinct integers was sorted ascending and then rotated at some unknown point, "
                       "like `[4, 5, 6, 7, 0, 1, 2]`.\n\n"
                       "Return the index of `target` in the rotated list, or `-1` if it is missing. "
                       "Do better than a scan of the whole list." + TALK),
            constraints_text="0 ≤ len(nums) ≤ 10^5 · distinct values · rotated at any point, including not at all",
            reference=_search_ref, references=REFS["search-in-rotated-sorted-array"], compare="exact",
            expected_complexity="O(log n)", expected_minutes=25,
            approach_concepts=["binary_search"], generator=_gen_search,
            hints=[
                "Plain binary search breaks because the whole list isn't sorted. But is one half always sorted?",
                "At the middle, at least one side is sorted. Work out which, check whether the target lies inside that sorted side, "
                "and keep that half or the other.",
                "Outline: while lo <= hi: mid; return mid if it matches. If nums[lo] <= nums[mid] the left half is sorted: "
                "if nums[lo] <= target < nums[mid] go left, else go right. Otherwise the right half is sorted: mirror it.",
                "if nums[lo] <= nums[mid]:\n    if nums[lo] <= target < nums[mid]: hi = mid - 1\n    else: lo = mid + 1",
            ],
            visible=[T("v1", [[4, 5, 6, 7, 0, 1, 2], 0], note="target in the right part"),
                     T("v2", [[4, 5, 6, 7, 0, 1, 2], 3], note="target missing"),
                     T("v3", [[1], 0], note="single element, missing")],
            hidden=[T("h1", [[], 5], note="empty list"),
                    T("h2", [[3, 1], 1], note="two elements"),
                    T("h3", [[1, 2, 3, 4, 5], 4], note="not rotated"),
                    T("h4", [[6, 7, 8, 1, 2, 3, 4, 5], 8], note="target at the end of the left run")],
            stress=[T("s1", [rot_big, rot_big[31000]], note="100k values, target present"),
                    T("s2", [rot_big, 7], note="100k values, target missing (all even)")],
            adversarial=[T("a1", [[5, 1, 3], 5], note="target at index 0 of a rotated list")],
        ),
        Problem(
            id="number-of-islands", title="Number of islands", difficulty="Medium",
            function_name="num_islands", params=[("grid", "int[][]")], returns="int",
            statement=("`grid` is a rectangle of `0` (water) and `1` (land). An island is a group of land cells "
                       "joined up, down, left or right (not diagonally).\n\n"
                       "Return the number of islands." + TALK),
            constraints_text="0 ≤ rows, cols ≤ 300 · every cell is 0 or 1 · the grid is rectangular",
            reference=_num_islands_ref, references=REFS["number-of-islands"], compare="exact",
            expected_complexity="O(n)", expected_minutes=25,
            approach_concepts=["queue", "stack", "recursion"], generator=_gen_islands,
            hints=[
                "Once you find a land cell, the whole island attached to it can be counted as one. How do you visit all of it?",
                "Scan the grid. At each unvisited land cell, add one to the count and walk out to every connected land cell, "
                "marking each as visited so you never count it twice.",
                "Outline: seen grid. For every cell that is land and not seen: count += 1, then run a BFS or DFS from it "
                "marking land neighbours (4 directions) as seen. Return count.",
                "if grid[ny][nx] == 1 and not seen[ny][nx]:\n    seen[ny][nx] = True; stack.append((ny, nx))",
            ],
            visible=[T("v1", [[[1, 1, 1, 1, 0], [1, 1, 0, 1, 0], [1, 1, 0, 0, 0], [0, 0, 0, 0, 0]]], note="one island"),
                     T("v2", [[[1, 1, 0, 0, 0], [1, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 1]]], note="three islands"),
                     T("v3", [[[0, 0], [0, 0]]], note="only water")],
            hidden=[T("h1", [[]], note="empty grid"),
                    T("h2", [[[1]]], note="a single land cell"),
                    T("h3", [[[1, 0, 1, 0, 1]]], note="one row"),
                    T("h4", [[[1, 1, 1], [0, 1, 0], [1, 1, 1]]], note="an H-shaped island")],
            stress=[T("s1", [[[1 if rng.random() < 0.45 else 0 for _ in range(150)] for _ in range(150)]],
                      note="150 x 150 random land"),
                    T("s2", [checker(120)], note="120 x 120 checkerboard: thousands of single-cell islands")],
            adversarial=[T("a1", [[[1, 0], [0, 1]]], note="diagonal cells are separate islands")],
        ),
        Problem(
            id="trapping-rain-water", title="Trapping rain water", difficulty="Hard",
            function_name="trap", params=[("height", "int[]")], returns="int",
            statement=("`height[i]` is the height of a bar of width 1. After it rains, water collects in the "
                       "gaps between bars.\n\nReturn how many units of water are trapped in total." + TALK),
            constraints_text="0 ≤ len(height) ≤ 10^5 · 0 ≤ height[i] ≤ 10^4 · the total fits in a 32-bit int",
            reference=_trap_ref, references=REFS["trapping-rain-water"], compare="exact",
            expected_complexity="O(n)", expected_minutes=30,
            approach_concepts=["two_pointers", "dynamic_programming"], generator=_gen_trap,
            hints=[
                "Look at one bar. How much water can sit directly above it, and what decides that?",
                "The water above a bar is min(tallest bar to its left, tallest bar to its right) minus its own height. "
                "Compute both maxima up front, or keep them as you sweep.",
                "Outline: two pointers i and j at the ends, with leftMax and rightMax. Move the pointer at the lower bar: "
                "update its max, add max - height, and step inward.",
                "if height[i] < height[j]:\n    left_max = max(left_max, height[i]); total += left_max - height[i]",
            ],
            visible=[T("v1", [[0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]], note="classic"),
                     T("v2", [[4, 2, 0, 3, 2, 5]], note="a deep bowl"),
                     T("v3", [[1, 2, 3]], note="rising: nothing is trapped")],
            hidden=[T("h1", [[]], note="no bars"),
                    T("h2", [[3]], note="one bar"),
                    T("h3", [[3, 0, 3]], note="one gap"),
                    T("h4", [[2, 0, 2, 0, 2]], note="two gaps")],
            stress=[T("s1", [[rng.randint(0, 1000) for _ in range(30000)]], note="30k random bars"),
                    T("s2", [list(range(10000, 0, -1)) + list(range(10000))], note="a 20k-wide valley")],
            adversarial=[T("a1", [[5, 4, 1, 2]], note="the right wall is lower than the left: it sets the water level")],
        ),
    ]
