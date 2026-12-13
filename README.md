# coding-agent-minibench

A small benchmark for code-writing models that run on a laptop CPU. 29 Python tasks were
written for this repository: parsing, algorithms, data structures, numeric edge cases, class
design, bug fixes, refactoring under constraints and multi-function modules. Each task has a
prompt with examples, a reference solution, and hidden pytest tests. The harness talks to any
OpenAI-compatible endpoint, runs the model's code in a restricted subprocess, and records why
each attempt failed. An agent mode lets the model see the failures of the prompt's own examples
(never the hidden tests) and try again, up to two times.

All three models are 4-bit (Q4_K_M) GGUF files served by llama.cpp on 4 CPU threads of an
Apple M3 Pro, temperature 0. Raw output: `results/<model>/samples.jsonl` (every reply, the
extracted code and every test outcome); tables: [`results/summary.md`](results/summary.md).

| Model | Tasks run | Solved, single-shot | Solved, with repair | Hidden tests passed | Failing at most 2 hidden tests | Generation speed, 1 / 4 parallel requests |
|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | 29 | **1** (3 %, 0–10) | 1 (3 %) | 42 % | 2 | 21.0 / 18.3 tokens/s |
| Llama 3.2 3B Instruct | 13 | **1** (8 %, 0–23) | 1 (8 %) | 34 % | 0 | 16.3 / 13.3 tokens/s |
| Qwen2.5-Coder 7B Instruct | 29 | **5** (17 %, 3–31) | 5 (17 %) | 63 % | 5 | 4.9 / 4.5 tokens/s |

