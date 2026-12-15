"""Offline re-scoring of stored code and the harness audit's reply-path check."""

import copy

from minibench import audit
from minibench.rescore import rescore_record
from minibench.tasks import load_tasks

TASKS = {t.id: t for t in load_tasks()}


def stored_record(task, code, hidden_status, n_passed, public_passed):
    attempt = {
        "round": 0,
        "reply": f"```python\n{code}```",
        "code": code,
        "public": {
            "passed": public_passed,
            "status": "passed" if public_passed else "wrong answer",
        },
        "hidden": {
            "passed": hidden_status == "passed",
            "status": hidden_status,
            "n_passed": n_passed,
        },
    }
    return {
        "task": task.id,
        "sample": "greedy",
        "repair_rounds": 2,
        "attempts": [attempt],
        "single_shot_pass": False,
        "repair_pass": False,
        "single_shot_status": hidden_status,
        "final_status": hidden_status,
    }


def test_rescore_updates_scores_and_keeps_code():
    task = TASKS["r03_unit_registry"]
    rec = stored_record(task, task.reference, "wrong answer", 0, True)
    new, changes, valid = rescore_record(copy.deepcopy(rec), task, {task.id: 17})
    assert valid and new["single_shot_pass"] and new["attempts"][0]["code"] == task.reference
    assert changes == ["round 0 hidden: wrong answer 0 -> passed 17"]


def test_rescore_flags_records_whose_repair_rounds_no_longer_follow_the_rule():
    task = TASKS["r03_unit_registry"]
    stub = (
        "def to_metres(v, u):\n    return 0\n\n"
        "def register_unit(n, f):\n    pass\n\n"
        "def convert(v, a, b):\n    return 0\n"
    )
    rec = stored_record(
        task, stub, "wrong answer", 0, True
    )  # stored as passing the examples, it does not
    _, changes, valid = rescore_record(rec, task, {task.id: 17})
    assert not valid and any("public pass flag flipped" in c for c in changes)


def test_reference_goes_through_the_reply_path():
    out = audit.reference_path(
        [TASKS["s01_parse_duration"], TASKS["a01_build_stages"]],
        {"s01_parse_duration": 25, "a01_build_stages": 11},
    )
    assert out["all_pass"] == 2
    row = out["rows"][0]["prose, block, explanation, usage block"]
    assert row["stopped_early"] and row["code_identical"] and row["hidden"] == "passed"
