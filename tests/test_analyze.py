"""The aggregation on synthetic run records (no model needed)."""

import pytest

from minibench.analyze import model_summary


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


def test_uneven_samples_use_common_n():
    recs = [record("a", "greedy", True, True), record("b", "greedy", True, True)]
    recs += [record("a", i, True, True) for i in range(3)] + [
        record("b", i, False, False) for i in range(2)
    ]
    s = model_summary(recs, ["a", "b"])
    assert s["samples_per_task"] == 2 and s["records_beyond_n"] == 1
    assert s["single_shot"]["pass@1"]["value"] == 50.0
