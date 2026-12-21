# Method

How the tasks are built, how a model is run and scored, how the sandbox grades code that runs in
the same process as its tests, how the tasks were validated, and how to reproduce the results.
The README has the headline results, [failures.md](failures.md) the details and
[audit.md](audit.md) the audit of the harness.

## Tasks

Every task lives in `tasks/<id>/`: `prompt.md` (what the model sees, with one to five
`>>>` examples), `reference.py`, `test_public.py` (one or two tests built from the prompt's
examples), `test_hidden.py` (10 to 39 tests per task, 490 in total, covering edge cases the prompt
states but does not illustrate), and `task.json` with the category, difficulty, entry points and a
time limit. Fix-the-bug and refactor tasks also have `given.py`, the code to fix or rewrite, which
is pasted into the prompt. Difficulty is my own rating before any model was run: *easy* is a
direct translation of the spec, *medium* has one or two traps the spec mentions (empty input,
ties, a mutation the caller must not see), *hard* needs exact arithmetic, an efficient algorithm,
or several interacting rules.

| Category | Tasks | Examples |
|---|---|---|
| string parsing | 4 | compact durations (`1h30m`), coordinates in three notations, semantic-version precedence, plain-text tables |
| algorithms | 5 | build stages from a dependency graph, threshold events in a series with gaps, shortest edit script, first-fit-decreasing, greedy set cover |
| data structures | 4 | ring buffer, priority queue with updatable priorities, one-to-one map, sparse vector |
| numeric edge cases | 4 | gap interpolation, one-pass variance (Welford), decimal rounding to a step with ties to even, locale-aware number parsing |
| class/API design | 3 | token bucket with an injectable clock, immutable money value with exact allocation, size-bounded TTL cache |
| fix the bug | 3 | binary search that hangs, flatten that recurses into strings, config merge that mutates its inputs |
| refactor with constraints | 3 | recursion to iteration (deep inputs), quadratic pair count to a grid (same results), if/elif chain to a registry |
| multi-function | 3 | run-length encoding of masks, web-map tile indices, log-line parsing and summary |

## Runs

