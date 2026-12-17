"""Re-scores stored model code with the current tests and sandbox, without a model server.

    python -m minibench.rescore                  # check every results/<tag>/samples.jsonl
    python -m minibench.rescore --tag llama-3.2-3b
    python -m minibench.rescore --write          # apply the changes to the result files

By default nothing is written: the command reports what a re-score would change and exits with
status 1 if anything would. --write updates samples.jsonl and appends to superseded.jsonl.
results/rescore.json is the record of the re-score after the prompt fixes and is never
overwritten; --report PATH writes this run's report to another file.

For every record:
  - if the task's prompt has changed since the record was generated (prompt hash differs), the
    record no longer measures the current task: it moves to results/<tag>/superseded.jsonl and the
    runner regenerates it on its next run;
  - a record with repair rounds whose feedback is older than prompts.FEEDBACK_VERSION moves there
    too (minibench.repair_rerun regenerates its repair rounds from the stored first attempt);
  - otherwise the code of every attempt runs again against the current public and hidden tests,
    and the scores, statuses and pass flags are updated. The replies and the code are not touched.
    A result that differs from the stored one is run up to RETRIES more times and counts as a
    change only if no rerun gives the stored result: the time limits are wall-clock, so a process
    that stalls once (a busy machine, a slow start) can turn a fast run into a timeout.

Repair rounds were triggered by the public result of the round before. If re-scoring flips a
public result, the stored rounds no longer follow the harness rule; such records are reported
and moved to superseded.jsonl as well, so they are regenerated rather than silently kept.
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import sandbox
from .jsonl import read_jsonl
from .run import expected_counts, feedback_current, prompt_sha
from .tasks import ROOT, load_tasks

RETRIES = 2


def _run_tests(old: dict, key, *args, **kwargs) -> dict:
    """sandbox.run_tests(*args, **kwargs) as a dict, rerun up to RETRIES times while key() of the
    result differs from key() of the stored result `old`."""
    new = sandbox.run_tests(*args, **kwargs).to_dict()
    for _ in range(RETRIES):
        if key(new) == key(old):
            break
        new = sandbox.run_tests(*args, **kwargs).to_dict()
    return new


def _score(result: dict) -> tuple:
    return result["status"], result["n_passed"]


def _public_pass(result: dict) -> bool:
    return result["passed"]


def rescore_record(rec: dict, task, expected: dict) -> tuple[dict, list[str], bool]:
    """Return (updated record, list of changes, whether the repair-round sequence is valid)."""
    changes, valid = [], True
    verbose = "repair_feedback" in rec  # the public messages the current feedback quotes
    for a in rec["attempts"]:
        old_h, old_p = a["hidden"], a["public"]
        public = _run_tests(
            old_p,
            _public_pass,
            a["code"],
            task.test_public,
            task.entry_points,
            task.timeout_s,
            verbose=verbose,
        )
        hidden = _run_tests(
            old_h,
            _score,
            a["code"],
            task.test_hidden,
            task.entry_points,
            task.timeout_s,
            expected_tests=expected.get(task.id),
        )
        if (old_h["status"], old_h["n_passed"]) != (hidden["status"], hidden["n_passed"]):
            changes.append(
                f"round {a['round']} hidden: {old_h['status']} {old_h['n_passed']} -> "
                f"{hidden['status']} {hidden['n_passed']}"
            )
        if old_p["passed"] != public["passed"]:
            valid = False
            changes.append(
                f"round {a['round']} public pass flag flipped: "
                f"{old_p['passed']} -> {public['passed']}"
            )
        a["public"], a["hidden"] = public, hidden
    first, last = rec["attempts"][0], rec["attempts"][-1]
    rec.update(
        single_shot_pass=first["hidden"]["passed"],
        repair_pass=last["hidden"]["passed"],
        single_shot_status=first["hidden"]["status"],
        final_status=last["hidden"]["status"],
        rescored=True,
    )
    if not last["public"]["passed"] and len(rec["attempts"]) < rec.get("repair_rounds", 2) + 1:
        valid = False
    return rec, changes, valid


def rescore_results(
    results: Path, tasks: dict, expected: dict, write: bool, tags=(), workers: int = 3
) -> dict:
    """Re-score every results/<tag>/samples.jsonl (or only `tags`) and return the report. The
    result files change only with write=True; otherwise every record is scored on a copy."""
    current = {i: prompt_sha(t) for i, t in tasks.items()}
    report = {}
    for tag_dir in sorted(p for p in results.iterdir() if (p / "samples.jsonl").exists()):
        if tags and tag_dir.name not in tags:
            continue
        path = tag_dir / "samples.jsonl"
        recs = read_jsonl(path)
        keep, stale = [], []
        for r in recs:
            if r.get("prompt_sha") != current.get(r["task"]):
                stale.append(dict(r, superseded="prompt changed"))
            elif not feedback_current(r):
                stale.append(dict(r, superseded="repair feedback changed"))
            else:
                keep.append(r)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            done = list(
                pool.map(
                    lambda r: rescore_record(copy.deepcopy(r), tasks[r["task"]], expected), keep
                )
            )
        kept, changed = [], {}
        for rec, changes, valid in done:
            if changes:
                changed[f"{rec['task']}/{rec['sample']}"] = changes
            (kept if valid else stale).append(
                rec if valid else dict(rec, superseded="repair rounds no longer valid")
            )
        if write:
            path.write_text("".join(json.dumps(r) + "\n" for r in kept))
            if stale:
                with open(tag_dir / "superseded.jsonl", "a") as f:
                    f.writelines(json.dumps(r) + "\n" for r in stale)
        report[tag_dir.name] = {
            "records": len(recs),
            "kept": len(kept),
            "superseded": len(stale),
            "superseded_tasks": sorted({f"{r['task']}/{r['sample']}" for r in stale}),
            "changed": changed,
        }
    return report


def main() -> None:
    """Command-line entry point: check (or with --write, update) the stored scores."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--write", action="store_true", help="update the result files")
    ap.add_argument("--tag", action="append", default=[], help="only this results/<tag>/")
    ap.add_argument("--report", default="", help="write the report as JSON to this path")
    ap.add_argument("--workers", type=int, default=3, help="concurrent records")
    args = ap.parse_args()
    report = rescore_results(
        ROOT / "results",
        {t.id: t for t in load_tasks()},
        expected_counts(),
        write=args.write,
        tags=args.tag,
        workers=args.workers,
    )
    for tag, r in report.items():
        print(
            f"{tag}: {r['kept']} kept, {r['superseded']} superseded, "
            f"{len(r['changed'])} re-scored with a change"
        )
        for k, v in r["changed"].items():
            print(f"  {k}: {'; '.join(v)}")
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n")
    if not args.write and any(r["superseded"] or r["changed"] for r in report.values()):
        raise SystemExit("a re-score would change the results; rerun with --write to apply it")


if __name__ == "__main__":
    main()
