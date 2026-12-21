"""The aggregation on synthetic run records (no model needed)."""

import dataclasses

import pytest

from minibench.analyze import (
    LOW_T,
    above_stub,
    greedy_repair,
    low_minus_main,
    markdown,
    model_differences,
    model_summary,
    pass1_minus_greedy,
    passk_groups,
    rule_following,
    task_values,
)
from minibench.tasks import RULE_KINDS, load_tasks


def record(task, sample, single, repair, status="wrong answer", public_round0=None):
    attempt = {
        "public": {"passed": single if public_round0 is None else public_round0},
        "hidden": {"passed": single},
        "completion_tokens": 10,
        "finish_reason": "stop",
    }
    last = {
        "public": {"passed": repair},
        "hidden": {"passed": repair},
        "completion_tokens": 10,
        "finish_reason": "stop",
    }
    return {
        "task": task,
        "sample": sample,
        "single_shot_pass": single,
        "repair_pass": repair,
        "single_shot_status": "passed" if single else status,
        "final_status": "passed" if repair else status,
        "attempts": [attempt] if single == repair else [attempt, last],
    }


def test_pass_at_k_and_repair_counts():
    recs = [record("a", "greedy", True, True), record("b", "greedy", False, True)]
    recs += [record("a", i, i < 3, i < 3) for i in range(5)]  # 3 of 5 pass
    recs += [record("b", i, False, i == 0) for i in range(5)]  # 0 of 5, repair fixes one
    s = model_summary(recs, ["a", "b"])
    assert s["samples_per_task"] == 5
    assert (
        s["greedy"]["single_shot"]["value"] == 50.0 and s["greedy"]["with_repair"]["value"] == 100.0
    )
    assert s["single_shot"]["pass@1"]["value"] == pytest.approx(30.0)  # (0.6 + 0) / 2
    assert s["with_repair"]["pass@1"]["value"] == pytest.approx(40.0)  # (0.6 + 0.2) / 2
    assert s["single_shot"]["pass@5"]["value"] == 50.0
    assert "pass@10" not in s["single_shot"]
    assert s["repair"]["hidden_fixed"] == 2 and s["repair"]["hidden_broken"] == 0


def test_above_stub_counts_only_the_tests_a_stub_fails():
    assert above_stub(14, 20, 13) == pytest.approx(1 / 7)  # m03: the None stub passes 13 of 20
    assert above_stub(20, 20, 13) == 1.0
    assert above_stub(0, 20, 13) == 0.0  # fewer than the stub: no credit, not negative credit
    assert above_stub(5, 10, 0) == 0.5  # no stub baseline: the raw share


def test_uneven_samples_use_common_n():
    recs = [record("a", "greedy", True, True), record("b", "greedy", True, True)]
    recs += [record("a", i, True, True) for i in range(3)] + [
        record("b", i, False, False) for i in range(2)
    ]
    s = model_summary(recs, ["a", "b"])
    assert s["samples_per_task"] == 2 and s["records_beyond_n"] == 1
    assert s["single_shot"]["pass@1"]["value"] == 50.0


def test_rule_following_counts_test_functions_and_skips_runs_that_did_not_run_every_test():
    task = dataclasses.replace(
        load_tasks()[0],
        id="t",
        test_rules=(
            ("test_example", "example"),
            ("test_bad", "invalid input"),
            ("test_x", "edge case"),
        ),
    )

    def run(status, failed):
        failed_tests = [{"test": name} for name in failed]
        return {
            "task": "t",
            "single_shot_status": status,
            "attempts": [{"hidden": {"failed_tests": failed_tests}}],
        }

    out = rule_following(
        [
            run("passed", []),
            run("wrong answer", ["test_bad[1]", "test_bad[2]", "test_x"]),  # two cases, one test
            run("syntax error", []),  # no test ran: left out
        ],
        [task],
    )
    assert out["runs"] == 2 and out["runs_excluded"] == 1
    assert out["by_kind"]["example"] == {"checks": 2, "passed": 2, "pct": 100.0}
    assert out["by_kind"]["invalid input"] == {"checks": 2, "passed": 1, "pct": 50.0}
    assert list(out["by_kind"]) == [k for k in RULE_KINDS if k in out["by_kind"]]


