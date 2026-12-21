# Where the models fail

The README has the headline results; this page has the detail behind them. The numbers are in
[`results/summary.md`](../results/summary.md) and [`results/summary.json`](../results/summary.json)
(written by `python -m minibench.analyze`) or in the stored records under `results/`.

## Solved tasks and near misses

- **A single missed rule fails a task.** The 7B model solves a01 `build_stages`, a03
  `edit_script`, a04 `first_fit_decreasing`, b01, r01, r02 and r03 greedily, the 1.5B model
  r03_unit_registry and the 3B model b01_fix_lower_bound. Each task has 4 to 15 hidden test
  functions (`test_rules` in `task.json`), and it counts as solved only if all of them pass.
- **Near misses exist but are a minority.** Six 7B tasks fail at most two hidden tests (b02, b03,
  c03, d01, d03, d04), two for the 1.5B and one for the 3B. In those, what fails is a rule the
  prompt states in words and does not show in an example: input validation, results that must
  not share state with the inputs, nesting deeper than the recursion limit, operation cost.
- **Difficulty labels did not predict success.** The 7B model solved 2 of 6 hard tasks and 3 of
  7 easy ones but 2 of 16 medium ones (greedy). The labels were my own, set before any model ran.
  It solved all three refactor-with-constraints tasks greedily (`by_category`): when the given
  code already encodes the behaviour, the model only changes its shape.

![Greedy single-shot pass rate by task category and model](images/category_heatmap.png)

*Each cell is 3 to 5 tasks, so a cell moves by 20 to 33 points per task. Treat the category view as
anecdote.*

## Greedy and sampled runs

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

## Rule kinds

Every hidden test function is tagged in `task.json` with the kind of rule it checks, and runs
where not every test ran (no code, a syntax error, a timeout) are left out. The kinds differ in
how many tests a task has and in what one test asks, and the runs counted differ by model, so the
first table weights every task once: per task, the share of its tests of that kind that pass,
averaged over the task's runs, then the mean over the tasks that have that kind
(`rule_following.<model>.per_task`). The second table gives each kind minus the main-behaviour
tests of the same tasks.

For every model, the invalid-input tests and the types-and-precision tests pass more often than
the main-behaviour tests; the no-mutation tests do for the 1.5B and 3B but not clearly for the 7B,
and the edge cases only for the 3B. The prompt's own worked examples and the scale tests cannot be
told apart from the main behaviour for any model. An invalid-input test checks a single
condition, while a main-behaviour test or an example needs the whole computation to be right, so
these differences say which tests are easier to pass, not that the models follow some rules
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

## Repair rounds

- **Repair from the prompt's examples fixed nothing, with either feedback.** In the greedy runs
  the round-0 code failed the prompt's own examples in 15 of 29 tasks (7B), 22 (1.5B) and 25
  (3B). The first feedback gave each failing test's name and pytest's quiet message, which cuts
  long values (`[(1, 1), (2, ...4, 6)...]`) and does not show the call. Rerun with the failing
  test's code and pytest's full assert message (feedback v2, [method.md](method.md)), two repair
  rounds still made the examples pass in none of them (`results/summary.md`, "Repair rounds").
- **Most repair rounds resubmit the same code.** With v2 the code stayed unchanged in every round
  in 12 of 15 tasks (7B), 19 of 22 (1.5B) and 9 of 25 (3B); with v1 in 12, 20 and 9. Llama
  rewrites its code more often, but no rewrite passes, and with v2 its last rounds pass fewer
  hidden tests than its first (139 against 170 over the 25 tasks). Where the examples passed but
  the hidden tests failed (7 tasks for the 7B), no repair was triggered: the examples show the
  main path, not the edge cases.

## How the code fails

- **The code almost always loads, then gives a wrong answer or raises.** Wrong answers and
  exceptions inside a test are most failures (7B: 43 and 45 of 100 failing runs; 1.5B: 69 and 76
  of 170). Code that does not compile or fails at import is at most 11% of the failing runs
  (1.5B: 18 of 170), and one Llama reply (of 116 runs) hit the token limit. These counts cover
  greedy round 0 and the T = 0.8 samples.
- **ValueError is the most common exception for every model** (`single_shot_exception_types`).
  1.5B: 19 of 76, then AttributeError and TypeError with 15 each; 3B: 17 of 47, then TypeError
  with 13; 7B: 16 of 45, then TypeError with 7.

![Outcome of every single-shot run on the hidden tests, by first failure reason](images/failure_types.png)

*Every single-shot run (greedy round 0 plus the samples), by its first failure reason. Wrong
answers and exceptions dominate for all three models; Qwen2.5-Coder 7B passes 14% of its runs.*

## Four failures read by hand

Four failures of Qwen2.5-Coder 7B (greedy, round 0):

1. `s01_parse_duration` (easy): uses `re` without `import re`, so every test fails with
   `NameError`. It also splits on spaces and commas and matches each part with `^\d+[dhms]$`,
   which rejects `"1h30m"`, the first example in the prompt. The repair rounds do not change the
   outcome.
2. `d04_sparse_vector` (easy): passes 13 of 15 hidden tests. `dot` sums over `range(len(self))`,
   so the test with two vectors of length 10^9 hits the time limit, although the prompt now says
   the cost must depend on stored entries only. The constructor also accepts out-of-range indices
   (it drops them) where an `IndexError` is required.
3. `c02_money`: validates the currency with `len(c) == 3 and c.isupper()`, which accepts `"E1R"`
   (`isupper()` ignores the digit), and the class is not immutable (assigning an attribute raises
   nothing).
4. `a05_greedy_cover`: the loop `while covered != target` adds every cell of a chosen scene to
   `covered`, including cells outside the target, so it never terminates when a scene covers more
   than the target, and the run ends at the 10 s test limit (`timeout`). It was first labelled
   `crash`: the time limit interrupted the loop where Python records no line number, and pytest
   stopped with an internal error while formatting the traceback. The harness now classifies that
   as a timeout (`tests/test_sandbox.py`), and this record was re-scored.

## Systematic misses

Some rules are missed by every model in the greedy runs. `b03_fix_merge_config`: all three
return a result that shares nested dicts with the inputs. `d03_bimap`: all three mishandle a
duplicate value (the map must reject it and stay unchanged). `b02_fix_flatten`: both Qwen models
recurse and hit `RecursionError` (the 7B only on the 10,000-level test, the 1.5B on 5 of the 10
tests, both prompt examples among them), Llama times out. Exact decimal rounding
(`n03_round_to_step`, `c02_money`) fails for all three models. Sampling gets the 7B past two of
these: one sample at T = 0.8 solves `b03_fix_merge_config`, and all three samples at T = 0.2
solve `n03_round_to_step`.
