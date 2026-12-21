"""Generates solutions with a local model and scores them on the hidden tests.

    python -m minibench.run --tag qwen2.5-coder-1.5b --samples 5
    python -m minibench.run --tag qwen2.5-coder-1.5b --samples 5   # rerun: resumes, skips done jobs

For every task: one greedy run (temperature 0) and `samples` runs at --temperature (0.8 unless
given; top-p 0.95, a different seed each). Each run is a generate-test-repair loop:

  round 0   the model answers the task prompt; the code runs against the public tests (the
            prompt's examples) and the hidden tests
  round 1-2 only if the public tests failed: the model sees the public failures and answers
            again; the new code is scored the same way

"single-shot" is round 0 on the hidden tests, "with repair" is the last round. Jobs run
breadth-first (greedy for all tasks, then sample 0 for all tasks, ...), so a run that is stopped
early still has the same number of samples for every task (up to the jobs in flight; the analysis
uses the largest n that every task has). Every finished job is appended to
results/<tag>/samples.jsonl at once. Replies are streamed and cut at the end of the first complete
code block that compiles (see client.ChatClient.complete and extract.has_complete_solution).

Each record carries a hash of the round-0 prompt. After a task's prompt is changed, its old records
no longer count as done (and the analysis skips them), so a rerun regenerates exactly those jobs.
`--sample-repair-rounds 0` scores the sampled runs single-shot only, which costs about a third of
the tokens of a run with two repair rounds.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import prompts, sandbox
from .client import LLM_URL, ChatClient
from .extract import extract_code, has_complete_solution
from .jsonl import read_jsonl
from .tasks import ROOT, Task, load_tasks

TEMPERATURE = 0.8
TOP_P = 0.95
MAX_TOKENS = (
    1024  # the longest greedy reply used 726 tokens; a 768 cap left no room for sampled ones
)
REPAIR_ROUNDS = 2
SANDBOX_SLOTS = 2  # concurrent test processes (CPU budget shared with the model server)


def _seed(task_index: int, sample: int, round_: int) -> int:
    return 100_003 * (task_index + 1) + 101 * (sample + 1) + round_


def prompt_sha(task: Task) -> str:
    """Hash of what the model sees in round 0. A record whose hash differs from the current task
    was generated from an older prompt; the runner reruns it and the analysis ignores it."""
    return hashlib.sha256(json.dumps(prompts.first_messages(task.prompt)).encode()).hexdigest()[:16]


class Runner:
    """Runs one task through the first attempt and the repair rounds, scoring every attempt."""

    def __init__(
        self,
        client: ChatClient,
        expected: dict,
        repair_rounds: int = REPAIR_ROUNDS,
        max_tokens: int = MAX_TOKENS,
        sample_repair_rounds: int | None = None,
        temperature: float = TEMPERATURE,
    ):
        """repair_rounds applies to the greedy run, sample_repair_rounds (default: the same) to the
        sampled runs, so that a tight budget can spend its tokens on more single-shot samples.
        temperature is the sampled runs' temperature (the greedy run uses 0)."""
        self.client, self.expected, self.temperature = client, expected, temperature
        self.repair_rounds, self.max_tokens = repair_rounds, max_tokens
        self.sample_repair_rounds = (
            repair_rounds if sample_repair_rounds is None else sample_repair_rounds
        )
        self._sandbox = threading.Semaphore(SANDBOX_SLOTS)

    def _score(
        self, task: Task, code: str, verbose: bool = False
    ) -> tuple[sandbox.TestResult, sandbox.TestResult]:
        """Public and hidden results of `code`. verbose runs the public tests with pytest -vv,
        whose full messages the repair feedback quotes."""
        with self._sandbox:
            public = sandbox.run_tests(
                code, task.test_public, task.entry_points, task.timeout_s, verbose=verbose
            )
            hidden = sandbox.run_tests(
                code,
                task.test_hidden,
                task.entry_points,
                task.timeout_s,
                expected_tests=self.expected.get(task.id),
            )
        return public, hidden

    def run_job(
        self, task: Task, task_index: int, sample: int | None, deadline: float | None = None
    ) -> dict | None:
        """sample None is the greedy run. Sampled runs that would start after `deadline` (a
        time.time() value) are skipped and return None; greedy runs always run."""
        if sample is not None and deadline is not None and time.time() > deadline:
            return None
        temperature = 0.0 if sample is None else self.temperature
        repair_rounds = self.repair_rounds if sample is None else self.sample_repair_rounds
        messages = prompts.first_messages(task.prompt)
        return self._rounds(task, task_index, sample, temperature, repair_rounds, messages, [])

    def repair_from(self, task: Task, task_index: int, record: dict) -> dict:
        """Reruns the repair rounds of a stored greedy record with the current feedback, starting
        from its stored round-0 reply, so the first attempt (and every single-shot score) stays
        the same and only the feedback differs. Round 0's public tests are rerun with -vv to build
        the feedback; a public result that no longer matches the stored one raises ValueError."""
        first = dict(record["attempts"][0])
        public, _ = self._score(task, first["code"], verbose=True)
        if public.passed != first["public"]["passed"]:
            raise ValueError(f"{task.id}: round 0 public result changed")
        first["public"] = public.to_dict()
        messages = prompts.first_messages(task.prompt)
        return self._rounds(task, task_index, None, 0.0, record["repair_rounds"], messages, [first])

    def _rounds(
        self,
        task: Task,
        task_index: int,
        sample: int | None,
        temperature: float,
        repair_rounds: int,
        messages: list[dict],
        attempts: list[dict],
    ) -> dict:
        """Runs rounds len(attempts) to repair_rounds; `attempts` holds the rounds already done."""
        verbose = repair_rounds > 0
        for round_ in range(len(attempts), repair_rounds + 1):
            if attempts:
                last = attempts[-1]
                if last["public"]["passed"]:
                    break
                messages = messages + [
                    {"role": "assistant", "content": last["reply"]},
                    {
                        "role": "user",
                        "content": prompts.feedback(
                            sandbox.TestResult.from_dict(last["public"]), task.test_public
                        ),
                    },
                ]
            reply = self.client.complete(
                messages,
                temperature=temperature,
                top_p=TOP_P,
                max_tokens=self.max_tokens,
                seed=_seed(task_index, -1 if sample is None else sample, round_),
                stop_when=lambda text: has_complete_solution(text, task.entry_points),
            )
            code, method = extract_code(reply["text"], task.entry_points)
            public, hidden = self._score(task, code, verbose=verbose)
            attempts.append(
                {
                    "round": round_,
                    "reply": reply["text"],
                    "code": code,
                    "extraction": method,
                    "finish_reason": reply["finish_reason"],
                    "prompt_tokens": reply["prompt_tokens"],
                    "max_tokens": self.max_tokens,
                    "completion_tokens": reply["completion_tokens"],
                    "llm_seconds": reply["seconds"],
                    "public": public.to_dict(),
                    "hidden": hidden.to_dict(),
                }
            )
        record = {
            "task": task.id,
            "category": task.category,
            "difficulty": task.difficulty,
            "sample": "greedy" if sample is None else sample,
            "temperature": temperature,
            "prompt_sha": prompt_sha(task),
            "repair_rounds": repair_rounds,
            "single_shot_pass": attempts[0]["hidden"]["passed"],
            "repair_pass": attempts[-1]["hidden"]["passed"],
            "single_shot_status": attempts[0]["hidden"]["status"],
            "final_status": attempts[-1]["hidden"]["status"],
            "rounds": len(attempts),
            "attempts": attempts,
        }
        if repair_rounds > 0:
            record["repair_feedback"] = prompts.FEEDBACK_VERSION
        return record