def test_rule_following_per_task_weights_every_task_the_same():
    base = load_tasks()[0]
    big = dataclasses.replace(
        base,
        id="big",
        test_rules=tuple((f"test_bad{i}", "invalid input") for i in range(4))
        + (("test_main", "main behaviour"),),
    )
    small = dataclasses.replace(
        base,
        id="small",
        test_rules=(("test_bad", "invalid input"), ("test_main", "main behaviour")),
    )

    def run(task, failed):
        failed_tests = [{"test": name} for name in failed]
        return {
            "task": task,
            "single_shot_status": "wrong answer",
            "attempts": [{"hidden": {"failed_tests": failed_tests}}],
        }

    runs = [run("big", ["test_main"])] * 3  # 4 of 4 invalid-input tests pass, in 3 runs
    runs += [run("small", ["test_bad"])]  # 0 of 1, in 1 run
    out = rule_following(runs, [big, small])
    assert out["by_kind"]["invalid input"]["pct"] == 92.3  # pooled: 12 of 13 checks
    per_task = out["per_task"]
    assert per_task["invalid input"]["tasks"] == 2
    assert per_task["invalid input"]["value"] == 50.0  # (1 + 0) / 2
    assert per_task["main behaviour"]["value"] == 50.0  # big: 0, small: 1
    assert "minus_main_behaviour_points" not in per_task["main behaviour"]
    mean, low, high = per_task["invalid input"]["minus_main_behaviour_points"]
    assert mean == 0.0 and low <= mean <= high  # big: 1 - 0; small: 0 - 1
    assert per_task["invalid input"]["tasks_with_main_behaviour"] == 2
    md = markdown({"models": {}, "per_task": [], "rule_following": {"qwen2.5-coder-7b": out}})
    assert "| invalid input | 2 | 50.0 (" in md and "| invalid input | 2 | 0.0 (" in md


def test_passk_groups_drop_repair_when_it_changed_nothing_and_add_the_low_temperature():
    value = {"value": 10.0, "ci95": [0.0, 20.0]}
    greedy = {"single_shot": value, "with_repair": value}
    sampled = {"pass@1": value, "pass@3": value}
    summary = {"models": {"qwen2.5-coder-7b": {"greedy": greedy, "single_shot": sampled}}}
    groups, changed = passk_groups(summary)
    assert not changed and [g for g, _ in groups] == [
        ("greedy", "single"),
        ("main", "pass@1"),
        ("main", "pass@3"),
    ]
    summary["low_temperature"] = {"qwen2.5-coder-7b": {"single_shot": sampled}}
    summary["models"]["qwen2.5-coder-7b"]["greedy"] = {**greedy, "with_repair": {"value": 20.0}}
    groups, changed = passk_groups(summary)
    assert changed and [g for g, _ in groups][:4] == [
        ("greedy", "single"), ("greedy", "repair"), ("low", "pass@1"), ("low", "pass@3")
    ]  # fmt: skip
    assert f"T = {LOW_T}" in groups[2][1]


def test_pass1_minus_greedy_pairs_tasks():
    greedy = [record("a", "greedy", True, True), record("b", "greedy", False, False)]
    sampled = [record("a", 0, False, False), record("a", 1, True, True)]
    sampled += [record("b", 0, False, False), record("b", 1, False, False)]
    mean, low, high = pass1_minus_greedy(greedy, sampled, ["a", "b"])
    assert mean == -25.0 and low <= mean <= high  # task a: 0.5 - 1; task b: 0 - 0
    assert pass1_minus_greedy(greedy, sampled[:2], ["a", "b"]) is None  # b has no sample


