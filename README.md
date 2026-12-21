# coding-agent-minibench

[![CI](https://github.com/david-jeczmionek/coding-agent-minibench/actions/workflows/ci.yml/badge.svg)](https://github.com/david-jeczmionek/coding-agent-minibench/actions/workflows/ci.yml)

A small benchmark of **single-file code generation** for models that run on a laptop CPU. The
model gets one task prompt and replies with one Python module. In the greedy run, if that module
fails the tests built from the prompt's own examples, the model sees the failures and answers
again, for up to two repair rounds; the sampled runs are scored on the first reply. The model
calls no tools, navigates no repository and plans no steps: "agent" in the name refers only to
this generate-test-repair loop.

It has 29 original Python tasks with 490 hidden pytest tests, a harness for any
OpenAI-compatible endpoint, and a sandbox that records why each attempt fails. Three 4-bit
(Q4_K_M) models were run through llama.cpp on an Apple M3 Pro.

- **Few tasks are solved completely.** Qwen2.5-Coder 7B solves 7 of 29 with greedy decoding
  (24.1%, CI 10.3-41.4); the 1.5B model and Llama 3.2 3B one each (3.4%, CI 0.0-10.3). Partial
  credit separates them more: the 7B passes 67.8% of the hidden tests (CI 55.9-78.8), the others
  41.6% (32.7-51.0) and 40.6% (31.2-50.0). Counting only the tests above what a stub with no task
  logic passes on each task, the shares are 65.5%, 40.0% and 37.3%. Paired by task, the 7B is
  ahead of each smaller model in tasks solved (+20.7 points, interval 6.9 to 37.9, against
  either) and in hidden tests passed; the 1.5B and 3B models cannot be told apart.
- **At T = 0.8 the 7B model solves fewer tasks than greedy; at T = 0.2 these runs cannot
  tell.** The 7B's pass@1 at T = 0.8 is 13.8 points below its greedy pass rate (paired interval
  -27.6 to -1.1). At T = 0.2 it is 5.7 points below greedy (-18.4 to 6.9) and 8.0 points above
  T = 0.8 (0.0 to 17.2). Both intervals reach zero, so the runs do not show how much of the gap
  is the temperature. The share of hidden tests passed is higher at T = 0.2 than at T = 0.8 for
  the 7B (+9.7 points, 1.8 to 18.3) and the 3B (+13.4, 7.4 to 19.8), not clearly for the 1.5B
  (+5.0, -0.7 to 11.1). For the two small models no pass@1 difference, from greedy or between
  the temperatures, excludes zero.
- **The error the prompt asks for is easier to get right than the main computation.** Within the
  same task, the tests of the error asked for on invalid input pass more often than the
  main-behaviour tests, for every model: by 26.9 points for the 7B (paired interval 10.8 to
  43.6), 23.7 for the 1.5B (11.0 to 35.5) and 44.2 for the 3B (31.3 to 57.4), with every task
  counted once. Such a test checks one condition, the right exception, while a main-behaviour
  test needs the whole computation to be right, so this compares what the tests ask more than
  how well each rule is followed.
- **Showing the model its failing examples fixed no task.** This held for all three models, over
  two repair rounds, with pytest's short message and again with the failing test's code and the
  full returned value.
- **Stubs with no task logic solve nothing.** They pass at most 4.5% of a task's hidden tests on
  average. The tests check result types, so an object that compares equal to anything fails too.
  The stub that returns `None` passes 13 of the 20 hidden tests of m03_log_summary, which is why
  the shares above are also given above each task's stub baseline.

| Model | Greedy solved (of 29) | Hidden tests passed, greedy | Above the stub baseline | pass@1, T = 0.2 (n = 3) | pass@1, T = 0.8 | pass@3, T = 0.8 | n at T = 0.8 |
|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | 1 (3.4%, CI 0.0-10.3) | 41.6% (32.7-51.0) | 40.0% (30.9-49.8) | 2.3% (0.0-6.9) | 2.1% (0.0-5.5) | 5.2% (0.0-13.4) | 5 |
| Llama 3.2 3B Instruct | 1 (3.4%, CI 0.0-10.3) | 40.6% (31.2-50.0) | 37.3% (28.1-47.0) | 5.7% (0.0-14.9) | 3.4% (0.0-9.2) | 6.9% (0.0-17.2) | 3 |
| Qwen2.5-Coder 7B Instruct | 7 (24.1%, CI 10.3-41.4) | 67.8% (55.9-78.8) | 65.5% (53.0-77.1) | 18.4% (6.9-32.2) | 10.3% (3.4-19.5) | 20.7% (6.9-37.9) | 3 |

*Solved* means every hidden test passes. Intervals are 95% percentile bootstrap intervals over
the 29 tasks (10,000 resamples); differences are paired by task. Every run in the table is scored
on the model's first reply (single-shot). *Above the stub baseline* counts, per task, only the
hidden tests beyond the most that one of three stubs with no task logic passes, out of the tests
that stub fails (0 where the code passes no more than the stub). pass@5 (1.5B model only), pass@3
at T = 0.2 and the paired differences are in [`results/summary.md`](results/summary.md);
everything is in [`results/summary.json`](results/summary.json).

![Share of tasks solved per model and scoring rule, with 95% bootstrap intervals](docs/images/pass_at_k.png)

*Greedy against pass@k at two temperatures. Intervals are wide: paired by task, only the 7B model
against each of the two smaller ones is a difference whose interval excludes zero, for greedy and
for pass@1 at both temperatures (`model_differences_points`).*

## What the numbers say

- **A single missed rule fails a task.** The 7B model solves a01 `build_stages`, a03
  `edit_script`, a04 `first_fit_decreasing`, b01, r01, r02 and r03 greedily, the 1.5B model
  r03_unit_registry and the 3B model b01_fix_lower_bound. Each task has 4 to 15 hidden test
  functions (`test_rules` in `task.json`), and it counts as solved only if all of them pass.
- **Greedy is one draw, not an upper bound.** At T = 0.2 the 7B model passes 16 of 87 sampled
  runs and solves 7 tasks with at least one sample, as many as greedy, but not the same ones:
  a01 and a04 pass greedily and in none of their samples at either temperature, while
  n03_round_to_step fails greedily and passes in all 3 samples at T = 0.2. At T = 0.8 it passes
  9 of 87 runs, on 6 tasks.
- **For the two small models, no pass@1 difference excludes zero.** Their pass@1 is within 2.3
  points of greedy at both temperatures (`pass@1_minus_greedy_points`). The share of hidden tests
  passed is higher at T = 0.2 than at T = 0.8: 39.6% against 34.6% (1.5B; paired difference
  +5.0 points, interval -0.7 to 11.1) and 46.0% against 32.6% (3B; +13.4, 7.4 to 19.8), in
  `T=0.2_minus_T=0.8_points`.
- **Rule kinds: only some differences hold up per task.** Every hidden test function is tagged
  in `task.json` with the kind of rule it checks, and runs where not every test ran (no code, a
  syntax error, a timeout) are left out. The kinds differ in how many tests a task has and in
  what one test asks, and the runs counted differ by model, so the first table weights every task
  once: per task, the share of its tests of that kind that pass, averaged over the task's runs,
  then the mean over the tasks that have that kind (`rule_following.<model>.per_task`). The
  second table gives each kind minus the main-behaviour tests of the same tasks. For every model,
  the invalid-input tests and the types-and-precision tests pass more often than the
  main-behaviour tests; the no-mutation tests do for the 1.5B and 3B but not clearly for the 7B,
  and the edge cases only for the 3B. The prompt's own worked examples and the scale tests cannot
  be told apart from the main behaviour for any model. An invalid-input test checks a single
  condition, while a main-behaviour test or an example needs the whole computation to be right,
  so these differences say which tests are easier to pass, not that the models follow some rules
  better than others.

| Rule kind (tasks) | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|
| worked example (29) | 23.1% (13.5-33.7) | 19.1% (10.2-29.5) | 41.7% (29.2-54.7) |
| main behaviour (29) | 21.8% (12.0-32.8) | 12.8% (4.7-22.9) | 45.9% (33.8-58.3) |
| edge case (23) | 33.3% (23.4-43.7) | 25.6% (16.4-36.2) | 57.3% (44.2-70.3) |
| invalid input (23) | 42.6% (30.1-55.8) | 53.3% (39.5-66.8) | 66.7% (52.5-79.7) |
| no mutation (12) | 43.8% (24.9-62.8) | 41.1% (23.6-60.6) | 64.8% (42.9-84.2) |
| types and precision (10) | 31.7% (15.0-50.0) | 36.7% (19.2-56.7) | 53.3% (26.7-80.0) |
| scale (11) | 14.2% (4.8-24.8) | 12.9% (0.0-28.8) | 40.2% (21.2-59.8) |

| Minus main behaviour, same tasks (points) | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|
| worked example | 1.3 (-6.7 to 9.1) | 6.4 (-1.1 to 13.8) | -4.2 (-14.4 to 4.9) |
| edge case | 9.3 (-1.8 to 20.1) | 12.8 (5.2 to 20.5) | 8.1 (-1.8 to 17.8) |
| invalid input | 23.7 (11.0 to 35.5) | 44.2 (31.3 to 57.4) | 26.9 (10.8 to 43.6) |
| no mutation | 21.5 (6.8 to 37.0) | 29.6 (6.9 to 52.7) | 8.6 (-17.5 to 33.4) |
| types and precision | 16.7 (2.5 to 32.5) | 35.8 (17.5 to 55.8) | 25.6 (1.4 to 50.7) |
| scale | -4.8 (-15.8 to 5.7) | 0.9 (-10.2 to 13.6) | -10.5 (-33.8 to 10.2) |

  The third table pools every counted test function over runs and tasks (`by_kind`), which gives
  more weight to tasks with more tests of a kind and more counted runs; it is the view the per-task
  tables correct.

| Rule kind, pooled | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|
| worked example (the public tests) | 24.6% | 21.3% | 42.2% |
| main behaviour | 26.3% | 16.2% | 52.8% |
| edge case | 31.9% | 24.6% | 54.9% |
| invalid input (the error asked for) | 45.3% | 51.4% | 69.6% |
| no mutation | 48.1% | 40.7% | 64.9% |
| types and precision | 42.0% | 34.6% | 50.0% |
| scale | 14.9% | 14.6% | 44.0% |
| runs counted (left out) | 150 (24) | 104 (12) | 110 (6) |

- **Repair from the prompt's examples fixed nothing, with either feedback.** In the greedy runs
  the round-0 code failed the prompt's own examples in 15 of 29 tasks (7B), 22 (1.5B) and 25
  (3B). The first feedback gave each failing test's name and pytest's quiet message, which cuts
  long values (`[(1, 1), (2, ...4, 6)...]`) and does not show the call. Rerun with the failing
  test's code and pytest's full assert message (feedback v2, [docs/method.md](docs/method.md)),
  two repair rounds still made the examples pass in none of them (`results/summary.md`, "Repair
  rounds").
- **Most repair rounds resubmit the same code.** With v2 the code stayed unchanged in every round
  in 12 of 15 tasks (7B), 19 of 22 (1.5B) and 9 of 25 (3B); with v1 in 12, 20 and 9. Llama
  rewrites its code more often, but no rewrite passes, and with v2 its last rounds pass fewer
  hidden tests than its first (139 against 170 over the 25 tasks). Where the examples passed but
  the hidden tests failed (7 tasks for the 7B), no repair was triggered: the examples show the
  main path, not the edge cases.
- **Near misses exist but are a minority.** Six 7B tasks fail at most two hidden tests (b02, b03,
  c03, d01, d03, d04), two for the 1.5B and one for the 3B. In those, what fails is a rule the
  prompt states in words and does not show in an example: input validation, results that must
  not share state with the inputs, nesting deeper than the recursion limit, operation cost.
- **Difficulty labels did not predict success.** The 7B model solved 2 of 6 hard tasks and 3 of
  7 easy ones but 2 of 16 medium ones (greedy). The labels were my own, set before any model ran.
  It solved all three refactor-with-constraints tasks greedily (`by_category`): when the given
  code already encodes the behaviour, the model only changes its shape.
- **The code almost always loads, then gives a wrong answer or raises.** Wrong answers and
  exceptions inside a test are most failures (7B: 43 and 45 of 100 failing runs; 1.5B: 69 and 76
  of 170). Code that does not compile or fails at import is at most 11% of the failing runs
  (1.5B: 18 of 170), and one Llama reply (of 116 runs) hit the token limit. These counts cover
  greedy round 0 and the T = 0.8 samples.
- **ValueError is the most common exception for every model** (`single_shot_exception_types`).
  1.5B: 19 of 76, then AttributeError and TypeError with 15 each; 3B: 17 of 47, then TypeError
  with 13; 7B: 16 of 45, then TypeError with 7.
- **Some rules are missed by every model in the greedy runs**: shared nested dicts in
  `b03_fix_merge_config`, a duplicate value in `d03_bimap`, deep nesting in `b02_fix_flatten`,
  exact decimal rounding in `n03_round_to_step` and `c02_money`. Sampling gets past two of them
  for the 7B: one sample at T = 0.8 solves b03, and all three samples at T = 0.2 solve n03. Four
  7B failures read line by line, and these systematic misses, are in
  [docs/failures.md](docs/failures.md).

![Greedy single-shot pass rate by task category and model](docs/images/category_heatmap.png)

*Each cell is 3 to 5 tasks, so a cell moves by 20 to 33 points per task. Treat the category view as
anecdote.*

![Outcome of every single-shot run on the hidden tests, by first failure reason](docs/images/failure_types.png)

*Every single-shot run (greedy round 0 plus the samples), by its first failure reason. Wrong
answers and exceptions dominate for all three models; Qwen2.5-Coder 7B passes 14% of its runs.*

## Method

Each task has a prompt with one to five `>>>` examples, a reference solution, public tests built
from the examples and hidden tests (10 to 39 per task) for the rules the prompt states. Every
hidden test is tagged with the kind of rule it checks. Per model and task there is one greedy
run (temperature 0) with up to two repair rounds that show the model its failing public tests,
plus sampled runs at T = 0.8 and at T = 0.2, scored single-shot. The model's code runs in a
restricted subprocess (CPU-time, file and network limits; `sandbox-exec` on macOS). The grading
checks stop code that patches pytest from inside the process. Details:
[docs/method.md](docs/method.md); the audit of the harness against the stored outputs:
[docs/audit.md](docs/audit.md).

## Data and runs

| Model | Greedy records | Sampled, T = 0.8 | n | Sampled, T = 0.2 | n | Where the records come from |
|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | 29 | 145 | 5 | 87 | 3 | greedy 24 first session + 5 regenerated; each sample set in one session |
| Llama 3.2 3B | 29 | 87 | 3 | 87 | 3 | greedy 10 first session + 19 new; each sample set in two sessions, because the server crashed |
| Qwen2.5-Coder 7B | 29 | 87 | 3 | 87 | 3 | greedy 24 first session + 5 regenerated; T = 0.8 in one session, T = 0.2 in three (the server crashed twice) |

**Why n differs.** The plan was n = 5 at T = 0.8 for every model. The compute budget gave the 7B
model n = 3. Llama 3.2 3B stays at n = 3 because its server crashed before the n = 5 step; the
15 jobs that failed in that crash were rerun, so n = 3 is complete.

**The T = 0.2 runs** (`make run-low-temperature`, records in `results/<model>-t0.2/`) use n = 3
for every model. A crashed server ends the jobs in flight, which are logged as `jobs_failed` in
`run_meta.json`. A rerun resumes with the missing jobs, so every task has its 3 samples.

**Settings.** Sampled runs are scored single-shot, because repair fixed no task in any greedy
run. Run logs per model are in `results/<model>/run_meta.json` (dates, wall time, threads,
server build); the first session of Llama 3.2 3B, which produced 10 of its greedy records, is
not in its log. All sampled runs and the regenerated greedy runs used 3 CPU threads, 4 parallel
slots and a 1,024-token reply cap.

**The repair rounds with feedback v2** (`make repair-rerun`) continue each greedy record from
its stored round 0, so the single-shot results are unchanged; the v1 records are in
`superseded.jsonl`. The server had 6 CPU threads and 8,192-token slots: two for the 1.5B model
and one for the others, after a two-slot server was killed for lack of memory during Llama's
rerun. That session, which produced 22 of Llama's 29 records, is not in its log. The longest
conversation was 2,660 tokens (`results/harness_audit.json`), so 4,096-token slots would have
been enough.

**Throughput** in tokens per second, all slots together, for 1 and 4 parallel requests
([`results/throughput.json`](results/throughput.json)): 18.0 and 13.2 (1.5B), 14.6 and 10.0
(3B), 11.7 and 6.8 (7B). This is a weak measurement, and no conclusion is drawn from it. Each
request generated only 96 tokens (`tokens_per_request`; the script's default is 128), and one
measurement per model is stored, taken on a machine shared with other jobs. There was no warm-up
of the parallel slots: the one warm-up request cached the prompt in one slot only, so the
4-request figure can include prompt evaluation on the other three. For the 7B the 4-request total,
6.8 tokens per second, is below the 1-request rate of 11.7.

## Validation

- **Every task is checked before any model runs** (`python -m minibench.validate`, also in CI).
  The reference passes all public and hidden tests. The given code of every fix-the-bug and
  refactor task fails. The public tests are a subset of the hidden ones, and every `>>>` example
  in a prompt gives the shown output (doctest). Three stubs with the reference's interface and no
  task logic must fail: one returns `None`, one returns an object that compares equal to
  anything, and one raises an exception that is a ValueError, TypeError, KeyError, IndexError,
  AttributeError, ZeroDivisionError and RuntimeError at once. All 29 tasks pass these checks
  ([`results/validation.json`](results/validation.json)).
- **The stubs solve no task.** On average they pass 4.5% (`None`), 2.5% (always equal) and 0.0%
  (raise everything) of a task's hidden tests (`stub_mean_share_pct`), so the hidden-test shares
  above start near zero on average, but not on every task. About half of the `None` stub's 4.5%
  is m03_log_summary, where it passes 13 of 20 tests (they check that a malformed line gives
  `None`). The always-equal and raise-everything stubs must pass at most 20% of a task's hidden
  tests (`stub_max_share`); the `None` stub is exempt, because `None` is the asked-for result
  there. The tests were left as they are, so the stored results stay comparable, and the summary
  gives every share of hidden tests passed also above each task's stub baseline: the tests passed
  beyond the most that one of the three stubs passes on that task, out of the tests it fails
  (`hidden_tests_above_stub_pct`).
- **The hidden tests check types.** They compare results with `same(result, expected)`, which
  also checks the type at every level (int and float count as one type, and so do set and
  frozenset). They check exceptions with `raises_only`, which rejects an exception that is also
  an unrelated standard error. A test in `tests/test_tasks.py` keeps every hidden test file free
  of bare `==` asserts and bare `pytest.raises`. Re-scoring every stored attempt with these tests
  changed no status and no test count
  ([`results/type_check_rescore.json`](results/type_check_rescore.json)), so no model's code had
  relied on the hole.
- **The harness has its own tests.** `python -m pytest -q -m "not slow"` (the CI set) covers
  pass@k against brute force, the bootstrap, code extraction, the streaming cut-off, every
  sandbox failure class and the three grading exploits, the generate-test-repair loop with a
  fake model, failed jobs and the Makefile loops, prompt versioning, offline re-scoring, the rule
  tags and the aggregation. `python -m pytest -q -m slow` adds two checks against a running model server
  (chat template, end of turn).
- **The stored outputs were audited** for harness faults before more compute was spent: code
  extraction, the early stop, the context limit, failed requests and the prompts against their
  tests. Five prompts were clarified as a result, and the tests were left unchanged
  ([docs/audit.md](docs/audit.md)).

## Quick start

**Prerequisites.** Python 3.11, as in CI and the committed outputs (the system Python of older
macOS and Linux images, 3.8 to 3.10, fails at `pip install`). Tested on macOS 15 (Apple M3 Pro)
and on `ubuntu-latest` in CI; the sandbox uses `sandbox-exec` on macOS and `unshare` on Linux
when available.

The offline steps need under 1 GB of disk, 2 GB of RAM and the PyPI packages pinned in
`requirements.txt`: no GPU, credentials or Docker. Running a model also needs Docker (3 CPUs; the
committed runs used a Docker VM with 8.3 GB memory), `curl`, `shasum`, 1.1 to 4.7 GB of disk per
model in `~/models/` and a network connection for the one-time download. The model files are
public, so no account or token is needed.

Offline: install, test, and rebuild the audit, tables and figures from the stored outputs.

```bash
git clone https://github.com/david-jeczmionek/coding-agent-minibench.git
cd coding-agent-minibench
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt        # adds ruff, pinned, for make lint
make lint                                  # ruff check and ruff format --check
make test                                  # fast tests incl. validation of all 29 tasks, about 80 s
python -m minibench.audit                  # offline harness audit, about 30 s
python -m minibench.analyze                # results/summary.*, docs/images/, about 3 s
git status --short                         # empty: the outputs are identical to the committed ones
```

`make test` runs `.venv/bin/python`; with another interpreter use `make test PY=python`.

### Reproducing the results

| What | Command | Time (Apple M3 Pro, 3 threads) | Needs |
|---|---|---|---|
| Table of the opening, `results/summary.json`, `summary.md`, all figures in `docs/images/` | `python -m minibench.analyze` | 3 s | stored outputs in `results/` only |
| Harness audit, offline part (`results/harness_audit.json`) | `python -m minibench.audit` | 30 s | stored outputs only |
| Task validation (`results/validation.json`), 29 / 29 tasks | `python -m minibench.validate` | 70 s of CPU, 1 to 4 min wall depending on load; the per-task `reference_seconds` differ between runs | nothing |
| The fast tests | `make test` | 80 s | nothing |
| Throughput (`results/throughput.json`) | `python -m minibench.throughput --tag <model>` | minutes | model server |
| Greedy run with repair rounds, per model | `python -m minibench.run --tag <model> --samples 0` | 1.5B: 16 min (29 tasks, 4 threads); 3B: 37 min (19 tasks); 7B: 33 min (29 tasks, 4 threads) | model server |
| Sampled runs, per model | `python -m minibench.run --tag <model> --no-greedy --samples N --sample-repair-rounds 0 --order task` | 1.5B (N = 5): 18 min; 7B (N = 3): 39 min; 3B (N = 3): 18 min plus a 5 min rerun | model server |
| Samples at T = 0.2, every model (`results/<model>-t0.2/`) | `make run-low-temperature` (`LOW_T=0.2 LOW_T_SAMPLES=3`) | the `wall_seconds` in `results/<model>-t0.2/run_meta.json` | Docker, the model files |
| Greedy repair rounds again with the current feedback | `make repair-rerun` (`REPAIR_SLOTS=1` if Docker's memory is short) | 420 s (1.5B), 432 s (3B, plus the session that crashed), 1,198 s (7B): `repair_rerun_wall_seconds` in `results/summary.json` | Docker, the model files |
| Everything, from the model download to the figures | `make all` | more than 10,384 s of generation for the three models (the sum of `wall_seconds` in `results/summary.json`, which lacks Llama's first session), plus audit and throughput | Docker, 7.8 GB of model files, network |

Times for model runs are the `wall_seconds` recorded in `results/<model>/run_meta.json`; they were
measured on a machine shared with other jobs. A new run does not reproduce the committed numbers
exactly: the servers are deterministic at temperature 0 only for the same build, thread count and
slot load, and the temperature-0.8 samples depend on the seed and on batching. To rebuild the
committed numbers without a server, use the stored outputs as in the offline steps above.

### Running a model

`scripts/serve_model.sh` downloads the GGUF once into `~/models/<name>/` (pinned to a Hugging Face
commit, checked against its SHA-256) and starts llama.cpp's `llama-server` in Docker on
`127.0.0.1:8082` (3 CPU threads, 4 parallel slots, container `minibench-llm`). `minibench.run`
waits up to 10 minutes for the server to load the model. Use `qwen2.5-coder-1.5b` (1.1 GB, the
fastest) to try it:

```bash
MODEL_NAME=qwen2.5-coder-1.5b ./scripts/serve_model.sh
python -m minibench.throughput --tag qwen2.5-coder-1.5b   # tokens/s -> results/throughput.json
python -m minibench.run --tag qwen2.5-coder-1.5b --samples 0   # greedy run with repair rounds
python -m minibench.audit --serving qwen2.5-coder-1.5b    # chat template, context, continuation
python -m minibench.run --tag qwen2.5-coder-1.5b --no-greedy --samples 5 \
  --sample-repair-rounds 0 --order task
docker stop minibench-llm
python -m minibench.analyze
```

Model names for `MODEL_NAME` and `--tag`: `qwen2.5-coder-1.5b`, `llama-3.2-3b`,
`qwen2.5-coder-7b`. `make all` does this for the three models in turn (`SAMPLES=5 SAMPLES_7B=3`
by default) and stops at the first failed step. A job whose request fails is skipped and logged
as `jobs_failed` in `run_meta.json`, and `minibench.run` then exits with an error. A rerun with
the same tag resumes: it skips the runs already in `samples.jsonl` whose prompt is unchanged (and,
for greedy runs, whose repair feedback is current). To
regenerate a committed model from scratch, move `results/<model>/` away first.

Any OpenAI-compatible server works for `minibench.run`: set `LLM_URL`. The audit's server checks
use llama-server's `/apply-template`, `/tokenize` and `/completion`, and
`python -m pytest -q -m slow` checks the chat template and end of turn against a running server.

**Re-scoring offline.** `python -m minibench.rescore` runs every stored attempt, repair rounds
included, through the current tests and sandbox, with no server. It prints what would change and
exits with status 1 if anything would; only `--write` changes `samples.jsonl` and
`superseded.jsonl`, and `results/rescore.json` (the re-score after the prompt fixes) is never
overwritten. The time limits are wall-clock, so a result that differs from the stored one is run
twice more and counts as a change only if no rerun gives the stored result. It takes much longer
than `analyze` and is not needed to reproduce the tables.

## Repository layout

```text
tasks/<id>/            prompt.md, reference.py, test_public.py, test_hidden.py, task.json
                       (+ given.py for the fix-the-bug and refactor tasks)
minibench/
  tasks.py             loads and checks tasks (incl. the rule tags), builds the stubs
  validate.py          reference passes, stubs and given code fail -> results/validation.json
  sandbox.py           restricted pytest run, in-process time limit, failure classification
  extract.py           Markdown fence parser, finds the code in a reply, streaming stop rule
  client.py            OpenAI-compatible client, streaming with early stop, token counts
  prompts.py           system prompt and repair feedback (public tests only)
  run.py               greedy + sampled runs with repair rounds -> results/<model>/samples.jsonl
  rescore.py           re-scores stored code offline (a check unless --write)
  audit.py             harness audit (offline and against the server) -> results/harness_audit.json
  passk.py             unbiased pass@k and bootstrap intervals
  analyze.py           tables (results/summary.json, summary.md) and figures
  throughput.py        tokens per second before a run -> results/throughput.json
  jsonl.py             reader for the JSON-lines result files
results/<model>/       samples.jsonl (current records), superseded.jsonl (replaced), run_meta.json
results/<model>-t0.2/  the samples at temperature 0.2
docs/                  method.md, audit.md, failures.md, images/
scripts/serve_model.sh pinned model download and llama-server in Docker
tests/                 harness tests (test_serving.py needs a model server and is marked slow)
```

## Limitations

- **Small n, uneven n.** At T = 0.8, n is 5 for the 1.5B model and 3 for the other two (compute
  budget; for Llama also the server crash); at T = 0.2 it is 3 for every model. pass@5 exists only
  for the 1.5B model. With n = 3 and 29 tasks, pass@3 rests on 87 runs per model and temperature,
  and the intervals are wide (7B pass@3 at T = 0.8: 6.9-37.9%).
- **29 tasks, so one task is 3.4 points.** The 95% intervals are up to 31 points wide (7B greedy:
  10.3-41.4). Paired by task, only the gaps between the 7B model and each of the two smaller ones
  have intervals that exclude zero (`model_differences_points`); the 1.5B and 3B models are
  indistinguishable. Per-category numbers rest on three to five tasks each.
- **The audit changed the benchmark after seeing results.** The five prompt clarifications were
  written after reading the failures of the first 7B greedy run, so the tasks are no longer fully
  blind to that model. The tests are unchanged, and the first session's records for those tasks were
  replaced, not kept.
- **Mixed settings in the greedy records.** 24 of 29 greedy records for the 1.5B and 7B models (10
  for the 3B) come from the first session (4 threads, 768-token cap) and the rest from later
  sessions (3 threads, 1,024 tokens). No reply in the first session reached the cap, so the outputs
  are unaffected as far as the audit shows; thread count can change floating-point results slightly,
  and this was not tested.
- **Repair was tested on greedy runs only,** with feedback from the prompt's own examples, in two
  versions. Feedback from the hidden tests, a larger model or a different prompt may behave
  differently. Sample runs were not repaired.
- **Difficulty, category and rule kind are my own labels.** Difficulty and category were set before
  any model ran; the rule kinds were tagged after the runs. None is calibrated against human solve
  rates.
- **Contamination.** The prompts, reference solutions and tests are original and not in a public
  dataset, but the ideas (binary search, ring buffers, Welford's variance, semantic-version
  ordering, bin packing) are common in public code. The benchmark measures following a precise
  specification with its edge cases more than inventing an algorithm.
- **The sandbox is a guard against accidents, not against an adversary.** It is a restricted
  subprocess, not a container. The grading checks stop the obvious ways to game pytest from inside
  the process, but code written to defeat them could still succeed, because the solution and the
  tests share one interpreter. On macOS the memory limit (`RLIMIT_AS`) is not enforced and
  `sandbox-exec` is deprecated by Apple. On Linux the network namespace needs unprivileged user
  namespaces; without them only the in-process socket guard remains.
- **4-bit models on a CPU.** All models are Q4_K_M quantisations served by llama.cpp. Full-precision
  weights or a GPU server may score differently. The harness stops reading when a code block that
  defines every entry point and compiles is closed; the audit found no reply where continuing would
  have changed the outcome.
- **Throughput** is one short measurement per model (96-token replies, one warmed slot,
  shared-machine load), and for the 7B the 4-request total is below the 1-request rate. The
  numbers are reported as measured and support no conclusion.

## Data sources and licences

| Model | File (Q4_K_M GGUF) | Size | Source (pinned commit) | Licence |
|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | 1.1 GB | [Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) `f86cb2c` | Apache-2.0 |
| Llama 3.2 3B Instruct | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2.0 GB | [bartowski/Llama-3.2-3B-Instruct-GGUF](https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF) `5ab33fa` | Llama 3.2 Community License |
| Qwen2.5-Coder 7B Instruct | `qwen2.5-coder-7b-instruct-q4_k_m.gguf` | 4.7 GB | [Qwen/Qwen2.5-Coder-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) `13fb94b` | Apache-2.0 |

The weights are downloaded by `scripts/serve_model.sh` and are not part of this repository.
Inference: llama.cpp `llama-server` (MIT), Docker image `ghcr.io/ggml-org/llama.cpp` pinned by
digest in the script.

The pass@k estimator follows M. Chen et al., *Evaluating Large Language Models Trained on Code*,
arXiv:2107.03374, 2021. The tasks and tests are original to this repository and are not taken from
HumanEval, MBPP, LeetCode or APPS.

## Licence

MIT, see [LICENSE](LICENSE).
