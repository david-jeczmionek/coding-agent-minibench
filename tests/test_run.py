"""The generate-test-repair loop, prompt versioning and job planning, with a fake model (no
server needed)."""

import dataclasses

from minibench import prompts
from minibench.run import Runner, feedback_current, plan_chains, prompt_sha
from minibench.tasks import load_tasks

TASK = next(t for t in load_tasks() if t.id == "r03_unit_registry")


class FakeClient:
    """Replies with canned texts in order and records the messages it was sent."""

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def complete(self, messages, **kw):
        self.calls.append(messages)
        text = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return {
            "text": text,
            "finish_reason": "stopped_by_client",
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "seconds": 0.0,
        }


def fence(code):
    return f"```python\n{code}```"


def test_reference_passes_in_one_round():
    client = FakeClient([fence(TASK.reference)])
    rec = Runner(client, {}).run_job(TASK, 0, None)
    assert rec["single_shot_pass"] and rec["rounds"] == 1 and rec["prompt_sha"] == prompt_sha(TASK)
    assert rec["repair_rounds"] == 2 and rec["attempts"][0]["max_tokens"] == 1024


def test_repair_rounds_only_see_public_failures_and_samples_can_skip_them():
    wrong = (
        "def to_metres(v, u):\n    return 0\n\n"
        "def register_unit(n, f):\n    pass\n\n"
        "def convert(v, a, b):\n    return 0\n"
    )
    client = FakeClient([fence(wrong)])
    greedy = Runner(client, {}, repair_rounds=2, sample_repair_rounds=0).run_job(TASK, 0, None)
    assert greedy["rounds"] == 3 and not greedy["repair_pass"]
    feedback = client.calls[1][-1]["content"]
    assert "example tests" in feedback and "hidden" not in feedback.lower()
    sampled = Runner(
        FakeClient([fence(wrong)]), {}, repair_rounds=2, sample_repair_rounds=0
    ).run_job(TASK, 0, 3)
    assert (
        sampled["rounds"] == 1 and sampled["repair_rounds"] == 0 and sampled["temperature"] == 0.8
    )
    assert "repair_feedback" not in sampled and feedback_current(sampled)


WRONG = (
    "def to_metres(v, u):\n    return 0\n\n"
    "def register_unit(n, f):\n    pass\n\n"
    "def convert(v, a, b):\n    return 0\n"
)


def test_repair_from_keeps_round_0_and_reruns_the_repair_rounds_with_the_current_feedback():
    old = Runner(FakeClient([fence(WRONG)]), {}).run_job(TASK, 0, None)
    old.pop("repair_feedback")  # as stored by the first runs
    assert not feedback_current(old) and old["rounds"] == 3
    client = FakeClient([fence(TASK.reference)])
    new = Runner(client, {}).repair_from(TASK, 0, old)
    assert new["attempts"][0]["reply"] == old["attempts"][0]["reply"]
    assert new["single_shot_status"] == old["single_shot_status"]
    assert new["rounds"] == 2 and new["repair_pass"] and feedback_current(new)
    assert new["repair_feedback"] == prompts.FEEDBACK_VERSION
    assert len(client.calls) == 1  # round 0 is not asked again
    feedback = client.calls[0][-1]["content"]
    assert "```python\ndef test_" in feedback and "hidden" not in feedback.lower()


def test_repair_from_needs_no_model_when_round_0_passed_the_examples():
    old = Runner(FakeClient([fence(TASK.reference)]), {}).run_job(TASK, 0, None)
    client = FakeClient(["unused"])
    new = Runner(client, {}).repair_from(TASK, 0, old)
    assert new["rounds"] == 1 and not client.calls and new["single_shot_pass"]


def test_sampled_runs_use_the_given_temperature_and_greedy_stays_at_zero():
    client = FakeClient([fence(TASK.reference)])
    runner = Runner(client, {}, sample_repair_rounds=0, temperature=0.2)
    assert runner.run_job(TASK, 0, 1)["temperature"] == 0.2
    assert runner.run_job(TASK, 0, None)["temperature"] == 0.0


def test_prompt_hash_changes_with_the_prompt():
    changed = dataclasses.replace(TASK, prompt=TASK.prompt + "One more rule.\n")
    reloaded = next(t for t in load_tasks() if t.id == TASK.id)
    assert prompt_sha(changed) != prompt_sha(TASK) and prompt_sha(TASK) == prompt_sha(reloaded)


def test_task_order_puts_all_samples_of_a_task_in_one_chain():
    tasks = load_tasks()[:3]
    jobs = [(s, i, t) for s in [None, 0, 1] for i, t in enumerate(tasks)]
    chains = plan_chains(jobs, tasks, "task")
    assert [len(c) for c in chains] == [1, 1, 1, 2, 2, 2]
    assert all(len({t.id for _, _, t in c}) == 1 for c in chains)
    assert [len(c) for c in plan_chains(jobs, tasks, "breadth")] == [1] * 9


def test_a_failed_request_does_not_stop_the_chain():
    import httpx

    from minibench.run import run_chain

    class FlakyClient(FakeClient):
        def complete(self, messages, **kw):
            if not self.calls:
                self.calls.append(messages)
                raise httpx.ConnectError("server went away")
            return super().complete(messages, **kw)

    runner = Runner(FlakyClient([fence(TASK.reference)]), {})
    written = []
    failed = run_chain(runner, [(0, 0, TASK), (1, 0, TASK)], written.append)
    assert failed == 1 and [r["sample"] for r in written] == [1] and written[0]["single_shot_pass"]


def test_failed_jobs_make_the_run_exit_with_an_error(tmp_path, monkeypatch):
    import json
    import shutil
    import sys

    import httpx
    import pytest

    from minibench import run

    class Client(FakeClient):
        def __init__(self, url):
            super().__init__([fence(TASK.reference)])

        def wait_ready(self):
            pass

        def server_props(self):
            return {}

        def complete(self, messages, **kw):
            raise httpx.ConnectError("server went away")

    (tmp_path / "results").mkdir()
    shutil.copy(run.ROOT / "results" / "validation.json", tmp_path / "results")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "ChatClient", Client)
    argv = ["run", "--tag", "fake", "--no-greedy", "--samples", "1", "--tasks", TASK.id]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit, match="1 job"):
        run.main()
    meta = json.loads((tmp_path / "results" / "fake" / "run_meta.json").read_text())
    assert meta["runs"][-1]["jobs_failed"] == 1 and meta["runs"][-1]["jobs_done"] == 0