def feedback_current(record: dict) -> bool:
    """False for a record whose repair rounds were run with older repair feedback."""
    if record.get("repair_rounds", 0) == 0:
        return True
    return record.get("repair_feedback", "v1") == prompts.FEEDBACK_VERSION


def plan_chains(jobs: list[tuple], tasks: list[Task], order: str) -> list[list[tuple]]:
    """Groups (sample, task_index, task) jobs into chains that one worker runs one after the other.
    Breadth-first: one run per chain. By task: every sampled run of a task in one chain, so they
    reach the same server slot and reuse its cached prompt (on a CPU, evaluating a 500-token
    prompt again costs about as much as writing a reply). Greedy runs are always chains of one."""
    if order != "task":
        return [[j] for j in jobs]
    chains = [[j] for j in jobs if j[0] is None]
    for t in tasks:
        chain = [j for j in jobs if j[0] is not None and j[2].id == t.id]
        if chain:
            chains.append(chain)
    return chains


def run_chain(runner: Runner, chain: list[tuple], write, deadline: float | None = None) -> int:
    """Runs the jobs of one chain in order and hands every record to `write`. A job whose request
    fails (server restart, HTTP error) is reported and skipped, not raised: before, one failed
    request ended the whole run and lost the records of the jobs still in flight. A rerun picks
    the skipped job up again. Returns the number of failed jobs."""
    failed = 0
    for s, i, t in chain:
        try:
            rec = runner.run_job(t, i, s, deadline)
        except Exception as e:  # noqa: BLE001
            print(
                f"job {t.id}/{s} failed and is left for a rerun: {type(e).__name__}: {e}",
                flush=True,
            )
            failed += 1
            continue
        if rec is not None:
            write(rec)
    return failed


