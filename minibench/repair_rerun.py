"""Reruns the repair rounds of the stored greedy runs with the current repair feedback.

    python -m minibench.repair_rerun --tag qwen2.5-coder-7b --hardware "..."

Every greedy record in results/<tag>/samples.jsonl whose repair rounds used older feedback
(prompts.FEEDBACK_VERSION) is continued from its stored round-0 reply (Runner.repair_from). The
first attempt and every single-shot score stay as they are; only the repair rounds are new. A
record whose round 0 passed the example tests had no repair round and needs no model call.

Finished records go to results/<tag>/repair_rerun.partial.jsonl as they come, so a rerun after a
crash continues where it stopped. When every record is done, samples.jsonl gets the new records,
the old ones move to superseded.jsonl (superseded: "repair feedback changed"), the partial file
is removed and run_meta.json gets a "runs" entry for the session.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import prompts
from .client import LLM_URL, ChatClient
from .jsonl import read_jsonl
from .run import MAX_TOKENS, Runner, expected_counts, feedback_current, prompt_sha
from .tasks import ROOT, load_tasks

PARTIAL = "repair_rerun.partial.jsonl"


def stale_greedy(records: list[dict], current: dict) -> list[dict]:
    """Greedy records of the current prompts whose repair rounds used older feedback."""
    return [
        r
        for r in records
        if r["sample"] == "greedy"
        and r.get("prompt_sha") == current.get(r["task"])
        and not feedback_current(r)
    ]


def swap(tag_dir: Path, new: list[dict]) -> int:
    """Replaces each stale greedy record with its new version in samples.jsonl and appends the old
    one to superseded.jsonl. Returns the number of records replaced."""
    by_task = {r["task"]: r for r in new}
    recs = read_jsonl(tag_dir / "samples.jsonl")
    kept, old = [], []
    for r in recs:
        replaced = r["sample"] == "greedy" and r["task"] in by_task and not feedback_current(r)
        (old if replaced else kept).append(r)
    kept.extend(by_task[r["task"]] for r in old)
    (tag_dir / "samples.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kept))
    with open(tag_dir / "superseded.jsonl", "a") as f:
        f.writelines(json.dumps(dict(r, superseded="repair feedback changed")) + "\n" for r in old)
    return len(old)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--tag", required=True, help="results/<tag>/")
    ap.add_argument("--url", default=LLM_URL)
    ap.add_argument("--workers", type=int, default=4, help="concurrent requests")
    ap.add_argument("--hardware", default="")
    args = ap.parse_args()

    tasks = load_tasks()
    index = {t.id: (i, t) for i, t in enumerate(tasks)}
    current = {t.id: prompt_sha(t) for t in tasks}
    tag_dir = ROOT / "results" / args.tag
    stale = stale_greedy(read_jsonl(tag_dir / "samples.jsonl"), current)
    partial_path = tag_dir / PARTIAL
    done = {r["task"]: r for r in read_jsonl(partial_path)} if partial_path.exists() else {}
    todo = [r for r in stale if r["task"] not in done]
    print(f"{len(stale)} greedy records with older feedback, {len(todo)} to run", flush=True)

    client = ChatClient(args.url)
    if todo:
        client.wait_ready()
    runner = Runner(client, expected_counts(), max_tokens=MAX_TOKENS)
    started, lock, failed = time.monotonic(), threading.Lock(), 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool, open(partial_path, "a") as f:
        futures = {
            pool.submit(runner.repair_from, index[r["task"]][1], index[r["task"]][0], r): r
            for r in todo
        }
        for fut in as_completed(futures):
            old = futures[fut]
            try:
                rec = fut.result()
            except Exception as e:  # noqa: BLE001  (left for a rerun, like run.run_chain)
                print(f"{old['task']} failed and is left for a rerun: {e}", flush=True)
                failed += 1
                continue
            with lock:
                f.write(json.dumps(rec) + "\n")
                f.flush()
                done[rec["task"]] = rec
            print(
                f"{len(done):3d}/{len(stale)} {rec['task']:28s} rounds {old['rounds']} -> "
                f"{rec['rounds']}  repair {int(old['repair_pass'])} -> {int(rec['repair_pass'])}  "
                f"{time.monotonic() - started:6.0f} s",
                flush=True,
            )
    if not stale:
        return
    replaced = 0
    if not failed:
        replaced = swap(tag_dir, list(done.values()))
        partial_path.unlink()
    log_session(
        tag_dir,
        {
            "date": time.strftime("%Y-%m-%d %H:%M"),
            "kind": "repair rerun",
            "repair_feedback": prompts.FEEDBACK_VERSION,
            "jobs_planned": len(todo),
            "jobs_done": len(todo) - failed,
            "jobs_failed": failed,
            "records_replaced": replaced,
            "wall_seconds": round(time.monotonic() - started),
            "max_tokens": MAX_TOKENS,
            "hardware": args.hardware,
            "server": _server_props(client) if todo else None,
        },
    )
    if failed:
        raise SystemExit(f"{failed} record(s) failed; rerun the same command to finish them")


def _server_props(client: ChatClient) -> dict | None:
    try:
        return client.server_props()
    except Exception:  # noqa: BLE001  (the server may be the reason the session failed)
        return None


def log_session(tag_dir: Path, entry: dict) -> None:
    """Appends one session to results/<tag>/run_meta.json, also a session that failed, so every
    session's time is in the log; the records are swapped in only by a session with no failure."""
    meta_path = tag_dir / "run_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"runs": []}
    meta["runs"].append(entry)
    meta_path.write_text(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    main()
