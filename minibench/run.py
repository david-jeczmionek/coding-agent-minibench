"""Generates solutions with a local model and scores them on the hidden tests.

    python -m minibench.run --tag qwen2.5-coder-1.5b --samples 5
    python -m minibench.run --tag qwen2.5-coder-1.5b --samples 5   # rerun: resumes, skips done jobs

For every task: one greedy run (temperature 0) and `samples` runs at temperature 0.8 (top-p 0.95,
a different seed each). Each run is an agent loop:

  round 0   the model answers the task prompt; the code runs against the public tests (the
            prompt's examples) and the hidden tests
  round 1-2 only if the public tests failed: the model sees the public failures and answers
            again; the new code is scored the same way

"single-shot" is round 0 on the hidden tests, "with repair" is the last round. Jobs run
breadth-first (greedy for all tasks, then sample 0 for all tasks, ...), so a run that is stopped
early still has the same number of samples for every task (up to the jobs in flight; the analysis
uses the largest n that every task has). Every finished job is appended to
results/<tag>/samples.jsonl at once. Replies are streamed and cut at the end of the first complete
code block (see client.ChatClient.complete).
"""
from __future__ import annotations

import argparse
import json
import platform
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import prompts, sandbox
from .client import LLM_URL, ChatClient
from .extract import extract_code, has_complete_solution
from .tasks import ROOT, Task, load_tasks

TEMPERATURE = 0.8
TOP_P = 0.95
MAX_TOKENS = 768
REPAIR_ROUNDS = 2
SANDBOX_SLOTS = 2  # concurrent test processes (CPU budget shared with the model server)


def _seed(task_index: int, sample: int, round_: int) -> int:
    return 100_003 * (task_index + 1) + 101 * (sample + 1) + round_


class Runner:
    def __init__(self, client: ChatClient, expected: dict, repair_rounds: int = REPAIR_ROUNDS,
                 max_tokens: int = MAX_TOKENS):
        self.client, self.expected = client, expected
        self.repair_rounds, self.max_tokens = repair_rounds, max_tokens
        self._sandbox = threading.Semaphore(SANDBOX_SLOTS)

    def _score(self, task: Task, code: str) -> tuple[sandbox.TestResult, sandbox.TestResult]:
        with self._sandbox:
            public = sandbox.run_tests(code, task.test_public, task.entry_points, task.timeout_s)
            hidden = sandbox.run_tests(code, task.test_hidden, task.entry_points, task.timeout_s,
                                       expected_tests=self.expected.get(task.id))
        return public, hidden

    def run_job(self, task: Task, task_index: int, sample: int | None, deadline: float | None = None) -> dict | None:
        """sample None is the greedy run. Sampled runs that would start after `deadline` (a
        time.time() value) are skipped and return None; greedy runs always run."""
        if sample is not None and deadline is not None and time.time() > deadline:
            return None
        temperature = 0.0 if sample is None else TEMPERATURE
        messages = prompts.first_messages(task.prompt)
        attempts = []
        for round_ in range(self.repair_rounds + 1):
            reply = self.client.complete(messages, temperature=temperature, top_p=TOP_P, max_tokens=self.max_tokens,
                                         seed=_seed(task_index, -1 if sample is None else sample, round_),
                                         stop_when=lambda text: has_complete_solution(text, task.entry_points))
            code, method = extract_code(reply["text"], task.entry_points)
            public, hidden = self._score(task, code)
            attempts.append({"round": round_, "reply": reply["text"], "code": code, "extraction": method,
                             "finish_reason": reply["finish_reason"], "prompt_tokens": reply["prompt_tokens"],
                             "completion_tokens": reply["completion_tokens"], "llm_seconds": reply["seconds"],
                             "public": public.to_dict(), "hidden": hidden.to_dict()})
            if public.passed or round_ == self.repair_rounds:
                break
            messages = messages + [{"role": "assistant", "content": reply["text"]},
                                   {"role": "user", "content": prompts.feedback(public)}]
        return {"task": task.id, "category": task.category, "difficulty": task.difficulty,
                "sample": "greedy" if sample is None else sample, "temperature": temperature,
                "single_shot_pass": attempts[0]["hidden"]["passed"], "repair_pass": attempts[-1]["hidden"]["passed"],
                "single_shot_status": attempts[0]["hidden"]["status"], "final_status": attempts[-1]["hidden"]["status"],
                "rounds": len(attempts), "attempts": attempts}