def expected_counts() -> dict:
    """Return the per-task test counts recorded by `minibench.validate`; exit if it has not run."""
    path = ROOT / "results" / "validation.json"
    if not path.exists():
        raise SystemExit("run `python -m minibench.validate` first")
    return {t["id"]: t["hidden_tests"] for t in json.loads(path.read_text())["tasks"] if t["ok"]}


def main() -> None:
    """Command-line entry point: generate and score the selected tasks and samples."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--tag", required=True, help="results/<tag>/")
    ap.add_argument("--model-label", default="")
    ap.add_argument("--url", default=LLM_URL)
    ap.add_argument("--samples", type=int, default=10, help="sampled runs per task")
    ap.add_argument(
        "--temperature",
        type=float,
        default=TEMPERATURE,
        help="temperature of the sampled runs (use a separate --tag per temperature)",
    )
    ap.add_argument("--no-greedy", action="store_true")
    ap.add_argument(
        "--repair-rounds", type=int, default=REPAIR_ROUNDS, help="repair rounds of the greedy run"
    )
    ap.add_argument(
        "--sample-repair-rounds",
        type=int,
        default=None,
        help="repair rounds of the sampled runs (default: --repair-rounds)",
    )
    ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    ap.add_argument(
        "--workers", type=int, default=4, help="concurrent requests (match llama-server -np)"
    )
    ap.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    ap.add_argument("--hardware", default=f"{platform.machine()} CPU")
    ap.add_argument(
        "--deadline", default="", help="HH:MM local time: start no new sampled runs after it"
    )
    ap.add_argument(
        "--order",
        choices=("breadth", "task"),
        default="breadth",
        help="breadth: sample 0 of every task, then sample 1, ... "
        "(a run stopped early stays balanced); "
        "task: all samples of a task in a row (reuses the server's prompt cache)",
    )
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
    current = {t.id: prompt_sha(t) for t in tasks}
    done = set()
    if samples_path.exists():
        for r in read_jsonl(samples_path):
            if r.get("prompt_sha") == current.get(r["task"]) and feedback_current(r):
                done.add((r["task"], r["sample"]))

    order = ([None] if not args.no_greedy else []) + list(range(args.samples))
    jobs = [
        (s, i, t)
        for s in order
        for i, t in enumerate(tasks)
        if (t.id, "greedy" if s is None else s) not in done
    ]
    chains = plan_chains(jobs, tasks, args.order)
    client = ChatClient(args.url)
    client.wait_ready()
    runner = Runner(
        client,
        expected,
        args.repair_rounds,
        args.max_tokens,
        args.sample_repair_rounds,
        temperature=args.temperature,
    )
    meta_path = out_dir / "run_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"runs": []}
    meta.update(
        model=args.model_label or args.tag,
        hardware=args.hardware,
        server=client.server_props(),
        isolation=sandbox.isolation_mode(),
        temperature=args.temperature,
        top_p=TOP_P,
        max_tokens=args.max_tokens,
        repair_rounds=args.repair_rounds,
        workers=args.workers,
    )
    print(f"{len(jobs)} jobs to run ({len(done)} already done)", flush=True)
    started, lock, n_done = time.monotonic(), threading.Lock(), 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool, open(samples_path, "a") as f:

        def write(rec: dict) -> None:
            nonlocal n_done
            with lock:
                f.write(json.dumps(rec) + "\n")
                f.flush()
                n_done += 1
                tokens = sum(a["completion_tokens"] for a in rec["attempts"])
                print(
                    f"{n_done:4d}/{len(jobs)} {rec['task']:28s} {str(rec['sample']):6s} "
                    f"single {int(rec['single_shot_pass'])} repair {int(rec['repair_pass'])} "
                    f"rounds {rec['rounds']} {rec['single_shot_status']:15s} {tokens:4d} tok  "
                    f"{time.monotonic() - started:6.0f} s",
                    flush=True,
                )

        failed = sum(
            fut.result()
            for fut in as_completed(
                [pool.submit(run_chain, runner, c, write, deadline) for c in chains]
            )
        )
    meta["runs"].append(
        {
            "date": time.strftime("%Y-%m-%d %H:%M"),
            "jobs_planned": len(jobs),
            "jobs_done": n_done,
            "jobs_failed": failed,
            "wall_seconds": round(time.monotonic() - started),
            "samples_requested": args.samples,
            "deadline": args.deadline or None,
            "greedy": not args.no_greedy,
            "repair_rounds": args.repair_rounds,
            "sample_repair_rounds": runner.sample_repair_rounds,
            "max_tokens": args.max_tokens,
            "order": args.order,
            "hardware": args.hardware,
            "server": meta["server"],
        }
    )
    meta_path.write_text(json.dumps(meta, indent=1) + "\n")
    if failed:
        raise SystemExit(f"{failed} job(s) failed; rerun the same command to run them again")


if __name__ == "__main__":
    main()
