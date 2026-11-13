/**
 * Sample question for the standalone page and for development of the embed.
 * The real source is M05 (Question Intelligence); this file goes away once the
 * backend serves a `CodingRequest`.
 */
import type { CodingQuestion, CodingRequest } from "./types";

export const TWO_SUM: CodingQuestion = {
  id: "demo-two-sum",
  title: "Two Sum",
  prompt:
    "Given a list of integers and a target, return the indices of the two numbers that add up to the target. Exactly one pair exists, and you may not use the same element twice.",
  constraints: ["2 ≤ n ≤ 10⁵", "−10⁹ ≤ nums[i], target ≤ 10⁹", "Aim for better than O(n²)"],
  examples: [
    { input: "nums = [2, 7, 11, 15], target = 9", output: "[0, 1]" },
    { input: "nums = [3, 2, 4], target = 6", output: "[1, 2]" },
  ],
  entry: "twoSum",
  starters: {
    python: "def twoSum(nums, target):\n    # return the two indices as a list\n    pass\n",
    javascript: "function twoSum(nums, target) {\n  // return the two indices as an array\n}\n",
    java: "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        // return the two indices\n        return new int[0];\n    }\n}\n",
    cpp: "#include <vector>\nstd::vector<int> twoSum(std::vector<int>& nums, int target) {\n    // return the two indices\n    return {};\n}\n",
  },
  tests: [
    { id: "v1", name: "Sample 1", input: "[[2,7,11,15],9]", expected: "[0,1]", visible: true },
    { id: "v2", name: "Sample 2", input: "[[3,2,4],6]", expected: "[1,2]", visible: true },
    { id: "v3", name: "Duplicates", input: "[[3,3],6]", expected: "[0,1]", visible: true },
    { id: "h1", name: "Negatives", input: "[[-1,-2,-3,-4,-5],-8]", expected: "[2,4]", visible: false },
    { id: "h2", name: "Zero target", input: "[[0,4,3,0],0]", expected: "[0,3]", visible: false },
    { id: "h3", name: "Large values", input: "[[1000000000,-1000000000,5],0]", expected: "[0,1]", visible: false },
    { id: "h4", name: "Adversarial: pair at the end", input: "[[1,1,1,1,1,1,1,1,4,6],10]", expected: "[8,9]", visible: false },
  ],
};

export const standaloneRequest: CodingRequest = {
  question: TWO_SUM,
  language: "javascript",
  origin: "standalone",
  timeBudgetSec: 12 * 60,
};