def expected_counts() -> dict:
    path = ROOT / "results" / "validation.json"
    if not path.exists():
        raise SystemExit("run `python -m minibench.validate` first")
    return {t["id"]: t["hidden_tests"] for t in json.loads(path.read_text())["tasks"] if t["ok"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", required=True, help="results/<tag>/")
    ap.add_argument("--model-label", default="")
    ap.add_argument("--url", default=LLM_URL)
    ap.add_argument("--samples", type=int, default=10, help="temperature-0.8 samples per task")
    ap.add_argument("--no-greedy", action="store_true")
    ap.add_argument("--repair-rounds", type=int, default=REPAIR_ROUNDS)
    ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    ap.add_argument("--workers", type=int, default=4, help="concurrent requests (match llama-server -np)")
    ap.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    ap.add_argument("--hardware", default=f"{platform.machine()} CPU")
    ap.add_argument("--deadline", default="", help="HH:MM local time: start no new sampled runs after it")
    args = ap.parse_args()
    deadline = None
    if args.deadline:
        h, m = map(int, args.deadline.split(":"))
        now = time.localtime()
        deadline = time.mktime(now[:3] + (h, m, 0) + now[6:])

    tasks = load_tasks()
    if args.tasks:
        wanted = set(args.tasks.split(","))
        tasks = [t for t in tasks if t.id in wanted]
    expected = expected_counts()
    out_dir = ROOT / "results" / args.tag
    out_dir.mkdir(parents=True, exist_ok=True)
    samples_path = out_dir / "samples.jsonl"
    done = set()
    if samples_path.exists():
        for line in open(samples_path):
            r = json.loads(line)
            done.add((r["task"], r["sample"]))

    order = ([None] if not args.no_greedy else []) + list(range(args.samples))
    jobs = [(s, i, t) for s in order for i, t in enumerate(tasks) if (t.id, "greedy" if s is None else s) not in done]
    client = ChatClient(args.url)
    client.wait_ready()
    runner = Runner(client, expected, args.repair_rounds, args.max_tokens)
    meta_path = out_dir / "run_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"runs": []}
    meta.update(model=args.model_label or args.tag, hardware=args.hardware, server=client.server_props(),
                isolation=sandbox.isolation_mode(), temperature=TEMPERATURE, top_p=TOP_P,
                max_tokens=args.max_tokens, repair_rounds=args.repair_rounds, workers=args.workers)
    print(f"{len(jobs)} jobs to run ({len(done)} already done)", flush=True)
    started, lock, n_done = time.monotonic(), threading.Lock(), 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool, open(samples_path, "a") as f:
        futures = {pool.submit(runner.run_job, t, i, s, deadline): (t.id, s) for s, i, t in jobs}
        for fut in as_completed(futures):
            rec = fut.result()
            if rec is None:
                continue
            with lock:
                f.write(json.dumps(rec) + "\n")
                f.flush()
                n_done += 1
            tokens = sum(a["completion_tokens"] for a in rec["attempts"])
            print(f"{n_done:4d}/{len(jobs)} {rec['task']:28s} {str(rec['sample']):6s} "
                  f"single {int(rec['single_shot_pass'])} repair {int(rec['repair_pass'])} rounds {rec['rounds']} "
                  f"{rec['single_shot_status']:15s} {tokens:4d} tok  {time.monotonic() - started:6.0f} s", flush=True)
    meta["runs"].append({"date": time.strftime("%Y-%m-%d %H:%M"), "jobs_planned": len(jobs), "jobs_done": n_done,
                         "wall_seconds": round(time.monotonic() - started), "samples_requested": args.samples,
                         "deadline": args.deadline or None})
    meta_path.write_text(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    main()
