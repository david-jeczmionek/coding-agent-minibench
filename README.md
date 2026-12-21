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

## Results

- **Few tasks are solved completely.** Qwen2.5-Coder 7B solves 7 of 29 with greedy decoding
  (24.1%, CI 10.3-41.4); the 1.5B model and Llama 3.2 3B one each (3.4%, CI 0.0-10.3). Partial
  credit separates them more: the 7B passes 67.8% of the hidden tests (CI 55.9-78.8), the others
  41.6% (32.7-51.0) and 40.6% (31.2-50.0). Counting only the tests above what a stub with no task
  logic passes on each task (a stub that returns `None` passes 13 of the 20 hidden tests of
  m03_log_summary), the shares are 65.5%, 40.0% and 37.3%. Paired by task, the 7B is ahead of
  each smaller model in tasks solved (+20.7 points, interval 6.9 to 37.9, against either) and in
  hidden tests passed; the 1.5B and 3B models cannot be told apart.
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

**How it works.** Each task has a prompt with one to five `>>>` examples, a reference solution,
public tests built from the examples and hidden tests (10 to 39 per task) for the rules the
prompt states. Every hidden test is tagged with the kind of rule it checks. Per model and task
there is one greedy run (temperature 0) with up to two repair rounds that show the model its
failing public tests, plus sampled runs at T = 0.8 and at T = 0.2, scored single-shot. The
model's code runs in a restricted subprocess (CPU-time, file and network limits; `sandbox-exec`
on macOS). The grading checks stop code that patches pytest from inside the process.

**More detail.** [docs/failures.md](docs/failures.md): solved tasks and near misses, greedy
against sampled runs, rule kinds, repair rounds, how the code fails, and failures read by hand.
[docs/method.md](docs/method.md): tasks, runs, scoring, sandbox, validation, where the records
come from (with throughput) and how long each step takes. [docs/audit.md](docs/audit.md): the
audit of the harness against the stored outputs.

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
by default) and stops at the first failed step. Any OpenAI-compatible server works for
`minibench.run`: set `LLM_URL`. The time of every step, failed jobs and resuming, and offline
re-scoring are in [docs/method.md](docs/method.md#reproducing-the-results).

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
  numbers are in [docs/method.md](docs/method.md#data-and-runs), reported as measured; they
  support no conclusion.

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
