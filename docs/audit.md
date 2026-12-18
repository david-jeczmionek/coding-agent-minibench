# Harness audit

Before any new compute was spent, the existing greedy outputs were checked for harness faults
that would lower the scores for reasons other than the model. `python -m minibench.audit` (offline)
and `python -m minibench.audit --serving <model>` (against the server) write
[`results/harness_audit.json`](../results/harness_audit.json).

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
| Context and token limit | the longest conversation sent (a last repair round with the v2 feedback) is 2,660 tokens (Llama), and with the 1,024-token reply budget it fits 4,096 tokens per slot (the v2 rerun had 8,192). One Llama reply ended with `finish_reason = length`; 3 of the 7B's replies came within 10% of the 768-token cap used in the first session (longest 739) | `max_tokens` raised to 1024 |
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

Every record stores a hash of its prompt. The records of these five tasks that were generated from the old prompts (5 per model for the 1.5B and 7B; 3 for the 3B, which had run 13 tasks) were moved to `results/<model>/superseded.jsonl` and regenerated; they no longer count. [`results/rescore.json`](../results/rescore.json) lists what was superseded. The other greedy records (24 per model for 1.5B and 7B, 10 for 3B) come from the first session (4 CPU threads, reply cap 768 tokens); their prompts and tests are unchanged and a re-score with the current sandbox changed no outcome (`changed: {}`). The same review also kept tests that check stated rules (`spec_review.checked_and_kept` in the audit file). The reference solutions pass 29 of 29 after the changes.