Per model and task: one greedy run (temperature 0) with up to two repair rounds, and *n* runs at
temperature 0.8, top-p 0.95, a fixed seed per run, scored single-shot (round 0 only; see
[Data and runs](#data-and-runs) for why). A second set of 3 runs per task at temperature 0.2
(`make run-low-temperature`, records in `results/<model>-t0.2/`) is meant to separate what
sampling costs from what the temperature costs; with these runs, the paired intervals for
pass@1 are too wide to do that (README). Sampled runs of one task go to one worker in a row
(`--order task`), so they reach the same server slot and reuse its cached prompt: on a CPU,
evaluating a 500-token prompt again costs about as much as writing the reply. pass@k uses the
unbiased estimator of Chen et al. (2021): with *n* samples of which *c* pass,
pass@k = 1 − C(n−c, k) / C(n, k), averaged over tasks (`minibench/passk.py`, tested against
brute-force enumeration). The 95 % intervals are percentile bootstrap intervals over tasks
(10,000 resamples), since the tasks, not the samples, are the main source of uncertainty; a
difference (between models, temperatures or rule kinds) resamples the same tasks for both sides.
Every record stores a hash of the prompt it was generated from; when a prompt changes, the old
records stop counting and the runner regenerates them.

## Rule kinds

Every hidden test function is tagged in `task.json` (`test_rules`) with the kind of prompt rule
it checks: *example* (one of the prompt's worked examples; these are the public tests), *main
behaviour* (ordinary input), *edge case* (empty input, ties, boundaries), *invalid input* (the
error the prompt asks for), *no mutation* (inputs unchanged, results share nothing with them, or
an immutable object), *types and precision* (result type, exact arithmetic, rounding) and
*scale* (large or deeply nested input within the time limit). `python -m minibench.analyze`
reports, per kind, the share of test functions that pass in every case, over the single-shot
runs in which every test ran (a run that does not compile or times out says nothing about a
single rule). It does so pooled over runs and tasks, and per task: the mean over tasks of each
task's share, so that every task counts once, and each kind minus the main-behaviour tests of
the same tasks. A test in `tests/test_tasks.py` checks that every hidden test function has
exactly one tag and that the *example* tags are the public tests.

## Repair loop (greedy run)

This generate-test-repair loop is all that "agent" means in the project's name: the model calls
no tools, sees no repository and writes one module per answer. Round 0 is the model's answer to
the prompt. If the code fails the public tests, the model gets the failures (at most three
tests) and answers again, up to two repair rounds. *Single-shot* scores round 0 on the hidden
tests, *with repair* scores the last round. The hidden tests are never shown, so the repair loop
can only use information the prompt already contained.

What a failure shows is versioned (`FEEDBACK_VERSION` in `minibench/prompts.py`, stored in each
record as `repair_feedback`):

- **v1**, the first runs: the test's name, the exception type and pytest's message in quiet
  mode, cut at 300 characters. Quiet mode shortens a long value in the middle, so a failed
  assert could read `assert [(1, 1), (2, ...4, 6)...] == ...`, and the call that produced it
  was not shown.
- **v2**, the current version: the failing test's code (the call and the expected value, after
  the module-level constants and helpers it uses) and pytest's message with `-vv`, which shows
  the returned value in full, up to 1,500 characters and without pytest's "Full diff" block.

`make repair-rerun` (`minibench.repair_rerun`) redid the greedy repair rounds of every model
with v2. It continues from the stored round 0, so the single-shot results stay as they were and
only the repair rounds differ. The v1 records are kept in `superseded.jsonl`, and
`results/summary.md` gives the repair counts for both versions: neither made the examples pass
in any task. The rerun served 8,192-token slots (two, then one after a two-slot server ran out
of memory) instead of four of 4,096, in case the v2 feedback made a conversation too long; the
longest was 2,660 tokens (`results/harness_audit.json`), so 4,096 would have been enough.

## Code extraction

Fences are parsed line by line, close to CommonMark: a block ends at a line of bare backticks
indented at most three spaces more than the opening fence, so a fenced `>>>` example inside a
docstring stays part of the code. The solution is the last Python block that defines every
entry point and compiles; failing that, the last that defines every entry point; if none does,
all Python blocks joined; with no fence, the whole reply if it compiles. Replies are streamed and
cut once a closed block defines every entry point and compiles, so no tokens are spent on text
the harness would throw away (the server-side audit in [audit.md](audit.md) checks that nothing
useful came after the cut).

## Sandbox

Each test run gets a fresh temporary directory and a separate process: pytest under
`python -I -B` with a minimal environment, CPU-time, file-size and open-file limits, an
import guard that lets the solution import only the standard library (also not the packages
pytest has already loaded, such as pluggy and iniconfig, nor `packaging` installed next to it;
`tests/test_sandbox.py`), and a socket guard. The task's time limit
covers the whole test file and is enforced inside the process (SIGALRM, raised as a
`BaseException` that `except Exception` cannot swallow), so the tests that passed before a slow
one still count; the process group is killed 3 s later as a backstop for code stuck in a C call.
On macOS the process also runs under `sandbox-exec` with a profile that denies network access and
allows file writes only inside its own directory. On Linux, an unprivileged network namespace
(`unshare -rn`) is used when the kernel allows it. A `conftest.py` records every test outcome as
JSON, and the run is classified as one of: passed, wrong answer (an assertion failed), no error
raised (the test expected an exception), exception (the solution raised inside a test), timeout,
syntax error, missing name, import error, error at import, no code, crash (the process died or
exited before all tests ran), or harness access (below).

## Grading code that runs in the same process

The hidden tests call the solution directly (they
check identity, mutation of the inputs and raised exceptions), so the solution and pytest share
one process, and the solution could change how it is graded. Three checks guard against that.
Code that imports pytest, pluggy, the conftest, `builtins`, `gc`, `ctypes`, `importlib`, `atexit`
or `signal`, or touches `sys.modules`, frames, closures or tracing, is rejected before it runs.
Before the solution is imported, the conftest records every function, class and method of pytest,
pluggy and builtins by identity, and checks them before each test and at the end. The report must
carry a per-run token that the conftest reads from a pipe and closes before the solution is
imported. Any of these gives the status *harness access*: a failure, with no partial credit.
`tests/test_sandbox.py` has three exploits that scored *passed* before these checks (a stub that
turns `Function.runtest` into a no-op, the same patch made without naming pytest, and a report
file written by the solution). No stored solution trips a check: re-scoring every stored attempt
with them changed no status and no test count
([`results/sandbox_rescore.json`](../results/sandbox_rescore.json)).

## Validation

- **Every task is checked before any model runs** (`python -m minibench.validate`, also in CI).
  The reference passes all public and hidden tests. The given code of every fix-the-bug and
  refactor task fails. The public tests are a subset of the hidden ones, and every `>>>` example
  in a prompt gives the shown output (doctest). Three stubs with the reference's interface and no
  task logic must fail: one returns `None`, one returns an object that compares equal to
  anything, and one raises an exception that is a ValueError, TypeError, KeyError, IndexError,
  AttributeError, ZeroDivisionError and RuntimeError at once. All 29 tasks pass these checks
  ([`results/validation.json`](../results/validation.json)).
- **The stubs solve no task.** On average they pass 4.5% (`None`), 2.5% (always equal) and 0.0%
  (raise everything) of a task's hidden tests (`stub_mean_share_pct`), so the shares of hidden
  tests passed start near zero on average, but not on every task. The tests check result types,
  so an object that compares equal to anything fails too. About half of the `None` stub's 4.5%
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
  ([`results/type_check_rescore.json`](../results/type_check_rescore.json)), so no model's code
  had relied on the hole.
- **The harness has its own tests.** `python -m pytest -q -m "not slow"` (the CI set) covers
  pass@k against brute force, the bootstrap, code extraction, the streaming cut-off, every
  sandbox failure class and the three grading exploits, the generate-test-repair loop with a
  fake model, failed jobs and the Makefile loops, prompt versioning, offline re-scoring, the rule
  tags and the aggregation. `python -m pytest -q -m slow` adds two checks against a running
  model server (chat template, end of turn).
- **The stored outputs were audited** for harness faults before more compute was spent: code
  extraction, the early stop, the context limit, failed requests and the prompts against their
  tests. Five prompts were clarified as a result, and the tests were left unchanged
  ([audit.md](audit.md)).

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
([`results/throughput.json`](../results/throughput.json)): 18.0 and 13.2 (1.5B), 14.6 and 10.0
(3B), 11.7 and 6.8 (7B). This is a weak measurement, and no conclusion is drawn from it. Each
request generated only 96 tokens (`tokens_per_request`; the script's default is 128), and one
measurement per model is stored, taken on a machine shared with other jobs. There was no warm-up
of the parallel slots: the one warm-up request cached the prompt in one slot only, so the
4-request figure can include prompt evaluation on the other three. For the 7B the 4-request
total, 6.8 tokens per second, is below the 1-request rate of 11.7.

## Reproducing the results

| What | Command | Time (Apple M3 Pro, 3 threads) | Needs |
|---|---|---|---|
| The README's table, `results/summary.json`, `summary.md`, all figures in `docs/images/` | `python -m minibench.analyze` | 3 s | stored outputs in `results/` only |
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
committed numbers without a server, use the stored outputs as in the README's offline steps.

**Failed jobs and resuming.** A job whose request fails is skipped and logged as `jobs_failed` in
`run_meta.json`, and `minibench.run` then exits with an error. A rerun with the same tag resumes:
it skips the runs already in `samples.jsonl` whose prompt is unchanged (and, for greedy runs,
whose repair feedback is current). To regenerate a committed model from scratch, move
`results/<model>/` away first. The audit's server checks use llama-server's `/apply-template`,
`/tokenize` and `/completion`, and `python -m pytest -q -m slow` checks the chat template and
end of turn against a running server.

**Re-scoring offline.** `python -m minibench.rescore` runs every stored attempt, repair rounds
included, through the current tests and sandbox, with no server. It prints what would change and
exits with status 1 if anything would; only `--write` changes `samples.jsonl` and
`superseded.jsonl`, and `results/rescore.json` (the re-score after the prompt fixes) is never
overwritten. The time limits are wall-clock, so a result that differs from the stored one is run
twice more and counts as a change only if no rerun gives the stored result. It takes much longer
than `analyze` and is not needed to reproduce the tables.
