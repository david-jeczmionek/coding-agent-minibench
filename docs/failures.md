# Failures read by hand

Four failures of Qwen2.5-Coder 7B (greedy, round 0), then the rules that every model misses in the greedy runs.

## Four failures

1. `s01_parse_duration` (easy): uses `re` without `import re`, so every test fails with `NameError`. It also splits on spaces and commas and matches each part with `^\d+[dhms]$`, which rejects `"1h30m"`, the first example in the prompt. The repair rounds do not change the outcome.
2. `d04_sparse_vector` (easy): passes 13 of 15 hidden tests. `dot` sums over `range(len(self))`, so the test with two vectors of length 10^9 hits the time limit, although the prompt now says the cost must depend on stored entries only. The constructor also accepts out-of-range indices (it drops them) where an `IndexError` is required.
3. `c02_money`: validates the currency with `len(c) == 3 and c.isupper()`, which accepts `"E1R"` (`isupper()` ignores the digit), and the class is not immutable (assigning an attribute raises nothing).
4. `a05_greedy_cover`: the loop `while covered != target` adds every cell of a chosen scene to `covered`, including cells outside the target, so it never terminates when a scene covers more than the target, and the run ends at the 10 s test limit (`timeout`). It was first labelled `crash`: the time limit interrupted the loop where Python records no line number, and pytest stopped with an internal error while formatting the traceback. The harness now classifies that as a timeout (`tests/test_sandbox.py`), and this record was re-scored.

## Systematic misses

Some rules are missed by every model in the greedy runs. `b03_fix_merge_config`: all three return a result that shares nested dicts with the inputs. `d03_bimap`: all three mishandle a duplicate value (the map must reject it and stay unchanged). `b02_fix_flatten`: both Qwen models recurse and hit `RecursionError` (the 7B only on the 10,000-level test, the 1.5B on 5 of the 10 tests, both prompt examples among them), Llama times out. Exact decimal rounding (`n03_round_to_step`, `c02_money`) fails for all three models. Sampling gets the 7B past two of these: one sample at T = 0.8 solves `b03_fix_merge_config`, and all three samples at T = 0.2 solve `n03_round_to_step`.
