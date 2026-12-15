"""Re-scores stored model code with the current tests and sandbox, without a model server.

    python -m minibench.rescore            # every results/<tag>/samples.jsonl

For every record:
  - if the task's prompt has changed since the record was generated (prompt hash differs), the
    record no longer measures the current task: it moves to results/<tag>/superseded.jsonl and the
    runner regenerates it on its next run;
  - otherwise the code of every attempt runs again against the current public and hidden tests,
    and the scores, statuses and pass flags are updated. The replies and the code are not touched.

Repair rounds were triggered by the public result of the round before. If re-scoring flips a
public result, the stored rounds no longer follow the harness rule; such records are reported
and moved to superseded.jsonl as well, so they are regenerated rather than silently kept.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from . import sandbox
from .jsonl import read_jsonl
from .run import expected_counts, prompt_sha
from .tasks import ROOT, load_tasks


def rescore_record(rec: dict, task, expected: dict) -> tuple[dict, list[str], bool]:
    """Return (updated record, list of changes, whether the repair-round sequence is valid)."""
    changes, valid = [], True
    for a in rec["attempts"]:
        public = sandbox.run_tests(
            a["code"], task.test_public, task.entry_points, task.timeout_s
        ).to_dict()
        hidden = sandbox.run_tests(
            a["code"],
            task.test_hidden,
            task.entry_points,
            task.timeout_s,
            expected_tests=expected.get(task.id),
        ).to_dict()
        old_h, old_p = a["hidden"], a["public"]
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


def main() -> None:
    """Command-line entry point: re-score stored records and write results/rescore.json."""
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    ).parse_args()
    tasks = {t.id: t for t in load_tasks()}
    current = {i: prompt_sha(t) for i, t in tasks.items()}
    expected = expected_counts()
    report = {}
    for tag_dir in sorted(
        p for p in (ROOT / "results").iterdir() if (p / "samples.jsonl").exists()
    ):
        path = tag_dir / "samples.jsonl"
        recs = read_jsonl(path)
        keep = [r for r in recs if r.get("prompt_sha") == current.get(r["task"])]
        stale = [
            dict(r, superseded="prompt changed")
            for r in recs
            if r.get("prompt_sha") != current.get(r["task"])
        ]
        with ThreadPoolExecutor(max_workers=3) as pool:
            done = list(pool.map(lambda r: rescore_record(r, tasks[r["task"]], expected), keep))
        kept, changed = [], {}
        for rec, changes, valid in done:
            if changes:
                changed[f"{rec['task']}/{rec['sample']}"] = changes
            (kept if valid else stale).append(
                rec if valid else dict(rec, superseded="repair rounds no longer valid")
            )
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
        print(
            f"{tag_dir.name}: {len(kept)} kept, {len(stale)} superseded, "
            f"{len(changed)} re-scored with a change"
        )
        for k, v in changed.items():
            print(f"  {k}: {'; '.join(v)}")
    out = ROOT / "results" / "rescore.json"
    out.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
