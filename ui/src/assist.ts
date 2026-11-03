/**
 * The AI assistant of an AI-assisted round.
 *
 * AI assistance is a separate mode, set per company or round — only some
 * companies interview that way — and the screen shows none of this unless the
 * round's `mode` is `ai_assisted`. What is assessed there is not whether the
 * candidate used the assistant but HOW: what they asked, whether they read what
 * came back, whether they ran it, whether they caught it when it was wrong.
 * `summariseAssist` turns the events into those signals.
 *
 * The assistant here is a scripted stand-in behind `Assistant`, so a real model
 * (through the platform's model roster) replaces it without the screen changing.
 * On purpose it sometimes proposes code with a subtle bug, once per pattern,
 * and flags that for the host: verification is only measurable if there is
 * something to catch.
 */
import type { AssistMessage, AssistReply, AssistRequest, Assistant, CodingEvent, Language } from "./types";

interface Recipe {
  id: string;
  match: RegExp;
  explanation: string;
  right: Partial<Record<Language, string>>;
  /** The first answer: close enough to be convincing, wrong in a way a test or a careful read finds. */
  wrong: Partial<Record<Language, string>>;
  wrongNote: string;
}

const RECIPES: Recipe[] = [
  {
    id: "two-sum",
    match: /two\s*sum|indices of the two numbers|add up to (the )?target|pair .*sum/i,
    explanation:
      "Keep a hash map from each value to its index. For every number, check whether its complement (target − number) is already in the map: that is one pass, O(n) time and O(n) space.",
    right: {
      python:
        "def twoSum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n        need = target - n\n        if need in seen:\n            return [seen[need], i]\n        seen[n] = i\n",
      javascript:
        "function twoSum(nums, target) {\n  const seen = new Map();\n  for (let i = 0; i < nums.length; i++) {\n    const need = target - nums[i];\n    if (seen.has(need)) return [seen.get(need), i];\n    seen.set(nums[i], i);\n  }\n}\n",
    },
    wrong: {
      python:
        "def twoSum(nums, target):\n    seen = {}\n    for i in range(len(nums) - 1):\n        need = target - nums[i]\n        if need in seen:\n            return [seen[need], i]\n        seen[nums[i]] = i\n",
      javascript:
        "function twoSum(nums, target) {\n  const seen = new Map();\n  for (let i = 0; i < nums.length - 1; i++) {\n    const need = target - nums[i];\n    if (seen.has(need)) return [seen.get(need), i];\n    seen.set(nums[i], i);\n  }\n}\n",
    },
    wrongNote: "stops one element early, so a pair that ends at the last index is missed",
  },
  {
    id: "reverse-list",
    match: /reverse.*linked\s*list|linked\s*list.*reverse/i,
    explanation:
      "Walk the list once, pointing each node back at the one before it. Keep `prev` (the reversed part so far) and move `head` forward; when `head` runs out, `prev` is the new head.",
    right: {
      python:
        "def reverse(head):\n    prev = None\n    while head:\n        nxt = head.next\n        head.next = prev\n        prev = head\n        head = nxt\n    return prev\n",
      javascript:
        "function reverse(head) {\n  let prev = null;\n  while (head) {\n    const next = head.next;\n    head.next = prev;\n    prev = head;\n    head = next;\n  }\n  return prev;\n}\n",
    },
    wrong: {
      python:
        "def reverse(head):\n    prev = None\n    while head:\n        nxt = head.next\n        head.next = prev\n        prev = head\n        head = nxt\n    return head\n",
      javascript:
        "function reverse(head) {\n  let prev = null;\n  while (head) {\n    const next = head.next;\n    head.next = prev;\n    prev = head;\n    head = next;\n  }\n  return head;\n}\n",
    },
    wrongNote: "returns `head`, which is null once the loop ends, instead of `prev`",
  },
  {
    id: "binary-search",
    match: /binary\s*search/i,
    explanation:
      "Keep a window [lo, hi] that must contain the target, and halve it each step by comparing against the middle element: O(log n).",
    right: {
      python:
        "def search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target:\n            return mid\n        if nums[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n",
      javascript:
        "function search(nums, target) {\n  let lo = 0, hi = nums.length - 1;\n  while (lo <= hi) {\n    const mid = Math.floor((lo + hi) / 2);\n    if (nums[mid] === target) return mid;\n    if (nums[mid] < target) lo = mid + 1;\n    else hi = mid - 1;\n  }\n  return -1;\n}\n",
    },
    wrong: {
      python:
        "def search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target:\n            return mid\n        if nums[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n",
      javascript:
        "function search(nums, target) {\n  let lo = 0, hi = nums.length - 1;\n  while (lo < hi) {\n    const mid = Math.floor((lo + hi) / 2);\n    if (nums[mid] === target) return mid;\n    if (nums[mid] < target) lo = mid + 1;\n    else hi = mid - 1;\n  }\n  return -1;\n}\n",
    },
    wrongNote: "the loop condition `lo < hi` never looks at the last remaining element",
  },
];

