"""Calibrate per-problem time limits from the reference solutions (FR-7.4, §6.2, open decision 4).

For every problem and every stress test:
  base_ms         = 3 x median(C++ reference time over 5 runs)
  multiplier[L]   = max over stress tests of (median L time / median C++ time), at least 0.5
                    (the max, not the median, so every stress test gets >= 3x its own reference time:
                    a JIT-cold first call in Java can be 50x a C++ call that takes 0.2 ms)
The judge then uses limit = max(floor[L], base_ms x multiplier[L]).

Writes backend/app/calibration.json. Run from backend/:  python scripts/calibrate.py
"""
from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.languages import EXECUTED                       # noqa: E402
from app.problems import CALIBRATION_FILE, PROBLEMS      # noqa: E402
from app.sandbox import can_execute, execute, pool       # noqa: E402

RUNS = 5


async def measure(p, lang: str) -> dict[str, float]:
    times: dict[str, list[float]] = {t.id: [] for t in p.stress}
    for _ in range(RUNS):
        ex = await execute(p.reference_source(lang), p.function_name, p.stress, language=lang, problem=p)
        for t in p.stress:
            r = ex.tests.get(t.id)
            if r and r.status == "ok":
                times[t.id].append(r.time_ms)
    return {k: statistics.median(v) for k, v in times.items() if v}


async def main() -> None:
    pool().start()
    await asyncio.sleep(5)
    out = {}
    for p in PROBLEMS.values():
        med = {lang: await measure(p, lang) for lang in EXECUTED if can_execute(lang)}
        ref = med.get("cpp") or {}
        if not ref:
            print(f"{p.id}: no C++ runner, skipped")
            continue
        base = {tid: round(3 * max(ms, 0.05), 3) for tid, ms in ref.items()}
        mult = {}
        for lang, m in med.items():
            ratios = [m[t] / ref[t] for t in ref if t in m and ref[t] > 0]
            if ratios:
                mult[lang] = round(max(0.5, max(ratios)), 2)
        out[p.id] = {"base_ms": base, "multipliers": mult, "medians_ms": med, "runs": RUNS,
                     "calibrated_at": time.strftime("%Y-%m-%d")}
        print(f"{p.id:26} base={base} mult={mult}")
    CALIBRATION_FILE.write_text(json.dumps(out, indent=2) + "\n")
    print("wrote", CALIBRATION_FILE)
    await pool().drain()


if __name__ == "__main__":
    asyncio.run(main())
