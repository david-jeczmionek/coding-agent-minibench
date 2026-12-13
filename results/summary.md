# Results

Pass rates in %, 95 % bootstrap interval over tasks in brackets. n = sampled runs per task.

| Model | runs | n | greedy | greedy + repair | hidden tests passed, greedy | pass@1 | pass@1 + repair | pass@5 | pass@5 + repair |
|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-Coder 1.5B | 29 | 0 | 3.4 (0.0-10.3) | 3.4 (0.0-10.3) | 42.4 | - | - | - | - |
| Llama 3.2 3B | 13 | 0 | 7.7 (0.0-23.1) | 7.7 (0.0-23.1) | 33.8 | - | - | - | - |
| Qwen2.5-Coder 7B | 29 | 0 | 17.2 (3.4-31.0) | 17.2 (3.4-31.0) | 62.7 | - | - | - | - |

## Per task (greedy single-shot status)

| Task | category | difficulty | Qwen2.5-Coder 1.5B | Llama 3.2 3B | Qwen2.5-Coder 7B |
|---|---|---|---|---|---|
| a01_build_stages | algorithms | medium | exception | exception | exception |
| a02_detect_events | algorithms | medium | wrong answer | wrong answer | wrong answer |
| a03_edit_script | algorithms | hard | exception | wrong answer | passed |
| a04_first_fit_decreasing | algorithms | easy | exception | exception | exception |
| a05_greedy_cover | algorithms | medium | exception | exception | exception |
| b01_fix_lower_bound | fix the bug | easy | wrong answer | passed | passed |
| b02_fix_flatten | fix the bug | medium | exception | timeout | exception |
| b03_fix_merge_config | fix the bug | medium | wrong answer | wrong answer | wrong answer |
| c01_token_bucket | class/API design | medium | exception | exception | wrong answer |
| c02_money | class/API design | hard | exception | - | no error raised |
| c03_ttl_cache | class/API design | medium | wrong answer | wrong answer | wrong answer |
| d01_ring_buffer | data structures | easy | exception | timeout | exception |
| d02_task_queue | data structures | medium | wrong answer | wrong answer | exception |
| d03_bimap | data structures | easy | exception | wrong answer | exception |
| d04_sparse_vector | data structures | easy | wrong answer | - | timeout |
| m01_rle_mask | multi-function | medium | wrong answer | - | wrong answer |
| m02_map_tiles | multi-function | hard | wrong answer | - | wrong answer |
| m03_log_summary | multi-function | medium | error at import | - | wrong answer |
| n01_fill_gaps | numeric edge cases | medium | wrong answer | - | wrong answer |
| n02_stable_variance | numeric edge cases | medium | wrong answer | - | no error raised |
| n03_round_to_step | numeric edge cases | hard | exception | - | wrong answer |
| n04_parse_number | numeric edge cases | medium | exception | - | exception |
| r01_iterative_depth | refactor with constraints | medium | exception | - | passed |
| r02_close_pairs | refactor with constraints | hard | wrong answer | - | passed |
| r03_unit_registry | refactor with constraints | easy | passed | - | passed |
| s01_parse_duration | string parsing | easy | exception | - | exception |
| s02_parse_coordinate | string parsing | hard | exception | - | exception |
| s03_semver_compare | string parsing | medium | exception | - | wrong answer |
| s04_format_table | string parsing | medium | syntax error | - | wrong answer |
