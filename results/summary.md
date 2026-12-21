# Results

Share of tasks whose hidden tests all pass, in %, with the 95 % bootstrap interval over tasks in brackets. n = temperature-0.8 samples per task (scored single-shot); pass@k uses the unbiased estimator. Hidden tests passed: the share of a task's hidden tests that the greedy round-0 code passes, mean over tasks. Above the stub baseline: the same, counting only the tests beyond the most that one of the three stubs with no task logic passes on that task (results/validation.json), out of the tests that stub fails, and 0 for a task where the code passes no more tests than the stub.

| Model | tasks | greedy | greedy + repair | hidden tests passed, greedy | above the stub baseline, greedy | n | pass@1 | pass@3 | pass@5 |
|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | 29 | 3.4 (0.0-10.3) | 3.4 (0.0-10.3) | 41.6 (32.7-51.0) | 40.0 (30.9-49.8) | 5 | 2.1 (0.0-5.5) | 5.2 (0.0-13.4) | 6.9 (0.0-17.2) |
| Llama 3.2 3B | 29 | 3.4 (0.0-10.3) | 3.4 (0.0-10.3) | 40.6 (31.2-50.0) | 37.3 (28.1-47.0) | 3 | 3.4 (0.0-9.2) | 6.9 (0.0-17.2) | - |
| Qwen2.5-Coder 7B | 29 | 24.1 (10.3-41.4) | 24.1 (10.3-41.4) | 67.8 (55.9-78.8) | 65.5 (53.0-77.1) | 3 | 10.3 (3.4-19.5) | 20.7 (6.9-37.9) | - |

## Model differences

For each pair of models, the larger minus the smaller, paired by task: points, with the 95 % paired bootstrap interval over tasks.

| Models | greedy | hidden tests passed, greedy | pass@1, T = 0.8 | pass@1, T = 0.2 |
|---|---|---|---|---|
| Llama 3.2 3B - Qwen2.5-Coder 1.5B | 0.0 (-10.3 to 10.3) | -1.1 (-11.1 to 9.2) | 1.4 (-3.7 to 7.4) | 3.4 (-4.6 to 13.8) |
| Qwen2.5-Coder 7B - Qwen2.5-Coder 1.5B | 20.7 (6.9 to 37.9) | 26.2 (14.8 to 37.2) | 8.3 (0.5 to 17.7) | 16.1 (5.7 to 28.7) |
| Qwen2.5-Coder 7B - Llama 3.2 3B | 20.7 (6.9 to 37.9) | 27.3 (14.3 to 39.9) | 6.9 (2.3 to 12.6) | 12.6 (2.3 to 25.3) |

## Repair rounds (greedy)

Tasks whose round-0 code fails the prompt's examples (the public tests) get up to two repair rounds. Feedback v1: test name and pytest's short message; v2: the failing test's code and pytest's full assert message. The v1 records are in superseded.jsonl.

| Model | feedback | tasks repaired | examples pass after repair | hidden result fixed | code unchanged in every round | public tests passed, round 0 / last | hidden tests passed, round 0 / last |
|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | v1 | 22 | 0 | 0 | 20 | 4 / 4 | 136 / 140 |
| Qwen2.5-Coder 1.5B | v2 | 22 | 0 | 0 | 19 | 4 / 4 | 136 / 140 |
| Llama 3.2 3B | v1 | 25 | 0 | 0 | 9 | 7 / 6 | 170 / 171 |
| Llama 3.2 3B | v2 | 25 | 0 | 0 | 9 | 7 / 5 | 170 / 139 |
| Qwen2.5-Coder 7B | v1 | 15 | 0 | 0 | 12 | 4 / 4 | 138 / 151 |
| Qwen2.5-Coder 7B | v2 | 15 | 0 | 0 | 12 | 4 / 4 | 138 / 147 |

## Sampling temperature

Sampled runs at both temperatures, scored single-shot: pass@k, pass@1 minus the greedy pass rate (points, paired bootstrap interval over tasks), tasks solved by at least one sample, and the share of hidden tests passed (mean over runs), also above the stub baseline.