*Solved* means every hidden test passes. *With repair* allows up to two more rounds in which the
model sees the failures of the prompt's own examples. Intervals are 95 % bootstrap intervals over
the tasks run. **Only the greedy run was done**: the planned temperature-0.8 samples (n = 10, then
n = 5) did not fit in the time available on a shared machine, so there is no pass@k from samples
in these results, and the Llama 3.2 3B run was stopped after 13 of the 29 tasks (see
[Limitations](#limitations)).

## Figures

![Greedy hidden-test pass rate per model, single-shot and with repair](docs/images/pass_at_k.png)

![Greedy single-shot pass rate by task category, for the two models that ran all 29 tasks](docs/images/category_heatmap.png)

![Outcome of every greedy single-shot run, by failure type](docs/images/failure_types.png)

## What the numbers say

- **Few tasks are solved completely, by any model.** Qwen2.5-Coder 7B solves 5 of 29 tasks on the
  first try, Qwen2.5-Coder 1.5B 1 of 29, and Llama 3.2 3B 1 of the 13 tasks it ran. The tasks are
  short (one function or a small class), but each prompt states five to ten rules and the hidden
  tests check every one of them, so one missed rule fails the task. Size helps mostly in partial
  credit: the share of hidden tests passed rises from 42 % (1.5B) to 63 % (7B).
- **Most failures are near misses.** The 7B model's code passes 63 % of all hidden tests, and 5
  of its 24 failed tasks miss at most two tests. What fails is the rule the prompt states in words
  but does not show in an example: input validation, inputs that must not be shared or mutated,
  nesting deeper than the recursion limit, and a complexity requirement.
- **Repair from the prompt's examples fixed nothing.** The round-0 code failed the prompt's own
  examples in 17 of 29 tasks (7B), 23 of 29 (1.5B) and 10 of 13 (3B). Two repair rounds made the
  examples pass in none of them, for any model. At temperature 0 the Qwen models mostly return the
  same code, character for character, in all three rounds (7B: 11 of 17 tasks, 1.5B: 21 of 23);
  Llama rewrites its code in 8 of 10 tasks, but no rewrite passes. And where the examples passed
  but the hidden tests failed (7 tasks for the 7B), no repair was triggered at all: the examples
  show the main path, not the edge cases.
- **My difficulty labels did not predict success.** The 7B model solved 2 of 6 *hard* tasks (the
  shortest edit script, and the quadratic pair count rewritten with a grid) but 1 of 16 *medium*
  ones. It solved all three *refactor with constraints* tasks: when the given code already
  encodes the behaviour, the model only has to change its shape. Writing from a specification
  with many rules was the hard part.
- **Failure types.** Wrong answers and exceptions raised inside a test make up almost all
  failures (7B: 11 and 10 of 24; 1.5B: 11 and 15 of 28). Code that does not compile or fails
  at import is rare (one of each, both from the 1.5B), and no first reply hit the token limit.
  The models write runnable code; they miss rules.

**Five failures, read by hand** (Qwen2.5-Coder 7B, greedy):

1. `a01_build_stages`: the readiness check is inverted (`dep in available` instead of
   `not in`), so the acyclic example raises `CycleError`. Shown that error twice, the model
   rewrites how the cycle members are collected and keeps the inverted check.
2. `s01_parse_duration` (easy): uses `re` without `import re`. After the `NameError` it adds the
   import, but its parser splits on spaces and commas and matches each part against
   `^\d+[dhms]$`, which rejects `"1h30m"`, the first example in the prompt.
3. `a04_first_fit_decreasing` (easy): sums the item *names* in a bin instead of their sizes
   (`TypeError: int + str`). The first repair puts every item into one bin; the second goes back
   to the first version.
4. `d04_sparse_vector` (easy): `dot` and `+` loop over every index of the vector instead of the
   stored entries, so the test with two vectors of length 10^9 times out.
5. `c02_money`: validates the currency with `len(c) == 3 and c.isupper()`, which accepts `"E1R"`
   (`isupper()` ignores the digit).

**Systematic misses.** Some rules are missed by every model that ran the task. In
`b03_fix_merge_config` all three return a result that shares nested dicts with the input
(`test_result_shares_nothing_with_inputs`); in `d03_bimap` all three mishandle a duplicate value
(the map must reject it and stay unchanged); in `b02_fix_flatten` both Qwen models still recurse
and hit `RecursionError` at 10,000 levels (Llama times out). Exact decimal rounding
(`n03_round_to_step`, `c02_money`) fails for both Qwen models, with exceptions for the 1.5B and
wrong ties for the 7B. A model that writes the main path correctly but misses one of these rules
fails the task.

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

**Sampling.** The harness runs one greedy run (temperature 0) and *n* sampled runs per task at
temperature 0.8, top-p 0.95, a fixed seed per run (`--samples n`), breadth-first so that a run
stopped at a deadline (`--deadline HH:MM`) still has the same number of samples for every task.
For the committed results only greedy runs were done (see Limitations). pass@k uses the unbiased
estimator of Chen et al. (2021): with *n* samples of which *c* pass, pass@k = 1 − C(n−c, k) / C(n,
k), averaged over tasks; `minibench/passk.py` implements it and is tested, and `minibench.analyze`
reports pass@1, pass@5 and pass@10 whenever every task has at least that many samples. The 95 %
intervals are percentile bootstrap intervals over tasks (10,000 resamples), since the tasks, not
the samples, are the main source of uncertainty.

**Agent mode.** Round 0 is the model's answer to the prompt. If the code fails the public tests,
the model gets the failure (test name, exception type, message, at most three tests) and
answers again, up to two repair rounds. *Single-shot* scores round 0 on the hidden tests, *with
repair* scores the last round. The hidden tests are never shown, so the repair loop can only
use information the prompt already contained.

**Code extraction.** The last fenced Python block that defines every entry point; if no block
does, all Python blocks joined; with no fence, the whole reply if it compiles. Replies are
streamed and cut at the end of the first complete code block, so no tokens are spent on
explanations the harness would throw away.

**Sandbox.** Each test run gets a fresh temporary directory and a separate process:
`python -I -B -m pytest` with a minimal environment, CPU-time, file-size and open-file limits,
a wall-clock timeout that kills the whole process group, an import hook that allows only the
standard library, and a socket guard. On macOS the process also runs under `sandbox-exec` with
a profile that denies network access and allows file writes only inside its own directory. On
Linux, an unprivileged network namespace (`unshare -rn`) is used when the kernel allows it. A
`conftest.py` records every test outcome as JSON, and the run is classified as one of: passed,
wrong answer (an assertion failed), no error raised (the test expected an exception), exception
(the solution raised inside a test), timeout, syntax error, missing name, import error, error at
import, no code, or crash (the process died or exited before all tests ran).

## Validation

- `python -m minibench.validate` checks every task before any model is run: the reference
  passes all public and hidden tests, a stub in which every function returns `None` fails, the
  given code of every fix-the-bug and refactor task fails (otherwise there is nothing to fix),
  and the public tests are a subset of the hidden tests. All 29 tasks pass these checks
  ([`results/validation.json`](results/validation.json)); it also runs in CI.
- `python -m pytest -q` (45 tests, one to two minutes) covers pass@k against hand-computed and
  brute-force values, the bootstrap, code extraction (multiple blocks, test blocks, truncated
  replies, streaming cut-off), every sandbox failure class (including an infinite loop at
  import, a blocked network call, a blocked third-party import, `os._exit(0)` before the tests
  finish, 5 MB of output), the aggregation, and the task validation.
- The prompts' `>>>` examples were checked against the reference solutions with `doctest`;
  they agree. On this machine the sandbox also blocked a write outside its directory
  (`PermissionError`, file not created).

## Quick start

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                       # harness tests and task validation, no model needed
```

Serve a model (downloads the GGUF once into `~/models/<name>/`, pinned to a Hugging Face commit
and checked against its SHA-256, and starts llama.cpp's `llama-server` in Docker on
`127.0.0.1:8082` with 4 CPU threads and 4 parallel slots):

```bash
MODEL_NAME=qwen2.5-coder-1.5b ./scripts/serve_model.sh
python -m minibench.throughput --tag qwen2.5-coder-1.5b          # tokens/s, results/throughput.json
python -m minibench.run --tag qwen2.5-coder-1.5b --samples 5     # results/qwen2.5-coder-1.5b/
docker stop minibench-llm
python -m minibench.analyze                                       # results/summary.*, docs/images/
```

`make all` does this for the three models in turn. Any OpenAI-compatible server works: set
`LLM_URL`. A rerun of `minibench.run` with the same tag skips the runs already in
`samples.jsonl`.

## Layout

```
tasks/<id>/            prompt.md, reference.py, test_public.py, test_hidden.py, task.json (+ given.py)
minibench/
  tasks.py             loads and checks tasks, builds the None-returning stub
  validate.py          reference passes, stub and given code fail -> results/validation.json
  sandbox.py           restricted pytest run and failure classification
  extract.py           finds the code in a reply
  client.py            OpenAI-compatible client, streaming with early stop
  prompts.py           system prompt and repair feedback (public tests only)
  run.py               greedy + sampled runs with repair rounds -> results/<model>/samples.jsonl
  passk.py             unbiased pass@k and bootstrap intervals
  analyze.py           tables (results/summary.json, summary.md) and figures
  throughput.py        tokens per second before a run -> results/throughput.json
scripts/serve_model.sh pinned model download and llama-server in Docker
tests/                 harness tests (no model needed)
```

## Limitations

- **Greedy runs only; no sampled pass@k; the 3B model is incomplete.** The plan was n = 10 samples
  per task at temperature 0.8 for every model (pass@1, pass@5, pass@10), reduced to n = 5 when
  time ran short. The runs shared an 11-core machine with other jobs (load average 7 to 37) and
  had a fixed deadline. With 4 parallel requests the server generated 18.3 (1.5B), 13.3 (3B) and
  4.5 (7B) tokens per second in total, and one greedy pass over the 29 tasks with repair rounds
  took 16 minutes for the 1.5B and 33 minutes for the 7B model. No sampled round was started for
  any model, so only greedy results are reported, and the Llama 3.2 3B greedy run was stopped at
  the deadline after 13 of 29 tasks; its numbers are over those tasks only and are not comparable
  task for task with the other two. The sampling, pass@k and bootstrap code is in place and
  tested; `make all SAMPLES=5` produces the missing numbers on a quieter machine.
- **29 tasks (13 for the 3B model), one run each.** One task is 3.4 points, and the 95 % intervals
  are about 30 points wide. Only large differences between models are meaningful; per-category
  numbers rest on three to five tasks each and are anecdotes, not measurements.
- **Difficulty and category are my own labels**, assigned before any model was run. They were
  not calibrated against human solve rates.
- **Contamination.** The prompts, reference solutions and tests are original, written for this
  repository, and are not in any public dataset. The underlying ideas are not new: binary
  search, ring buffers, Welford's variance, semantic-version ordering and bin packing are all
  over public code, so the models have seen similar code. What the benchmark measures is
  whether a model follows a precise specification with its edge cases, more than whether it can
  invent an algorithm.
- **The sandbox is a guard against accidents, not against an adversary.** It is a restricted
  subprocess, not a container: Docker with `--network none` was not used, because that needs a
  Python image and only the llama.cpp image was in scope for this machine. On macOS the memory
  limit (`RLIMIT_AS`) is not enforced, and `sandbox-exec` is deprecated by Apple (it still works
  on macOS 15). On Linux the network namespace needs unprivileged user namespaces; without them
  only the in-process socket guard remains (the tests pass in either mode).
- **4-bit models on a CPU.** All three models are Q4_K_M quantisations served by llama.cpp.
  Full-precision weights, a GPU server or a larger token budget may score differently. The
  harness stops reading at the end of the first complete code block; a model that would have
  written a corrected second block is cut off.
- **Throughput numbers** in `results/throughput.json` were measured under the same machine load
  and are only useful to compare the three models with each other.

## Models and licences

| Model | File (Q4_K_M GGUF) | Size | Source (pinned commit) | Licence |
|---|---|---|---|---|
| Qwen2.5-Coder 1.5B Instruct | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | 1.1 GB | [Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) `f86cb2c` | Apache-2.0 |
| Llama 3.2 3B Instruct | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2.0 GB | [bartowski/Llama-3.2-3B-Instruct-GGUF](https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF) `5ab33fa` | Llama 3.2 Community License |
| Qwen2.5-Coder 7B Instruct | `qwen2.5-coder-7b-instruct-q4_k_m.gguf` | 4.7 GB | [Qwen/Qwen2.5-Coder-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) `13fb94b` | Apache-2.0 |

The weights are downloaded by `scripts/serve_model.sh` and are not part of this repository.
Inference: llama.cpp `llama-server` (MIT), Docker image
`ghcr.io/ggml-org/llama.cpp` pinned by digest in the script.

The pass@k estimator follows M. Chen et al., *Evaluating Large Language Models Trained on Code*,
arXiv:2107.03374, 2021. The tasks and tests are original to this repository and are not taken
from HumanEval, MBPP, LeetCode or APPS.

## License

MIT, see [LICENSE](LICENSE). This covers the harness and the tasks.
