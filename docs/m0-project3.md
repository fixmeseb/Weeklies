# M0 (Project 3): what did replacing the LLM buy?

The Project 2 team's M0 asks whether Weeklies saves people time and keeps them in budget.
That instrument is untouched, still in CI, and [still reports its number](m0.md) — currently
FAIL, at a 24.7% median time reduction against their 30% target.

This is the M0 claim for **our** delta, and it is the claim stated on the Project 3 poster.

## The hypothesis

What we inherited chose meals with a local language model: the plan was generated as text.
Project 3 replaced that with symbolic local search over the menu — fill the slots, improve
until nothing changes, restart from a spread of openings.

That swap is the whole project, so it is what the M0 has to be about. It claims two things,
and they are different in kind:

- **A budget becomes a constraint rather than a request.** A generator can be *told* about
  a $60 cap in a prompt; a search either respects it or returns nothing. The honest version
  of that claim has to include the refusal, because a planner that answers every request is
  not enforcing anything.
- **An answer costs milliseconds of one core, not minutes of the whole laptop**, because
  local search loads no model and generates no tokens.

> **Claim.** On the seeded menu, Weeklies plans five dinners inside a **$60** cap, and
> **refuses** the same request at **$1** rather than answering over budget — in a **median
> under 500 ms** of elapsed time and under 500 ms of CPU.

### Metric

Three numbers from one run of the instrument:

- **Dinners planned under the cap** — 5 of 5 at $60, and `BudgetExceededError` at $1.
- **Median elapsed milliseconds** for `MenuGenerator.update_menu` to fill five dinner
  slots, `time.perf_counter()` around the call the web request makes, over 35 runs.
- **Median CPU milliseconds** for the same call, from `time.process_time()`. Reported
  separately from elapsed because that is where the comparison bites: a model saturates
  every core, and this does not.

A fresh `MenuGenerator` per run, as a web request gets, so no cache carries between runs.

### Baseline

The local LLM path we removed in [#5](https://github.com/fixmeseb/Weeklies/pull/5).
**2 to 10 minutes** per plan, as reported by the team that ran it, with laptops at
capacity.

Be clear about the status of that number: it is a report, not a measurement. The model path
is gone from the tree, so it cannot be re-run here, and no gate rests on it. It sets the
order of magnitude the replacement had to beat, and the claim above is written against a
threshold of our own rather than against it.

### Threshold

**500 ms** median elapsed and **500 ms** median CPU, and the cap must hold in both
directions — fit at $60, refuse at $1.

500 ms is not where the number sits; it is where the claim stops being true. "Milliseconds,
not minutes" survives a 15× regression from the measurement below and still clears the
baseline by two orders of magnitude, so the gate is set at the claim rather than at the
current number, which would fail on a slower runner without anything having broken.

## The instrument

[`scripts/eval_m0_project3.py`](../scripts/eval_m0_project3.py). It seeds the demo
catalog once, plans five dinners at each cap, then repeats the affordable request 35 times
and reports the spread of both clocks.

```bash
python scripts/eval_m0_project3.py --runs 35 --max-median-ms 500 --max-cpu-ms 500
```

Runs in CI as the `m0-project3` job. Without the two `--max-*` flags it reports and exits 0;
with them it fails the build.

## Result

Run 2026-11-30, 35 runs, seeded menu:

```
  $60 cap: 5 of 5 dinners planned — PASS
  $1 cap:  Week of 2026-11-23 needs at least $47 — PASS

  elapsed            median    32.3 ms   min    32.1   max    38.6
  CPU                median    32.2 ms   min    32.1   max    38.6
```

**Verdict: PASS.** The cap holds in both directions, and a plan costs about 32 ms of a
single core against a baseline measured in minutes.

The poster reports 17 ms elapsed and 16 ms CPU for the same instrument. Same code, same
catalog; the difference is the machine. The claim is about the 500 ms threshold, which
holds on both.

### How this can fail

Both halves were made to fail on purpose before being trusted:

- `--max-median-ms 10` → exits 1 with `FAIL: median 32.5 ms exceeds the 10 ms target.`
- `--refuse-cap 6000`, which makes the "impossible" cap affordable → exits 1 with
  `FAIL: the planner did not enforce the cap as claimed.`

The speed half is the one most likely to trip in anger, on a loaded runner or after a
change that makes the search do more work per request. The budget half is the one that
matters more: it is a correctness property, and if it breaks, the product is wrong rather
than slow.

### Supporting evidence: the search is worth paying for

Being fast is easy if the plans are bad. How good the plans are is measured separately by
[`scripts/eval_optimality.py`](../scripts/eval_optimality.py), which solves the same week
exactly with CP-SAT over the planner's own candidate sets and reports how much variety the
planner leaves on the table.

Before the restart fix in [#9](https://github.com/fixmeseb/Weeklies/pull/9), the planner sat
**0.0381 below the proven optimum** on a three-day scenario — 4.1% of its score, and the
better week was **$6.30 cheaper**
([#29](https://github.com/fixmeseb/Weeklies/issues/29)). After it, on a run at
`--days 3 --seconds 90`:

| scenario | greedy | optimum | gap | proven |
|---|---|---|---|---|
| dinners, 3 days | 0.9667 | 0.9701 | 0.0035 | yes |
| dinners, 5 days | 0.9426 | 0.9453 | 0.0027 | yes |
| dinners, 5d, vegetarian | 0.9233 | 0.9233 | 0.0001 | yes |
| dinners, 5d, nut+dairy allergy | 0.9349 | 0.9389 | 0.0040 | yes |
| all meals, 3 days | 0.9179 | ≤ 0.9794 | ≤ 0.0615 | no — time limit |

Worst proven gap **0.0040**, down from 0.0381. This runs in CI as the
`planner-optimality` job with a `--max-gap` guard, and
[`evals/optimality/README.md`](../evals/optimality/README.md) sets out why the comparison
is fair.

Which scenarios prove optimal depends on machine speed — CI's runner proves three of five
where this machine proves four — which is why that job's gate is on the worst *bound*
rather than on proven gaps.

### Scale, separately

Five dinners is the request on the poster. A full week on a grown catalog is the harder
question, and [`scripts/bench_planner.py`](../scripts/bench_planner.py) answers it: 21 meals
on a 1,743-item catalog (the demo seed repeated across more restaurants) at 12 restarts
against 1. On this machine, **2.37 s** at 12 restarts against 0.69 s at 1, with variety
0.9061 against 0.9050. It is not gated, because the number moves by a factor of four across
machines and the claim above does not depend on it.

### What this does not show

- **No real users.** Real evidence is the bonus the course offers; we do not have it.
- **The baseline is unmeasured.** See above: the LLM path is gone, so "2 to 10 minutes" is
  the team's report rather than a number this repo can reproduce.
- **A seeded menu.** 83 dishes across 11 restaurants, not a production catalog. The scale
  question is answered separately and loosely, above.
- **One machine.** Medians over 35 runs, not percentiles across hardware. A slower machine
  reports larger times; the threshold has roughly fifteen times of headroom at this size.
- **One scenario never proves optimal** in the supporting harness, so its gap is an upper
  bound rather than a measurement.

### One figure we do not trust

`evals/optimality/README.md` records the nut+dairy scenario as 0.9340 before the fix and
0.9206 after, where 0.9206 is also the proven optimum — a "before" score above a proven
optimum on the same candidate set should not be possible. The run above gives 0.9349 and
0.9389, which is self-consistent. We have left the published number in place rather than
quietly editing it, and no claim here rests on it.
