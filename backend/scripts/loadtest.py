"""Judge latency and load (FR-7.13, AC-7.3, §11, §12 load test).

  python scripts/loadtest.py                    sequential: p50/p99 of a typical run per language
  python scripts/loadtest.py --concurrent 50    burst: N runs at once through the queue

A "typical run" is the reference solution against the 3 visible tests; the hidden suite is
all tests. Times are end to end through the sandbox runner (queue + container + program).
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.languages import EXECUTED                      # noqa: E402
from app.problems import PROBLEMS                       # noqa: E402
from app.sandbox import can_execute, execute, pool, runner_name   # noqa: E402


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


async def one(p, lang, tests) -> tuple[float, bool]:
    t = time.perf_counter()
    ex = await execute(p.reference_source(lang), p.function_name, tests, language=lang, problem=p)
    ok = ex.compiled and not ex.unavailable and all(r.status == "ok" for r in ex.tests.values())
    return time.perf_counter() - t, ok


async def main(args) -> None:
    pool().start()
    await asyncio.sleep(args.warm)
    print(f"runner={runner_name()} warm={pool().ready.qsize()} containers")
    problems = list(PROBLEMS.values())
    if args.concurrent:
        jobs = [one(problems[i % len(problems)], args.lang, problems[i % len(problems)].visible) for i in range(args.concurrent)]
        t = time.perf_counter()
        res = await asyncio.gather(*jobs)
        times = [r[0] for r in res]
        print(f"{args.concurrent} concurrent {args.lang} runs in {time.perf_counter() - t:.1f}s: "
              f"p50 {pct(times, 50):.2f}s p99 {pct(times, 99):.2f}s max {max(times):.2f}s failures {sum(not r[1] for r in res)}")
    else:
        for lang in [l for l in EXECUTED if can_execute(l)]:
            for label, pick in (("typical (3 visible)", lambda p: p.visible), ("hidden suite", lambda p: p.all_tests())):
                times, bad = [], 0
                for i in range(args.n):
                    p = problems[i % len(problems)]
                    dt, ok = await one(p, lang, pick(p))
                    times.append(dt)
                    bad += not ok
                    await asyncio.sleep(args.gap)
                print(f"{lang:10} {label:20} n={len(times)} p50 {pct(times, 50):.2f}s p99 {pct(times, 99):.2f}s failures {bad}")
    await pool().drain()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--gap", type=float, default=1.5, help="seconds between sequential runs (a student's think time)")
    ap.add_argument("--concurrent", type=int, default=0)
    ap.add_argument("--lang", default="python")
    ap.add_argument("--warm", type=float, default=25)
    asyncio.run(main(ap.parse_args()))
