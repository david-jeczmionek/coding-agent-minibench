"""Offline re-scoring of stored code and the harness audit's reply-path check."""

import copy
import json

from minibench import audit, prompts, rescore, sandbox
from minibench.rescore import rescore_record, rescore_results
from minibench.run import prompt_sha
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
        "repair_feedback": prompts.FEEDBACK_VERSION,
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


def results_dir(tmp_path, records):
    tag = tmp_path / "results" / "some-model"
    tag.mkdir(parents=True)
    (tag / "samples.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    return tmp_path / "results", tag


def test_rescore_checks_by_default_and_writes_only_when_asked(tmp_path):
    task = TASKS["r03_unit_registry"]
    rec = dict(stored_record(task, task.reference, "wrong answer", 0, True), prompt_sha="old")
    current = dict(stored_record(task, task.reference, "wrong answer", 0, True), sample=0)
    current["prompt_sha"] = prompt_sha(task)
    results, tag = results_dir(tmp_path, [rec, current])
    before = (tag / "samples.jsonl").read_text()
    tasks, expected = {task.id: task}, {task.id: 17}

    report = rescore_results(results, tasks, expected, write=False)["some-model"]
    assert report["superseded_tasks"] == ["r03_unit_registry/greedy"]
    change = "round 0 hidden: wrong answer 0 -> passed 17"
    assert report["changed"] == {"r03_unit_registry/0": [change]}
    assert (tag / "samples.jsonl").read_text() == before and not (tag / "superseded.jsonl").exists()

    rescore_results(results, tasks, expected, write=True)
    kept = [json.loads(line) for line in (tag / "samples.jsonl").read_text().splitlines()]
    assert len(kept) == 1 and kept[0]["single_shot_pass"] and kept[0]["rescored"]
    moved = json.loads((tag / "superseded.jsonl").read_text())
    assert moved["superseded"] == "prompt changed"
    assert not (results / "rescore.json").exists()  # the committed record is never overwritten


def test_reference_goes_through_the_reply_path():
    out = audit.reference_path(
        [TASKS["s01_parse_duration"], TASKS["a01_build_stages"]],
        {"s01_parse_duration": 25, "a01_build_stages": 11},
    )
    assert out["all_pass"] == 2
    row = out["rows"][0]["prose, block, explanation, usage block"]
    assert row["stopped_early"] and row["code_identical"] and row["hidden"] == "passed"


def test_a_change_counts_only_if_it_repeats(monkeypatch):
    task = TASKS["r03_unit_registry"]
    rec = stored_record(task, task.reference, "wrong answer", 3, True)
    stall = sandbox.TestResult(status="timeout")
    same = sandbox.TestResult(status="wrong answer", n_passed=3)
    public = sandbox.TestResult(status="passed", passed=True)

    def fake_runs(hidden_results):
        runs = iter(hidden_results)
        return lambda code, tests, *a, **kw: next(runs) if tests == task.test_hidden else public

    # one stalled run, then the stored result again: no change
    monkeypatch.setattr(rescore.sandbox, "run_tests", fake_runs([stall, same]))
    assert rescore_record(copy.deepcopy(rec), task, {task.id: 17})[1] == []
    # every run gives the new result: a change
    monkeypatch.setattr(rescore.sandbox, "run_tests", fake_runs([stall] * (1 + rescore.RETRIES)))
    assert rescore_record(copy.deepcopy(rec), task, {task.id: 17})[1] == [
        "round 0 hidden: wrong answer 3 -> timeout 0"
    ]


def test_rescore_supersedes_records_repaired_with_older_feedback(tmp_path):
    task = TASKS["r03_unit_registry"]
    rec = dict(stored_record(task, task.reference, "passed", 17, True), prompt_sha=prompt_sha(task))
    old = {k: v for k, v in rec.items() if k != "repair_feedback"}  # the first runs' records
    single = dict(old, sample=0, repair_rounds=0)  # no repair rounds: the feedback is irrelevant
    results, tag = results_dir(tmp_path, [old, single])
    report = rescore_results(results, {task.id: task}, {task.id: 17}, write=True)["some-model"]
    assert report["superseded_tasks"] == ["r03_unit_registry/greedy"] and report["kept"] == 1
    moved = [json.loads(line) for line in (tag / "superseded.jsonl").read_text().splitlines()]
    assert moved[0]["superseded"] == "repair feedback changed"


def test_repair_rerun_swap_replaces_only_the_stale_greedy_records(tmp_path):
    from minibench.repair_rerun import stale_greedy, swap

    task = TASKS["r03_unit_registry"]
    rec = dict(stored_record(task, task.reference, "passed", 17, True), prompt_sha=prompt_sha(task))
    old = {k: v for k, v in rec.items() if k != "repair_feedback"}
    sample = dict(old, sample=0, repair_rounds=0)
    _, tag = results_dir(tmp_path, [old, sample])
    assert stale_greedy([old, sample], {task.id: prompt_sha(task)}) == [old]
    assert swap(tag, [rec]) == 1
    kept = [json.loads(line) for line in (tag / "samples.jsonl").read_text().splitlines()]
    assert kept == [sample, rec]
    moved = json.loads((tag / "superseded.jsonl").read_text())
    assert moved == dict(old, superseded="repair feedback changed")


def test_repair_rerun_logs_a_failed_session_and_swaps_only_when_every_job_is_done(
    tmp_path, monkeypatch
):
    import sys

    from minibench import repair_rerun

    task = TASKS["r03_unit_registry"]
    stub = (
        "def to_metres(v, u):\n    return 0\n\n"
        "def register_unit(n, f):\n    pass\n\n"
        "def convert(v, a, b):\n    return 0\n"
    )
    old = stored_record(task, stub, "wrong answer", 0, False)
    old.update(prompt_sha=prompt_sha(task), rounds=3)
    del old["repair_feedback"]  # repaired with v1
    tag = tmp_path / "results" / "some-model"
    tag.mkdir(parents=True)
    (tag / "samples.jsonl").write_text(json.dumps(old) + "\n")

    class Client:
        def __init__(self, reply):
            self.reply = reply

        def wait_ready(self):
            pass

        def server_props(self):
            return {"total_slots": 1}

        def complete(self, messages, **kw):
            if self.reply is None:
                raise ConnectionError("server gone")
            return {"text": self.reply, "finish_reason": "stop", "prompt_tokens": 1,
                    "completion_tokens": 1, "seconds": 0.0}  # fmt: skip

    monkeypatch.setattr(repair_rerun, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["repair_rerun", "--tag", "some-model", "--workers", "1"])
    monkeypatch.setattr(repair_rerun, "ChatClient", lambda url: Client(None))
    try:
        repair_rerun.main()
        raise AssertionError("a failed job must end with an error")
    except SystemExit as e:
        assert "1 record(s) failed" in str(e)
    runs = json.loads((tag / "run_meta.json").read_text())["runs"]
    assert [(r["jobs_planned"], r["jobs_done"], r["jobs_failed"]) for r in runs] == [(1, 0, 1)]
    assert runs[0]["records_replaced"] == 0
    assert json.loads((tag / "samples.jsonl").read_text()) == old  # nothing swapped
    reference = f"```python\n{task.reference}```"
    monkeypatch.setattr(repair_rerun, "ChatClient", lambda url: Client(reference))
    repair_rerun.main()
    runs = json.loads((tag / "run_meta.json").read_text())["runs"]
    assert [(r["jobs_done"], r["jobs_failed"], r["records_replaced"]) for r in runs[1:]] == [
        (1, 0, 1)
    ]
    new = json.loads((tag / "samples.jsonl").read_text())
    assert new["repair_feedback"] == prompts.FEEDBACK_VERSION and new["repair_pass"]
    assert not (tag / repair_rerun.PARTIAL).exists()