| Model | T | n | pass@1 | pass@3 | pass@1 - greedy | tasks solved by a sample | hidden tests passed | above the stub baseline |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | 0.8 | 5 | 2.1 (0.0-5.5) | 5.2 (0.0-13.4) | -1.4 (-8.3 to 4.1) | 2 | 34.6 | 32.6 |
| Qwen2.5-Coder 1.5B | 0.2 | 3 | 2.3 (0.0-6.9) | 3.4 (0.0-10.3) | -1.1 (-3.4 to 0.0) | 1 | 39.6 | 37.4 |
| Llama 3.2 3B | 0.8 | 3 | 3.4 (0.0-9.2) | 6.9 (0.0-17.2) | 0.0 (-3.4 to 3.4) | 2 | 32.6 | 30.2 |
| Llama 3.2 3B | 0.2 | 3 | 5.7 (0.0-14.9) | 6.9 (0.0-17.2) | 2.3 (0.0 to 6.9) | 2 | 46.0 | 43.3 |
| Qwen2.5-Coder 7B | 0.8 | 3 | 10.3 (3.4-19.5) | 20.7 (6.9-37.9) | -13.8 (-27.6 to -1.1) | 6 | 55.4 | 53.5 |
| Qwen2.5-Coder 7B | 0.2 | 3 | 18.4 (6.9-32.2) | 24.1 (10.3-41.4) | -5.7 (-18.4 to 6.9) | 7 | 65.2 | 62.6 |