def test_low_minus_main_pairs_the_two_temperatures_by_task():
    main = [record("a", i, i == 0, i == 0) for i in range(4)]  # a: 1 of 4
    main += [record("b", i, False, False) for i in range(4)]  # b: 0 of 4
    low = [record("a", i, True, True) for i in range(2)]  # a: 2 of 2
    low += [record("b", i, False, False) for i in range(2)]  # b: 0 of 2
    out = low_minus_main(main, low, ["a", "b"])
    mean, lo, hi = out["pass@1"]
    assert mean == 37.5 and lo <= mean <= hi  # task a: 1 - 0.25; task b: 0 - 0
    assert "hidden_tests_passed" not in out  # synthetic tasks: no hidden test counts
    assert low_minus_main(main, low[:2], ["a", "b"]) is None  # b has no sample at the low T
    same = low_minus_main(main, main, ["a", "b"])["pass@1"]
    assert same == [0.0, 0.0, 0.0] and str(same) == "[0.0, 0.0, 0.0]"  # no -0.0


def test_model_differences_pair_the_models_by_task_larger_minus_smaller():
    small = [record("a", "greedy", True, True), record("b", "greedy", False, False)]
    small += [record("a", 0, False, False), record("b", 0, False, False)]
    large = [record("a", "greedy", True, True), record("b", "greedy", True, True)]
    large += [record("a", 0, True, True), record("b", 0, False, False)]
    values = {
        "qwen2.5-coder-7b": task_values(large, ["a", "b"], 0.8),
        "qwen2.5-coder-1.5b": task_values(small, ["a", "b"], 0.8),
    }
    assert set(values["qwen2.5-coder-7b"]) == {"greedy", "pass@1_T=0.8"}  # no hidden counts
    out = model_differences(values)
    assert list(out) == ["qwen2.5-coder-7b minus qwen2.5-coder-1.5b"]
    d = out["qwen2.5-coder-7b minus qwen2.5-coder-1.5b"]
    assert d["greedy"][0] == 50.0 and d["pass@1_T=0.8"][0] == 50.0
    assert all(low <= mean <= high for mean, low, high in d.values())


def test_greedy_repair_counts_what_the_repair_rounds_changed():
    def attempt(code, public, hidden, passed=False):
        return {
            "code": code,
            "public": {"passed": passed, "n_passed": public},
            "hidden": {"passed": passed, "n_passed": hidden},
        }

    def rec(attempts, feedback="v2"):
        first, last = attempts[0], attempts[-1]
        return {
            "repair_feedback": feedback,
            "single_shot_pass": first["hidden"]["passed"],
            "repair_pass": last["hidden"]["passed"],
            "attempts": attempts,
        }

    same = rec([attempt("x", 1, 5), attempt("x", 1, 5), attempt("x", 1, 5)])
    changed = rec([attempt("y", 0, 2), attempt("z", 1, 4), attempt("z", 1, 4)])
    fixed = rec([attempt("w", 0, 0), attempt("v", 2, 10, passed=True)])
    solved = rec([attempt("s", 2, 10, passed=True)])  # round 0 passed the examples: no repair
    out = greedy_repair([same, changed, fixed, solved])
    assert out == {
        "feedback": ["v2"],
        "tasks_repaired": 3,
        "examples_pass_after_repair": 1,
        "hidden_fixed": 1,
        "hidden_broken": 0,
        "code_unchanged_every_round": 1,
        "public_tests_passed_round0_last": [1, 4],
        "hidden_tests_passed_round0_last": [7, 19],
    }
    old = dict(same)
    del old["repair_feedback"]
    before = greedy_repair([old, changed])
    assert before["feedback"] == ["v1", "v2"]
    greedy = {"repair": out, "repair_superseded": before}
    model = {"greedy": greedy, "samples_per_task": 0}
    md = markdown({"models": {"qwen2.5-coder-7b": model}, "per_task": []})
    rows = [line for line in md.splitlines() if line.startswith("| Qwen2.5-Coder 7B | v")]
    assert rows == [
        "| Qwen2.5-Coder 7B | v1, v2 | 2 | 0 | 0 | 1 | 1 / 2 | 7 / 9 |",
        "| Qwen2.5-Coder 7B | v2 | 3 | 1 | 1 | 1 | 1 / 4 | 7 / 19 |",
    ]