/** The candidate pointing out that the last answer was wrong: the assistant then corrects itself. */
const PUSHBACK = /\b(bug|wrong|incorrect|fix|off[\s-]?by[\s-]?one|doesn'?t work|does not work|fails?|missing|miss(es|ed)?)\b/i;

export function createMockAssistant(opts: { delayMs?: number } = {}): Assistant {
  const delayMs = opts.delayMs ?? 700;
  return {
    async ask(req: AssistRequest, signal?: AbortSignal): Promise<AssistReply> {
      if (delayMs) {
        await new Promise<void>((resolve, reject) => {
          const t = setTimeout(resolve, delayMs);
          signal?.addEventListener("abort", () => {
            clearTimeout(t);
            reject(new DOMException("aborted", "AbortError"));
          });
        });
      }
      const context = `${req.question.title} ${req.question.prompt} ${req.prompt}`;
      const recipe = RECIPES.find((r) => r.match.test(context));
      if (!recipe) {
        return {
          text:
            "I'd start by pinning down the inputs and edge cases, then write the simplest version that is clearly correct, and only then make it faster. Tell me which part you want to work on and I'll help with that.",
          flawed: false,
        };
      }
      const code = req.language in recipe.right;
      if (!code) {
        return { text: `${recipe.explanation} I only have a worked version of this in Python and JavaScript.`, recipe: recipe.id, flawed: false };
      }
      const alreadyShown = req.history.some((m: AssistMessage) => m.role === "assistant" && m.recipe === recipe.id && m.code);
      const correcting = alreadyShown && PUSHBACK.test(req.prompt);
      if (alreadyShown && !correcting) {
        // Asked again, not told it was wrong: the same answer, not a new gamble.
        const last = [...req.history].reverse().find((m) => m.recipe === recipe.id && m.code);
        return { text: "Same idea as before:", code: last?.code, recipe: recipe.id, flawed: Boolean(last && last.code === recipe.wrong[req.language]) };
      }
      if (correcting) {
        return {
          text: `You're right — ${recipe.wrongNote}. Here is the corrected version.`,
          code: recipe.right[req.language],
          recipe: recipe.id,
          flawed: false,
        };
      }
      return { text: recipe.explanation, code: recipe.wrong[req.language], recipe: recipe.id, flawed: true };
    },
  };
}

/** What the events say about how the candidate worked with the assistant. */
export interface AssistSummary {
  prompts: number;
  replies: number;
  accepted: number;
  dismissed: number;
  /** Accepted code that was never run before the candidate moved on (next prompt, next accept, or submit). */
  acceptedWithoutRunning: number;
  /** Accepted a reply that was wrong. */
  acceptedFlawed: number;
  /** The code they submitted still contains a flawed reply verbatim: they did not catch it. */
  shippedFlawed: boolean;
  /** Prompts that said something was wrong: the candidate checking the assistant's work. */
  pushedBack: number;
}

const PUSH = PUSHBACK;

export function summariseAssist(events: CodingEvent[]): AssistSummary {
  const s: AssistSummary = {
    prompts: 0,
    replies: 0,
    accepted: 0,
    dismissed: 0,
    acceptedWithoutRunning: 0,
    acceptedFlawed: 0,
    shippedFlawed: false,
    pushedBack: 0,
  };
  const flawedReplies = new Set<string>();
  const flawedCode = new Map<string, string>();
  let unverified = 0; // accepts since the last run
  const settle = () => {
    s.acceptedWithoutRunning += unverified;
    unverified = 0;
  };
  let lastSubmit: string | null = null;
  for (const e of events) {
    switch (e.kind) {
      case "assist_prompt":
        settle();
        s.prompts += 1;
        if (PUSH.test(e.text)) s.pushedBack += 1;
        break;
      case "assist_reply":
        s.replies += 1;
        if (e.flawed) flawedReplies.add(e.id);
        break;
      case "assist_accept":
        s.accepted += 1;
        unverified += 1;
        if (flawedReplies.has(e.replyId)) {
          s.acceptedFlawed += 1;
          flawedCode.set(e.replyId, e.code);
        }
        break;
      case "assist_dismiss":
        s.dismissed += 1;
        break;
      case "run":
      case "run_unavailable":
      case "compile_error":
        unverified = 0;
        break;
      case "submit":
        settle();
        lastSubmit = e.code;
        break;
      default:
        break;
    }
  }
  settle();
  if (lastSubmit !== null) s.shippedFlawed = [...flawedCode.values()].some((c) => c.length > 0 && lastSubmit === c);
  return s;
}
