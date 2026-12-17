"""`make run-models`, `make run-low-temperature` and `make repair-rerun` with stand-ins for the
model server, Docker and Python (no model needed)."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(shutil.which("make") is None, reason="needs make")


def run_models(
    tmp_path: Path,
    python_exit: int,
    serve_exit: int = 0,
    target: str = "run-models",
    extra: list[str] = (),
):
    """Runs the target for two models; every stand-in logs its command line and exits as told."""
    log = tmp_path / "calls.log"
    stubs = {}
    for name, code in (("serve", serve_exit), ("docker", 0), ("python", python_exit)):
        path = tmp_path / name
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\nexit {code}\n')
        path.chmod(0o755)
        stubs[name] = path
    result = subprocess.run(
        [
            "make",
            "--no-print-directory",
            target,
            "MODELS=model-a model-b",
            "HARDWARE=test box",
            f"PY={stubs['python']}",
            f"SERVE={stubs['serve']}",
            f"DOCKER={stubs['docker']}",
            *extra,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return result.returncode, calls


def test_every_model_runs_when_all_steps_succeed(tmp_path):
    code, calls = run_models(tmp_path, python_exit=0)
    assert code == 0
    assert calls.count("docker stop minibench-llm") == 2
    assert sum(c.startswith("python -m minibench.run --tag model-b") for c in calls) == 2


def test_a_failed_step_stops_the_server_and_the_loop(tmp_path):
    code, calls = run_models(tmp_path, python_exit=1)
    assert code != 0
    assert calls == [
        "serve ",
        "python -m minibench.throughput --tag model-a",
        "docker stop minibench-llm",
    ]


def test_a_failed_server_start_stops_before_any_step(tmp_path):
    code, calls = run_models(tmp_path, python_exit=0, serve_exit=1)
    assert code != 0 and calls == ["serve "]


def test_low_temperature_runs_go_to_their_own_tag_and_stop_on_failure(tmp_path):
    code, calls = run_models(tmp_path, python_exit=0, target="run-low-temperature")
    assert code == 0 and calls.count("docker stop minibench-llm") == 2
    run_a = next(c for c in calls if c.startswith("python -m minibench.run --tag model-a-t0.2 "))
    assert "--temperature 0.2" in run_a and "--no-greedy --samples 3" in run_a
    (tmp_path / "again").mkdir()
    code, calls = run_models(tmp_path / "again", python_exit=1, target="run-low-temperature")
    assert code != 0 and calls[-1] == "docker stop minibench-llm" and len(calls) == 3


def test_repair_rerun_serves_each_model_with_long_slots_then_audits_it(tmp_path):
    code, calls = run_models(tmp_path, python_exit=0, target="repair-rerun")
    assert code == 0 and calls.count("docker stop minibench-llm") == 2
    rerun = next(c for c in calls if c.startswith("python -m minibench.repair_rerun --tag model-a"))
    assert "--workers 2" in rerun and "parallel slots: 2, 8192 tokens each" in rerun
    assert "python -m minibench.audit --serving model-a" in calls
    (tmp_path / "again").mkdir()
    code, calls = run_models(tmp_path / "again", python_exit=1, target="repair-rerun")
    assert code != 0 and calls[-1] == "docker stop minibench-llm" and len(calls) == 3
    (tmp_path / "one").mkdir()
    code, calls = run_models(tmp_path / "one", 0, target="repair-rerun", extra=["REPAIR_SLOTS=1"])
    rerun = next(c for c in calls if c.startswith("python -m minibench.repair_rerun --tag model-a"))
    assert code == 0 and "--workers 1" in rerun and "parallel slots: 1," in rerun
