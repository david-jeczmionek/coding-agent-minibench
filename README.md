# coding-agent-minibench

[![CI](https://github.com/david-jeczmionek/coding-agent-minibench/actions/workflows/ci.yml/badge.svg)](https://github.com/david-jeczmionek/coding-agent-minibench/actions/workflows/ci.yml)

A small benchmark for code-writing models that run on a laptop CPU. It has 29 original Python tasks (parsing, algorithms, data structures, numeric edge cases, class design, bug fixes, refactoring under constraints, multi-function modules), each with a prompt, a reference solution and hidden pytest tests (490 in total). The harness talks to any OpenAI-compatible endpoint, runs the model's code in a restricted subprocess and records why each attempt fails. Three 4-bit (Q4_K_M) models were run through llama.cpp on an Apple M3 Pro: no model solves more than 7 of the 29 tasks (24%) with greedy decoding, and an agent loop that shows the model its failing prompt examples fixed no task.

| Model | Greedy solved (of 29) | Hidden tests passed, greedy | Samples per task (n) | pass@1, T = 0.8 | pass@3, T = 0.8 | pass@5, T = 0.8 |
|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | 1 (3.4%, CI 0.0-10.3) | 41.6% | 5 | 2.1% (0.0-5.5) | 5.2% (0.0-13.4) | 6.9% (0.0-17.2) |
| Llama 3.2 3B Instruct | 1 (3.4%, CI 0.0-10.3) | 40.6% | 3 | 3.4% (0.0-9.2) | 6.9% (0.0-17.2) | not run |
| Qwen2.5-Coder 7B Instruct | 7 (24.1%, CI 10.3-41.4) | 67.8% | 3 | 10.3% (3.4-19.5) | 20.7% (6.9-37.9) | not run |

*Solved* means every hidden test passes. Intervals are 95% percentile bootstrap intervals over the 29 tasks (10,000 resamples). Greedy results are scored on the first reply (single-shot); the sampled runs are scored single-shot too. Source: [`results/summary.json`](results/summary.json), tables in [`results/summary.md`](results/summary.md).

![Share of tasks solved per model and scoring rule, with 95% bootstrap intervals](docs/images/pass_at_k.png)

*Look at the greedy bars against pass@1: the 7B model solves 7 tasks greedily but a single sample at temperature 0.8 solves only 10%. Intervals are wide; only the 7B against the two smaller models is a clear difference.*

Why the sample counts differ: the plan was n = 5 for every model. With the compute budget on a shared machine, the 7B model got n = 3. Llama 3.2 3B was meant to run n = 5 after n = 3, but its llama.cpp server crashed before that step (the run timed out waiting for it), so it stays at n = 3; 15 sample jobs that failed during the crash were rerun and completed, so n = 3 is complete for every task. Every sampled run is scored single-shot (round 0 only), because the repair loop fixed no task in any greedy run (see below), so repair on samples would have cost compute for no change. pass@5 therefore exists for the 1.5B model only.

## What the numbers say

- **Few tasks are solved completely.** The 7B model solves 7 of 29 greedily (a01 `build_stages`, a03 `edit_script`, a04 `first_fit_decreasing`, b01, r01, r02, r03), the 1.5B model one (r03_unit_registry) and the 3B model one (b01_fix_lower_bound). Each prompt states five to ten rules and the hidden tests check every one, so a single missed rule fails the task. Size mostly buys partial credit: hidden tests passed rise from 41.6% (1.5B) and 40.6% (3B) to 67.8% (7B).
- **Greedy overstates what sampling delivers.** At temperature 0.8 the 7B model passes 9 of 87 single-shot runs (pass@1 10.3%); three of its seven greedy-solved tasks (a01, a03, a04) pass in none of their 3 samples. Only 6 tasks are solved by at least one of its samples. For the 1.5B model the numbers are 3 of 145 runs and 2 tasks, for the 3B model 3 of 87 runs and 2 tasks.
- **Repair from the prompt's examples fixed nothing.** In the greedy runs the round-0 code failed the prompt's own examples in 15 of 29 tasks (7B), 22 (1.5B) and 25 (3B). Two repair rounds made the examples pass in none of them. Where the code was resubmitted unchanged in every round: 12 of 15 (7B), 20 of 22 (1.5B), 9 of 25 (3B); Llama rewrites its code more often, but no rewrite passes. Where the examples passed but the hidden tests failed (7 tasks for the 7B), no repair was triggered: the examples show the main path, not the edge cases.
- **Near misses exist but are a minority.** Six 7B tasks fail at most two hidden tests (b02, b03, c03, d01, d03, d04), two for the 1.5B and one for the 3B. What fails is a rule the prompt states in words and does not show in an example: input validation, results that must not share state with the inputs, nesting deeper than the recursion limit, operation cost.
- **Difficulty labels did not predict success.** The 7B model solved 2 of 6 hard tasks and 3 of 7 easy ones but 2 of 16 medium ones (greedy). The labels were my own, set before any model ran. It solved all three refactor-with-constraints tasks greedily (`results/summary.json`, `by_category`): when the given code already encodes the behaviour, the model only changes its shape.
- **Failure types** (all single-shot runs, `results/summary.json`): wrong answers and exceptions inside a test are most failures (7B: 43 and 45 of 100 failing runs, 1.5B: 69 and 76 of 170). Code that does not compile or fails at import is at most 11% of the failing runs (1.5B: 18 of 170), and one Llama reply (of 116 runs) hit the token limit. So the code almost always loads, and then gives a wrong answer or raises inside a test; the most common exception is ValueError for every model (`single_shot_exception_types`; 1.5B: 19 of 76, then AttributeError and TypeError with 15 each; 3B: 17 of 47, then TypeError with 13; 7B: 16 of 45, then TypeError with 7).

![Greedy single-shot pass rate by task category and model](docs/images/category_heatmap.png)

*Each cell is 3 to 5 tasks, so a cell moves by 20 to 33 points per task. Treat the category view as anecdote.*

![Outcome of every single-shot run on the hidden tests, by first failure reason](docs/images/failure_types.png)

*Every single-shot run (greedy round 0 plus the samples), by its first failure reason. Wrong
answers and exceptions dominate for all three models; Qwen2.5-Coder 7B passes 14% of its runs.*

**Four failures, read by hand** (Qwen2.5-Coder 7B, greedy, round 0):

1. `s01_parse_duration` (easy): uses `re` without `import re`, so every test fails with `NameError`. It also splits on spaces and commas and matches each part with `^\d+[dhms]$`, which rejects `"1h30m"`, the first example in the prompt. The repair rounds do not change the outcome.
2. `d04_sparse_vector` (easy): passes 13 of 15 hidden tests. `dot` sums over `range(len(self))`, so the test with two vectors of length 10^9 hits the time limit, although the prompt now says the cost must depend on stored entries only. The constructor also accepts out-of-range indices (it drops them) where an `IndexError` is required.
3. `c02_money`: validates the currency with `len(c) == 3 and c.isupper()`, which accepts `"E1R"` (`isupper()` ignores the digit), and the class is not immutable (assigning an attribute raises nothing).
4. `a05_greedy_cover`: the loop `while covered != target` adds every cell of a chosen scene to `covered`, including cells outside the target, so it never terminates when a scene covers more than the target, and the run ends at the 10 s test limit (`timeout`). It was first labelled `crash`: the time limit interrupted the loop where Python records no line number, and pytest stopped with an internal error while formatting the traceback. The harness now classifies that as a timeout (`tests/test_sandbox.py`), and this record was re-scored.

**Systematic misses.** Some rules are missed by every model. `b03_fix_merge_config`: all three return a result that shares nested dicts with the inputs. `d03_bimap`: all three mishandle a duplicate value (the map must reject it and stay unchanged). `b02_fix_flatten`: both Qwen models recurse and hit `RecursionError` (the 7B only on the 10,000-level test, the 1.5B on 5 of the 10 tests, both prompt examples among them), Llama times out. Exact decimal rounding (`n03_round_to_step`, `c02_money`) fails for all three models.

## Method

**Tasks.** Every task lives in `tasks/<id>/`: `prompt.md` (what the model sees, with one to five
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

**Runs.** Per model and task: one greedy run (temperature 0) with up to two repair rounds, and
*n* runs at temperature 0.8, top-p 0.95, a fixed seed per run, scored single-shot (round 0 only;
see Limitations for why). Sampled runs of one task go to one worker in a row (`--order task`), so
they reach the same server slot and reuse its cached prompt: on a CPU, evaluating a 500-token
prompt again costs about as much as writing the reply. pass@k uses the unbiased estimator of Chen
et al. (2021): with *n* samples of which *c* pass, pass@k = 1 − C(n−c, k) / C(n, k), averaged over
tasks (`minibench/passk.py`, tested against brute-force enumeration). The 95 % intervals are
percentile bootstrap intervals over tasks (10,000 resamples), since the tasks, not the samples,
are the main source of uncertainty. Every record stores a hash of the prompt it was generated
from; when a prompt changes, the old records stop counting and the runner regenerates them.

**Agent mode (greedy run).** Round 0 is the model's answer to the prompt. If the code fails the
public tests, the model gets the failure (test name, exception type, message, at most three tests)
and answers again, up to two repair rounds. *Single-shot* scores round 0 on the hidden tests,
*with repair* scores the last round. The hidden tests are never shown, so the repair loop can only
use information the prompt already contained.

**Code extraction.** Fences are parsed line by line, close to CommonMark: a block ends at a line
of bare backticks indented at most three spaces more than the opening fence, so a fenced `>>>`
example inside a docstring stays part of the code. The solution is the last Python block that
defines every entry point and compiles; failing that, the last that defines every entry point; if
none does, all Python blocks joined; with no fence, the whole reply if it compiles. Replies are
streamed and cut once a closed block defines every entry point and compiles, so no tokens are
spent on text the harness would throw away (the server-side audit below checks that nothing
useful came after the cut).

**Sandbox.** Each test run gets a fresh temporary directory and a separate process: pytest under
`python -I -B` with a minimal environment, CPU-time, file-size and open-file limits, an
import hook that allows only the standard library, and a socket guard. The task's time limit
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

**Grading code that runs in the same process.** The hidden tests call the solution directly (they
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
([`results/sandbox_rescore.json`](results/sandbox_rescore.json)).

## Data and runs

| Model | Greedy records | Sampled records | n | Where the records come from |
|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | 29 | 145 | 5 | greedy 24 first session + 5 regenerated; samples one session |
| Llama 3.2 3B | 29 | 87 | 3 | greedy 10 first session + 19 new; samples in two sessions (72 jobs, then the 15 that failed in the crash) |
| Qwen2.5-Coder 7B | 29 | 87 | 3 | greedy 24 first session + 5 regenerated; samples one session |

Run logs per model are in `results/<model>/run_meta.json` (dates, wall time, threads, server build); the first session of Llama 3.2 3B, which produced 10 of its greedy records, is not in its log. All sampled runs and the regenerated greedy runs used 3 CPU threads, 4 parallel slots and a 1,024-token reply cap; throughput (tokens per second, all slots together, 1 / 4 parallel requests, [`results/throughput.json`](results/throughput.json)): 18.0 / 13.2 (1.5B), 14.6 / 10.0 (3B), 11.7 / 6.8 (7B). The warm-up request caches the prompt in one slot only, so the 4-request figure can include prompt evaluation on the other three slots and is a lower bound on decoding speed.

## Validation

- `python -m minibench.validate` checks every task before any model is run: the reference
  passes all public and hidden tests; three stubs with the reference's interface and no task
  logic fail (every function returns `None`; every function returns an object that compares
  equal to anything; every function raises one exception that is a ValueError, TypeError,
  KeyError, IndexError, AttributeError, ZeroDivisionError and RuntimeError at once); the given
  code of every fix-the-bug and refactor task fails (otherwise there is nothing to fix); the
  public tests are a subset of the hidden tests; and every `>>>` example in the prompt gives the
  shown output when run against the reference (doctest). All 29 tasks pass these checks
  ([`results/validation.json`](results/validation.json)); it also runs in CI.
- The stubs solve no task. On average they pass 4.5% (`None`), 2.5% (always equal) and 0.0%
  (raise everything) of a task's hidden tests (`stub_mean_share_pct`), so the hidden-test
  shares in the table above start near zero. About half of the `None` stub's 4.5% is
  m03_log_summary, where it passes 13 of 20 tests (they check that a malformed line gives
  `None`). The hidden
  tests compare results with `same(result, expected)`, which also checks the type at every
  level (int and float count as one type, set and frozenset too), and check exceptions with
  `raises_only`, which rejects an exception that is also an unrelated standard error; a test in
  `tests/test_tasks.py` keeps every hidden test file free of bare `==` asserts and bare
  `pytest.raises`. Re-scoring every stored attempt with these tests changed no status and no
  test count ([`results/type_check_rescore.json`](results/type_check_rescore.json)): no model's
  code relied on such an object, so the published scores stand and the hole is closed for the
  next model.
- `python -m pytest -q -m "not slow"` (the CI set) covers pass@k
  against hand-computed and brute-force values, the bootstrap, code extraction (multiple blocks,
  test blocks, truncated replies, fences inside docstrings, fences in list items, blocks that do
  not compile), the streaming cut-off and token counts, every sandbox failure class (including an
  infinite loop at import, a hang in one test that must not erase the tests before it, a blocked
  network call, a blocked third-party import, `os._exit(0)` before the tests finish, 5 MB of
  output, the three grading exploits), the standard-library modules a solution may use, the agent
  loop with a fake model, failed jobs and the `make run` loop, prompt versioning, offline
  re-scoring, the aggregation, and the task validation.
  `python -m pytest -q -m slow` adds two checks against a running model server (chat template,
  end of turn).

### Harness audit

Before any new compute was spent, the existing greedy outputs were checked for harness faults
that would lower the scores for reasons other than the model. `python -m minibench.audit` (offline)
and `python -m minibench.audit --serving <model>` (against the server) write
[`results/harness_audit.json`](results/harness_audit.json).

| Check | Result | Fix |
|---|---|---|
| Every reference solution, wrapped like a reply (a bare block; prose, block, explanation and a second usage block), streamed in 3-character pieces through the early stop, extracted and run | 29 / 29 pass, extracted code identical to the reference | - |
| Re-extract all 567 stored replies (every round of every run, three models) with other rules: first, last, longest block, all blocks joined | 566 replies hold exactly one Python block (one 1.5B reply has none); 3 have prose before the block; no rule gives different code, so no case where another rule would pass | - |
| Does the stop at the first complete block cut anything off? The server continued each greedy round-0 reply from the cut (deterministic at temperature 0) | all 29 replies per model ended with the end-of-sequence token on the first generated token, and none had a second Python block; no alternative rule changes any outcome | - |
| A fenced `>>>` example inside a docstring | latent bug: the regex closed the block at the docstring's fence, and the stream stopped there, leaving code that does not compile. It did not occur in the stored replies | line-based CommonMark fence parser; the stop also requires the block to compile (tests in `tests/test_extract.py`) |
| Standard-library modules a solution may use (typing, dataclasses, functools, itertools, collections, heapq, bisect, re, math, fractions, decimal, json, string, enum, abc, datetime, statistics, unicodedata, copy, random, deep recursion with a raised limit, asyncio) under the import hook, socket guard and `sandbox-exec` | all pass | test in `tests/test_sandbox.py` |
| Failures labelled ImportError, ModuleNotFoundError, PermissionError or OSError | 50 test results across the three models carry these labels (all records, including superseded ones). All but two sample runs are errors in the model's code (for example `Iterable` used without import in `m03`). The two exceptions import `numpy` (3B, `n02`, sample 1) and `Levenshtein` (7B, `a03`, sample 2); the prompts say standard library only and the import hook blocks them as intended | - |
| A hang in one test | the whole process was killed and every test counted as failed: 0 of 15 hidden tests for the 7B's `d04` although it passed 13 of the others, so partial credit was understated (not the solved count) | the time limit is enforced inside the process; tests before the hang keep their result (tests in `tests/test_sandbox.py`) |
| Hidden tests the 7B failed (first greedy run) vs the prompt | 5 tasks test behaviour the prompt did not state (list below); the other failing tests check stated rules | prompts fixed, tasks re-validated, affected records regenerated |
| Chat template, system prompt, end of turn | the server's template ends a turn with `<|im_end|>` (Qwen) or `<|eot_id|>` (Llama); the rendered prompt contains the system and task prompts | - |
| Context and token limit | the longest conversation sent (last repair round) was 2,448 tokens (Llama), and with the 1,024-token reply budget it fits the 4,096 tokens per slot. One Llama reply ended with `finish_reason = length`; 3 of the 7B's replies came within 10% of the 768-token cap used in the first session (longest 739) | `max_tokens` raised to 1024 |
| A failed HTTP request | ended the whole run and lost the jobs in flight | the job is skipped and left for a rerun (test in `tests/test_run.py`) |
| Prompt tokens | not recorded for streamed replies (`null` in every record) | read from llama-server's per-chunk timings |

The five prompts that stated less than their tests check were clarified; **the tests were not changed**:

| Task | Sentence added to the prompt |
|---|---|
| `a01_build_stages` | `deps` is not modified; dependency chains can be longer than Python's recursion limit (for example 1,500 packages). |
| `a04_first_fit_decreasing` | `items` is not modified. |
| `a05_greedy_cover` | Neither `target` nor `scenes` is modified. |
| `d04_sparse_vector` | The cost of every operation depends on the number of stored entries, not on `length`: a vector can be 10^9 long. |
| `n03_round_to_step` | Whitespace around a string `value` or `step` is ignored. |

Every record stores a hash of its prompt. The records of these five tasks that were generated from the old prompts (5 per model for the 1.5B and 7B; 3 for the 3B, which had run 13 tasks) were moved to `results/<model>/superseded.jsonl` and regenerated; they no longer count. [`results/rescore.json`](results/rescore.json) lists what was superseded. The other greedy records (24 per model for 1.5B and 7B, 10 for 3B) come from the first session (4 CPU threads, reply cap 768 tokens); their prompts and tests are unchanged and a re-score with the current sandbox changed no outcome (`changed: {}`). The same review also kept tests that check stated rules (`spec_review.checked_and_kept` in the audit file). The reference solutions pass 29 of 29 after the changes.

## Quick start

**Prerequisites.** Python 3.11, which CI and the committed outputs use (`python3 --version`; the
system Python on older macOS and Linux images is often 3.8 to 3.10, which fails at `pip install`). Tested on macOS 15 (Apple M3
Pro) and, in CI, `ubuntu-latest`; the sandbox uses `sandbox-exec` on macOS and `unshare` on Linux
when available. The offline steps need no GPU, no credentials, no Docker and no downloads except
the PyPI packages in `requirements.txt` (httpx, matplotlib, pytest and their dependencies, all
pinned to exact versions), under 1 GB of disk
and 2 GB of RAM. Running a model additionally needs Docker (3 CPUs; the committed runs used a
Docker VM with 8.3 GB memory), `curl`, `shasum`, 1.1 to 4.7 GB of disk per model in `~/models/`
and a network connection for the one-time download. No account or token is needed: the model
files are public.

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
| Everything, from the model download to the figures | `make all` | more than 10,384 s of generation for the three models (the sum of `wall_seconds` in `results/*/run_meta.json`, which lacks Llama's first session), plus audit and throughput | Docker, 7.8 GB of model files, network |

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
python -m minibench.throughput --tag qwen2.5-coder-1.5b            # tokens/s -> results/throughput.json
python -m minibench.run --tag qwen2.5-coder-1.5b --samples 0       # greedy run with repair rounds
python -m minibench.audit --serving qwen2.5-coder-1.5b             # chat template, context, continuation
python -m minibench.run --tag qwen2.5-coder-1.5b --no-greedy --samples 5 --sample-repair-rounds 0 --order task
docker stop minibench-llm
python -m minibench.analyze
```

Model names for `MODEL_NAME` and `--tag`: `qwen2.5-coder-1.5b`, `llama-3.2-3b`, `qwen2.5-coder-7b`.
`make all` does this for the three models in turn (`SAMPLES=5 SAMPLES_7B=3` by default) and
stops at the first failed step. A job whose request fails is skipped and logged as
`jobs_failed` in `run_meta.json`, and `minibench.run` then exits with an error. A rerun of
`minibench.run` with the same tag resumes: it skips the runs already in `samples.jsonl` whose
prompt is unchanged. To regenerate a committed model from scratch, move `results/<model>/` away first. Any OpenAI-compatible
server works for `minibench.run`: set `LLM_URL` (the audit's server checks use llama-server's
`/apply-template`, `/tokenize` and `/completion`).
`python -m minibench.rescore` re-scores the stored code with the current tests and sandbox, no
server needed: it runs every stored attempt (including every repair round) through the sandbox
again, prints what would change and exits with status 1 if anything would. It writes nothing
unless given `--write` (which updates `samples.jsonl` and `superseded.jsonl`); `results/rescore.json`,
the record of the re-score after the prompt fixes, is never overwritten. It takes much longer
than `analyze` and is not needed to reproduce the tables. The time limits are wall-clock, so a
process that stalls once can turn a fast run into a timeout; a result that differs from the stored
one is therefore run twice more and counts as a change only if no rerun gives the stored result. `python -m pytest -q -m slow` checks
the chat template and end of turn against a running server.

## Repository layout

```text
tasks/<id>/            prompt.md, reference.py, test_public.py, test_hidden.py, task.json (+ given.py)
minibench/
  tasks.py             loads and checks tasks, builds the None-returning stub
  validate.py          reference passes, stubs and given code fail, prompt examples -> results/validation.json
  sandbox.py           restricted pytest run, in-process time limit, failure classification
  extract.py           Markdown fence parser, finds the code in a reply, streaming stop rule
  client.py            OpenAI-compatible client, streaming with early stop, token counts
  prompts.py           system prompt and repair feedback (public tests only)
  run.py               greedy + sampled runs with repair rounds -> results/<model>/samples.jsonl
  rescore.py           re-scores stored code offline (a check unless --write), supersedes stale records
  audit.py             harness audit (offline and against the server) -> results/harness_audit.json
  passk.py             unbiased pass@k and bootstrap intervals
  analyze.py           tables (results/summary.json, summary.md) and figures
  throughput.py        tokens per second before a run -> results/throughput.json
  jsonl.py             reader for the JSON-lines result files
results/<model>/       samples.jsonl (current records), superseded.jsonl (replaced after a prompt fix), run_meta.json
scripts/serve_model.sh pinned model download and llama-server in Docker
tests/                 harness tests (test_serving.py needs a model server and is marked slow)
```

## Limitations

- **Small n, uneven n.** n is 5 for the 1.5B model and 3 for the other two (compute budget; for Llama also the server crash). pass@5 exists only for the 1.5B model. With n = 3 and 29 tasks, pass@3 for the 3B and 7B models rests on at most 87 runs, and the intervals are wide (7B pass@3: 6.9-37.9%).
- **29 tasks, so one task is 3.4 points.** The 95% intervals are 17 to 31 points wide. Only the gap between the 7B model and the two smaller ones is more than noise; the 1.5B and 3B models are indistinguishable. Per-category numbers rest on three to five tasks each.
- **The audit changed the benchmark after seeing results.** The five prompt clarifications were written after reading the failures of the first 7B greedy run, so the tasks are no longer fully blind to that model. The tests are unchanged, and the first session's records for those tasks were replaced, not kept.
- **Mixed settings in the greedy records.** 24 of 29 greedy records for the 1.5B and 7B models (10 for the 3B) come from the first session (4 threads, 768-token cap) and the rest from later sessions (3 threads, 1,024 tokens). No reply in the first session reached the cap, so the outputs are unaffected as far as the audit shows; thread count can change floating-point results slightly, and this was not tested.
- **Repair was tested on greedy runs only,** with feedback from the prompt's own examples. Feedback from the hidden tests, a larger model or a different prompt may behave differently. Sample runs were not repaired.
- **Difficulty and category are my own labels,** set before any model ran and not calibrated against human solve rates.
- **Contamination.** The prompts, reference solutions and tests are original and not in a public dataset, but the ideas (binary search, ring buffers, Welford's variance, semantic-version ordering, bin packing) are common in public code. The benchmark measures following a precise specification with its edge cases more than inventing an algorithm.
- **The sandbox is a guard against accidents, not against an adversary.** It is a restricted subprocess, not a container. The grading checks stop the obvious ways to game pytest from inside the process, but code written to defeat them could still succeed, because the solution and the tests share one interpreter. On macOS the memory limit (`RLIMIT_AS`) is not enforced and `sandbox-exec` is deprecated by Apple. On Linux the network namespace needs unprivileged user namespaces; without them only the in-process socket guard remains.
- **4-bit models on a CPU.** All models are Q4_K_M quantisations served by llama.cpp. Full-precision weights or a GPU server may score differently. The harness stops reading when a code block that defines every entry point and compiles is closed; the audit found no reply where continuing would have changed the outcome.
- **Throughput numbers** were measured under shared-machine load and are only useful to compare the three models with each other.

## Data sources and licences

| Model | File (Q4_K_M GGUF) | Size | Source (pinned commit) | Licence |
|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | 1.1 GB | [Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) `f86cb2c` | Apache-2.0 |
| Llama 3.2 3B Instruct | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2.0 GB | [bartowski/Llama-3.2-3B-Instruct-GGUF](https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF) `5ab33fa` | Llama 3.2 Community License |
| Qwen2.5-Coder 7B Instruct | `qwen2.5-coder-7b-instruct-q4_k_m.gguf` | 4.7 GB | [Qwen/Qwen2.5-Coder-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) `13fb94b` | Apache-2.0 |

The weights are downloaded by `scripts/serve_model.sh` and are not part of this repository. Inference: llama.cpp `llama-server` (MIT), Docker image `ghcr.io/ggml-org/llama.cpp` pinned by digest in the script.

The pass@k estimator follows M. Chen et al., *Evaluating Large Language Models Trained on Code*, arXiv:2107.03374, 2021. The tasks and tests are original to this repository and are not taken from HumanEval, MBPP, LeetCode or APPS.

## Licence

MIT, see [LICENSE](LICENSE).
