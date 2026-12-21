# Method

How the tasks are built, how a model is run and scored, and how the sandbox grades code that runs in the same process as its tests. The README has the results.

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

Per model and task: one greedy run (temperature 0) with up to two repair rounds, and
*n* runs at temperature 0.8, top-p 0.95, a fixed seed per run, scored single-shot (round 0 only;
see the README's Limitations for why). A second set of 3 runs per task at temperature 0.2
(`make run-low-temperature`, records in `results/<model>-t0.2/`) separates what sampling costs
from what the temperature costs. Sampled runs of one task go to one worker in a row (`--order task`), so
they reach the same server slot and reuse its cached prompt: on a CPU, evaluating a 500-token
prompt again costs about as much as writing the reply. pass@k uses the unbiased estimator of Chen
et al. (2021): with *n* samples of which *c* pass, pass@k = 1 − C(n−c, k) / C(n, k), averaged over
tasks (`minibench/passk.py`, tested against brute-force enumeration). The 95 % intervals are
percentile bootstrap intervals over tasks (10,000 resamples), since the tasks, not the samples,
are the main source of uncertainty. Every record stores a hash of the prompt it was generated
from; when a prompt changes, the old records stop counting and the runner regenerates them.

## Rule kinds

Every hidden test function is tagged in `task.json` (`test_rules`) with the kind of prompt rule
it checks: *example* (one of the prompt's worked examples; these are the public tests), *main
behaviour* (ordinary input), *edge case* (empty input, ties, boundaries), *invalid input* (the
error the prompt asks for), *no mutation* (inputs unchanged, results share nothing with them, or
an immutable object), *types and precision* (result type, exact arithmetic, rounding) and
*scale* (large or deeply nested input within the time limit). `python -m minibench.analyze`
reports, per kind, the share of test functions that pass in every case, over the single-shot
runs in which every test ran (a run that does not compile or times out says nothing about a
single rule). A test in `tests/test_tasks.py` checks that every hidden test function has exactly
one tag and that the *example* tags are the public tests.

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

Fences are parsed line by line, close to CommonMark: a block ends at a line
of bare backticks indented at most three spaces more than the opening fence, so a fenced `>>>`
example inside a docstring stays part of the code. The solution is the last Python block that
defines every entry point and compiles; failing that, the last that defines every entry point; if
none does, all Python blocks joined; with no fence, the whole reply if it compiles. Replies are
streamed and cut once a closed block defines every entry point and compiles, so no tokens are
spent on text the harness would throw away (the server-side audit below checks that nothing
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
