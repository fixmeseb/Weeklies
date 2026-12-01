#!/usr/bin/env python3
"""Measure the symbolic planner's cost per request, and that it enforces the budget.

Project 3 replaced a local LLM, which chose meals by generating text, with a local
search over the menu. The claim this instrument checks has two halves:

  Correctness. Given a budget, the planner respects it. Five dinners fit a $60 cap;
  the same request at $1 is refused rather than answered over budget. A generator
  cannot be held to a cap it is only asked about in a prompt.

  Cost. That answer costs milliseconds of a single core, because local search loads
  no model and generates no tokens. Both elapsed and CPU time are reported, over
  repeated runs against the same seeded menu, so the number is a median rather than
  one lucky request.

    python scripts/eval_m0_project3.py
    python scripts/eval_m0_project3.py --runs 35 --max-median-ms 150 --max-cpu-ms 150
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from proj2 import seed  # noqa: E402
from proj2.meal_budget import BudgetExceededError, plan_entries  # noqa: E402
from proj2.menu_generation import MenuGenerator  # noqa: E402

MONDAY = "2026-11-23"
DINNER = [3]
DAYS = 5


def plan_once(path: str, cap_cents: int) -> tuple:
    """Plan DAYS dinners under a cap. Returns (menu, elapsed seconds, CPU seconds)."""
    # A fresh generator per run, as a web request gets: no cache carried between runs.
    generator = MenuGenerator(database_path=path)
    started, cpu_started = time.perf_counter(), time.process_time()
    menu = generator.update_menu("", "", "", MONDAY, DINNER, DAYS, weekly_cap_cents=cap_cents)
    return menu, time.perf_counter() - started, time.process_time() - cpu_started


def report(label: str, samples: list, unit: str = "ms") -> float:
    """Print the spread and return the median, in milliseconds."""
    values = sorted(value * 1000 for value in samples)
    median = statistics.median(values)
    print(
        f"  {label:<18} median {median:7.1f} {unit}"
        f"   min {values[0]:7.1f}   max {values[-1]:7.1f}"
    )
    return median


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=35, help="timed runs to take the median of")
    parser.add_argument("--cap", type=int, default=6000, help="the affordable cap, in cents")
    parser.add_argument("--refuse-cap", type=int, default=100, help="the impossible cap, in cents")
    parser.add_argument(
        "--max-median-ms",
        type=float,
        default=None,
        help="exit non-zero if the median elapsed time exceeds this",
    )
    parser.add_argument(
        "--max-cpu-ms",
        type=float,
        default=None,
        help="exit non-zero if the median CPU time exceeds this",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "m0.db")
        seed.seed_database(path)

        print(f"\n  {DAYS} dinners, seeded menu, {args.runs} runs.\n")

        # Half one: the budget is a constraint, not a suggestion.
        menu, _, _ = plan_once(path, args.cap)
        planned = list(plan_entries(menu))
        affordable = len(planned) == DAYS
        print(
            f"  ${args.cap / 100:.0f} cap: {len(planned)} of {DAYS} dinners planned"
            f" — {'PASS' if affordable else 'FAIL'}"
        )

        try:
            plan_once(path, args.refuse_cap)
            refused = False
            detail = "planned anyway"
        except BudgetExceededError as error:
            refused = True
            detail = str(error).split(".")[0]
        print(f"  ${args.refuse_cap / 100:.0f} cap: {detail} — {'PASS' if refused else 'FAIL'}\n")

        # Half two: what that answer costs.
        elapsed, cpu = [], []
        for _ in range(args.runs):
            _, seconds, cpu_seconds = plan_once(path, args.cap)
            elapsed.append(seconds)
            cpu.append(cpu_seconds)

        median_ms = report("elapsed", elapsed)
        cpu_ms = report("CPU", cpu)
        print()

    ok = affordable and refused
    if not ok:
        print("  FAIL: the planner did not enforce the cap as claimed.")
    if args.max_median_ms is not None and median_ms > args.max_median_ms:
        print(f"  FAIL: median {median_ms:.1f} ms exceeds the {args.max_median_ms:.0f} ms target.")
        ok = False
    if args.max_cpu_ms is not None and cpu_ms > args.max_cpu_ms:
        print(f"  FAIL: median CPU {cpu_ms:.1f} ms exceeds the {args.max_cpu_ms:.0f} ms target.")
        ok = False
    if ok:
        print("  PASS: the cap holds, and the plan costs milliseconds of one core.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