T = 0.2 minus T = 0.8, paired by task, in points with the 95 % paired bootstrap interval over tasks: pass@1, and the share of hidden tests passed (mean over a task's samples).

| Model | pass@1 | hidden tests passed |
|---|---|---|
| Qwen2.5-Coder 1.5B | 0.2 (-4.1 to 4.8) | 5.0 (-0.7 to 11.1) |
| Llama 3.2 3B | 2.3 (-2.3 to 8.0) | 13.4 (7.4 to 19.8) |
| Qwen2.5-Coder 7B | 8.0 (0.0 to 17.2) | 9.7 (1.8 to 18.3) |

## Rule following

Share of hidden test functions that pass in every case, by the kind of prompt rule they check (task.json, test_rules), over the single-shot runs (greedy and the n samples) in which every test ran.

| Rule kind | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|
| example | 24.6 (59/240) | 21.3 (35/164) | 42.2 (73/173) |
| main behaviour | 26.3 (118/448) | 16.2 (50/309) | 52.8 (177/335) |
| edge case | 31.9 (103/323) | 24.6 (55/224) | 54.9 (128/233) |
| invalid input | 45.3 (97/214) | 51.4 (75/146) | 69.6 (110/158) |
| no mutation | 48.1 (38/79) | 40.7 (22/54) | 64.9 (37/57) |
| types and precision | 42.0 (34/81) | 34.6 (18/52) | 50.0 (26/52) |
| scale | 14.9 (10/67) | 14.6 (7/48) | 44.0 (22/50) |
| runs (left out) | 150 (24) | 104 (12) | 110 (6) |

Per task: for each task, the share of its test functions of that kind that pass in every case, averaged over the task's runs counted above; then the mean over the tasks that have tests of that kind, with the 95 % bootstrap interval over those tasks. Every task counts once, whatever its number of tests and runs.

| Rule kind | tasks | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|---|
| example | 29 | 23.1 (13.5-33.7) | 19.1 (10.2-29.5) | 41.7 (29.2-54.7) |
| main behaviour | 29 | 21.8 (12.0-32.8) | 12.8 (4.7-22.9) | 45.9 (33.8-58.3) |
| edge case | 23 | 33.3 (23.4-43.7) | 25.6 (16.4-36.2) | 57.3 (44.2-70.3) |
| invalid input | 23 | 42.6 (30.1-55.8) | 53.3 (39.5-66.8) | 66.7 (52.5-79.7) |
| no mutation | 12 | 43.8 (24.9-62.8) | 41.1 (23.6-60.6) | 64.8 (42.9-84.2) |
| types and precision | 10 | 31.7 (15.0-50.0) | 36.7 (19.2-56.7) | 53.3 (26.7-80.0) |
| scale | 11 | 14.2 (4.8-24.8) | 12.9 (0.0-28.8) | 40.2 (21.2-59.8) |

Per task, minus main behaviour in the same task: points, with the 95 % paired bootstrap interval over the tasks that have both kinds.

| Rule kind | tasks | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|---|
| example | 29 | 1.3 (-6.7 to 9.1) | 6.4 (-1.1 to 13.8) | -4.2 (-14.4 to 4.9) |
| edge case | 23 | 9.3 (-1.8 to 20.1) | 12.8 (5.2 to 20.5) | 8.1 (-1.8 to 17.8) |
| invalid input | 23 | 23.7 (11.0 to 35.5) | 44.2 (31.3 to 57.4) | 26.9 (10.8 to 43.6) |
| no mutation | 12 | 21.5 (6.8 to 37.0) | 29.6 (6.9 to 52.7) | 8.6 (-17.5 to 33.4) |
| types and precision | 10 | 16.7 (2.5 to 32.5) | 35.8 (17.5 to 55.8) | 25.6 (1.4 to 50.7) |
| scale | 11 | -4.8 (-15.8 to 5.7) | 0.9 (-10.2 to 13.6) | -10.5 (-33.8 to 10.2) |

## Per task

Greedy single-shot status; in brackets, how many of the n samples passed.

| Task | category | difficulty | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|---|---|
| a01_build_stages | algorithms | medium | exception (0/5) | wrong answer (0/3) | passed (0/3) |
| a02_detect_events | algorithms | medium | wrong answer (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| a03_edit_script | algorithms | hard | exception (0/5) | wrong answer (0/3) | passed (0/3) |
| a04_first_fit_decreasing | algorithms | easy | exception (0/5) | wrong answer (0/3) | passed (0/3) |
| a05_greedy_cover | algorithms | medium | exception (0/5) | exception (0/3) | timeout (0/3) |
| b01_fix_lower_bound | fix the bug | easy | wrong answer (0/5) | passed (2/3) | passed (3/3) |
| b02_fix_flatten | fix the bug | medium | exception (0/5) | timeout (0/3) | exception (0/3) |
| b03_fix_merge_config | fix the bug | medium | wrong answer (0/5) | wrong answer (0/3) | wrong answer (1/3) |
| c01_token_bucket | class/API design | medium | exception (0/5) | exception (0/3) | wrong answer (0/3) |
| c02_money | class/API design | hard | exception (0/5) | wrong answer (0/3) | no error raised (0/3) |
| c03_ttl_cache | class/API design | medium | wrong answer (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| d01_ring_buffer | data structures | easy | exception (2/5) | timeout (0/3) | exception (0/3) |
| d02_task_queue | data structures | medium | wrong answer (0/5) | wrong answer (0/3) | exception (0/3) |
| d03_bimap | data structures | easy | exception (0/5) | wrong answer (0/3) | exception (0/3) |
| d04_sparse_vector | data structures | easy | no error raised (0/5) | exception (0/3) | no error raised (0/3) |
| m01_rle_mask | multi-function | medium | wrong answer (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| m02_map_tiles | multi-function | hard | wrong answer (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| m03_log_summary | multi-function | medium | error at import (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| n01_fill_gaps | numeric edge cases | medium | wrong answer (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| n02_stable_variance | numeric edge cases | medium | wrong answer (0/5) | wrong answer (0/3) | no error raised (1/3) |
| n03_round_to_step | numeric edge cases | hard | exception (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| n04_parse_number | numeric edge cases | medium | exception (0/5) | exception (0/3) | exception (0/3) |
| r01_iterative_depth | refactor with constraints | medium | exception (0/5) | wrong answer (0/3) | passed (1/3) |
| r02_close_pairs | refactor with constraints | hard | wrong answer (0/5) | wrong answer (0/3) | passed (1/3) |
| r03_unit_registry | refactor with constraints | easy | passed (1/5) | wrong answer (1/3) | passed (2/3) |
| s01_parse_duration | string parsing | easy | exception (0/5) | exception (0/3) | exception (0/3) |
| s02_parse_coordinate | string parsing | hard | exception (0/5) | syntax error (0/3) | exception (0/3) |
| s03_semver_compare | string parsing | medium | exception (0/5) | wrong answer (0/3) | wrong answer (0/3) |
| s04_format_table | string parsing | medium | syntax error (0/5) | exception (0/3) | wrong answer (0/3) |
