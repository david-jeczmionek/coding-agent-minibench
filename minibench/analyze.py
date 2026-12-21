"""Aggregates results/<tag>/samples.jsonl into tables and figures.

python -m minibench.analyze      # results/summary.json, results/summary.md, docs/images/*.png
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .jsonl import read_jsonl  # noqa: E402
from .passk import bootstrap_ci, paired_bootstrap_diff, pass_at_k  # noqa: E402
from .run import TEMPERATURE, prompt_sha  # noqa: E402
from .tasks import CATEGORIES, DIFFICULTIES, ROOT, RULE_KINDS, load_tasks  # noqa: E402

KS = (1, 3, 5, 10)
# Temperature of the second set of sampled runs, in results/<model>-t<LOW_T>/ (make
# run-low-temperature); the main samples use run.TEMPERATURE.
LOW_T = 0.2

MODELS = [
    ("qwen2.5-coder-1.5b", "Qwen2.5-Coder 1.5B"),
    ("llama-3.2-3b", "Llama 3.2 3B"),
    ("qwen2.5-coder-7b", "Qwen2.5-Coder 7B"),
]
COLORS = {"qwen2.5-coder-1.5b": "#6b6b6b", "llama-3.2-3b": "#f47230", "qwen2.5-coder-7b": "#257de0"}
STATUSES = [
    "passed",
    "wrong answer",
    "no error raised",
    "exception",
    "timeout",
    "syntax error",
    "missing name",
    "import error",
    "error at import",
    "no code",
    "crash",
    "harness access",
]
STATUS_COLORS = {
    "passed": "#257de0",
    "wrong answer": "#f47230",
    "no error raised": "#f9b99a",
    "exception": "#1f1f1f",
    "timeout": "#6b6b6b",
    "syntax error": "#a8a8a8",
    "missing name": "#d9d9d9",
    "import error": "#9dc4f0",
    "error at import": "#cfe1f7",
    "no code": "#ffffff",
    "crash": "#555555",
    "harness access": "#8c1d40",
}
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
IMAGES = ROOT / "docs" / "images"


def load(tag: str, current: dict | None = None, name: str = "samples.jsonl") -> list[dict]:
    """Records of one model; with `current` ({task: prompt hash}), only those generated from the
    current prompt of their task. name="superseded.jsonl" reads the replaced records."""
    path = ROOT / "results" / tag / name
    recs = read_jsonl(path) if path.exists() else []
    return [r for r in recs if current is None or r.get("prompt_sha") == current.get(r["task"])]


def _mean_ci(values: list[float]) -> dict:
    lo, hi = bootstrap_ci(values)
    return {
        "value": round(100 * sum(values) / len(values), 1),
        "ci95": [round(100 * lo, 1), round(100 * hi, 1)],
    }


def _split(records: list[dict], task_ids: list[str]) -> tuple[dict, dict, int]:
    """Greedy record per task, and the first n sampled records per task, where n is the largest
    number of samples that every task has (a run stopped at a deadline can leave a few extra)."""
    greedy = {r["task"]: r for r in records if r["sample"] == "greedy"}
    samples = defaultdict(list)
    for r in sorted(records, key=lambda r: -1 if r["sample"] == "greedy" else r["sample"]):
        if r["sample"] != "greedy":
            samples[r["task"]].append(r)
    n = min(len(samples[t]) for t in task_ids)
    return greedy, {t: samples[t][:n] for t in task_ids}, n


def _expected_tests() -> dict:
    validation = json.loads((ROOT / "results" / "validation.json").read_text())
    return {t["id"]: t["hidden_tests"] for t in validation["tasks"]}


def _stub_tests() -> dict:
    """Per task, the most hidden tests that one of the three stubs with no task logic passes
    (results/validation.json): the credit a run gets without any task logic."""
    validation = json.loads((ROOT / "results" / "validation.json").read_text())
    return {
        t["id"]: max(s["tests_passed"] for s in t["stubs"].values()) for t in validation["tasks"]
    }


def above_stub(n_passed: int, n_tests: int, n_stub: int) -> float:
    """Share of a task's hidden tests passed above its stub baseline: the tests passed beyond
    the `n_stub` that a stub passes, out of the `n_tests - n_stub` it fails. 0 for a run that
    passes no more tests than the stub (also one that passes fewer), 1 when all tests pass."""
    return max(0, min(n_passed, n_tests) - n_stub) / max(1, n_tests - n_stub)


def model_summary(records: list[dict], task_ids: list[str]) -> dict:
    """Pass rates, intervals and failure counts of one model over the tasks `task_ids`."""
    greedy, samples, n = _split(records, task_ids)
    used = list(greedy.values()) + [r for t in task_ids for r in samples[t]]
    out: dict = {"n_records": len(used)}
    gt = [t for t in task_ids if t in greedy]  # all tasks unless a run was stopped early
    if gt:
        g_single = [float(greedy[t]["single_shot_pass"]) for t in gt]
        g_repair = [float(greedy[t]["repair_pass"]) for t in gt]
        out["greedy"] = {
            "tasks": len(gt),
            "single_shot": _mean_ci(g_single),
            "with_repair": _mean_ci(g_repair),
        }
        diff = paired_bootstrap_diff(g_single, g_repair)
        out["greedy"]["repair_gain_points"] = [round(100 * d, 1) for d in diff]
        out["greedy"]["repair"] = greedy_repair([greedy[t] for t in gt])
    out["samples_per_task"] = n
    out["records_beyond_n"] = len(records) - len(used)
    if n > 0:
        sampled = [r for t in task_ids for r in samples[t]]
        out["sample_repair_rounds"] = max(r.get("repair_rounds", 2) for r in sampled)
        modes = [("single_shot", "single_shot_pass")]
        if (
            out["sample_repair_rounds"] > 0
        ):  # single-shot-only samples have no separate repair score
            modes.append(("with_repair", "repair_pass"))
        for mode, key in modes:
            out[mode] = {}
            for k in KS:
                if k <= n:
                    vals = [pass_at_k(n, sum(r[key] for r in samples[t]), k) for t in task_ids]
                    out[mode][f"pass@{k}"] = _mean_ci(vals)
        if out["sample_repair_rounds"] > 0:
            p1_single = [
                pass_at_k(n, sum(r["single_shot_pass"] for r in samples[t]), 1) for t in task_ids
            ]
            p1_repair = [
                pass_at_k(n, sum(r["repair_pass"] for r in samples[t]), 1) for t in task_ids
            ]
            out["repair_gain_pass@1_points"] = [
                round(100 * d, 1) for d in paired_bootstrap_diff(p1_single, p1_repair)
            ]
        out["tasks_solved_by_any_sample"] = sum(
            any(r["single_shot_pass"] for r in samples[t]) for t in task_ids
        )
    expected, stub = _expected_tests(), _stub_tests()
    if gt and all(t in expected for t in gt):
        # partial credit: share of a task's hidden tests that the greedy round-0 code passes
        # (0 for code that never ran its tests: syntax error, timeout, crash, ...)
        shares = [
            min(1.0, greedy[t]["attempts"][0]["hidden"]["n_passed"] / expected[t]) for t in gt
        ]
        out["greedy"]["hidden_tests_passed_pct"] = round(100 * sum(shares) / len(gt), 1)
        out["greedy"]["hidden_tests_passed_ci95"] = _mean_ci(shares)["ci95"]
        # the same above each task's stub baseline, which is not 0 on every task (the None stub
        # passes 13 of the 20 hidden tests of m03_log_summary)
        above = _mean_ci(
            [
                above_stub(greedy[t]["attempts"][0]["hidden"]["n_passed"], expected[t], stub[t])
                for t in gt
            ]
        )
        out["greedy"]["hidden_tests_above_stub_pct"] = above["value"]
        out["greedy"]["hidden_tests_above_stub_ci95"] = above["ci95"]
        out["greedy"]["tasks_failing_at_most_2_tests"] = sum(
            not greedy[t]["single_shot_pass"]
            and greedy[t]["attempts"][0]["hidden"]["n_passed"] >= expected[t] - 2
            for t in gt
        )
    if n > 0 and all(t in expected for t in task_ids):
        out["sampled_hidden_tests_passed_pct"] = round(
            100
            * sum(
                min(1.0, r["attempts"][0]["hidden"]["n_passed"] / expected[t])
                for t in task_ids
                for r in samples[t]
            )
            / (n * len(task_ids)),
            1,
        )
        out["sampled_hidden_tests_above_stub_pct"] = round(
            100
            * sum(
                above_stub(r["attempts"][0]["hidden"]["n_passed"], expected[t], stub[t])
                for t in task_ids
                for r in samples[t]
            )
            / (n * len(task_ids)),
            1,
        )
    # failure types and repair bookkeeping over every run used (greedy and the n samples)
    records = used
    out["single_shot_status"] = dict(Counter(r["single_shot_status"] for r in records))
    out["final_status"] = dict(Counter(r["final_status"] for r in records))
    # exception type of the first failing test, for the single-shot runs classified "exception"
    out["single_shot_exception_types"] = dict(
        Counter(
            r["attempts"][0]["hidden"]["detail"].split(" in ")[0]
            for r in records
            if r["single_shot_status"] == "exception"
        ).most_common()
    )
    triggered = [r for r in records if not r["attempts"][0]["public"]["passed"]]
    out["repair"] = {
        "runs": len(records),
        "public_failed_round0": len(triggered),
        "public_fixed": sum(r["attempts"][-1]["public"]["passed"] for r in triggered),
        "hidden_fixed": sum(r["repair_pass"] and not r["single_shot_pass"] for r in records),
        "hidden_broken": sum(r["single_shot_pass"] and not r["repair_pass"] for r in records),
        "public_pass_hidden_fail_round0": sum(
            r["attempts"][0]["public"]["passed"] and not r["attempts"][0]["hidden"]["passed"]
            for r in records
        ),
    }
    first = [r["attempts"][0] for r in records]
    every = [a for r in records for a in r["attempts"]]
    out["tokens"] = {
        "completion_tokens_mean_round0": round(
            sum(a["completion_tokens"] for a in first) / len(first), 1
        ),
        "truncated_round0": sum(a["finish_reason"] == "length" for a in first),
        "truncated_any_round": sum(a["finish_reason"] == "length" for a in every),
        "max_completion_tokens": max(a["completion_tokens"] for a in every),
        "completion_tokens_total": sum(a["completion_tokens"] for a in every),
    }
    return out


def greedy_repair(records: list[dict]) -> dict:
    """What the repair rounds of the greedy runs did. A task is repaired when its round-0 code
    fails the prompt's examples (the public tests). For those tasks: how many pass the examples
    after the last round, how many change their hidden-test result, how many got the round-0 code
    back unchanged in every round, and the public and hidden tests passed in round 0 and in the
    last round. feedback: the repair-feedback versions of the records (prompts.FEEDBACK_VERSION;
    records without the field were repaired with v1)."""
    repaired = [r for r in records if not r["attempts"][0]["public"]["passed"]]

    def tests_passed(kind: str, index: int) -> int:
        return sum(r["attempts"][index][kind].get("n_passed", 0) for r in repaired)

    return {
        "feedback": sorted({r.get("repair_feedback", "v1") for r in records}),
        "tasks_repaired": len(repaired),
        "examples_pass_after_repair": sum(r["attempts"][-1]["public"]["passed"] for r in repaired),
        "hidden_fixed": sum(r["repair_pass"] and not r["single_shot_pass"] for r in records),
        "hidden_broken": sum(r["single_shot_pass"] and not r["repair_pass"] for r in records),
        "code_unchanged_every_round": sum(
            all(a.get("code") == r["attempts"][0].get("code") for a in r["attempts"][1:])
            for r in repaired
        ),
        "public_tests_passed_round0_last": [tests_passed("public", 0), tests_passed("public", -1)],
        "hidden_tests_passed_round0_last": [tests_passed("hidden", 0), tests_passed("hidden", -1)],
    }


def pass1_minus_greedy(greedy_records: list[dict], sampled: list[dict], task_ids: list[str]):
    """pass@1 of the sampled runs minus the greedy single-shot pass rate, in points, as (mean,
    low, high) of a paired bootstrap over tasks; None unless both cover every task."""
    greedy, _, _ = _split(greedy_records, task_ids)
    _, samples, n = _split(sampled, task_ids)
    if n == 0 or any(t not in greedy for t in task_ids):
        return None
    g = [float(greedy[t]["single_shot_pass"]) for t in task_ids]
    p1 = [pass_at_k(n, sum(r["single_shot_pass"] for r in samples[t]), 1) for t in task_ids]
    return [round(100 * d, 1) for d in paired_bootstrap_diff(g, p1)]


# summary.json key of the paired comparison of the two sets of samples
TEMPERATURE_GAP = f"T={LOW_T}_minus_T={TEMPERATURE}_points"


def _points(diff) -> list[float]:
    """(mean, low, high) of a difference of shares, in points (no -0.0)."""
    return [round(100 * d, 1) + 0.0 for d in diff]


def low_minus_main(main_records: list[dict], low_records: list[dict], task_ids: list[str]):
    """The samples at LOW_T minus the samples at TEMPERATURE, paired by task, in points as (mean,
    low, high) of a paired bootstrap over tasks: pass@1, and the share of hidden tests passed
    (mean over a task's samples) when results/validation.json has every task. None unless both
    sets have a sample of every task."""
    _, main, n = _split(main_records, task_ids)
    _, low, n_low = _split(low_records, task_ids)
    if n == 0 or n_low == 0:
        return None

    def p1(samples, n):
        return [pass_at_k(n, sum(r["single_shot_pass"] for r in samples[t]), 1) for t in task_ids]

    out = {"pass@1": _points(paired_bootstrap_diff(p1(main, n), p1(low, n_low)))}
    expected = _expected_tests()
    if all(t in expected for t in task_ids):

        def hidden(samples):
            return [
                sum(
                    min(1.0, r["attempts"][0]["hidden"]["n_passed"] / expected[t])
                    for r in samples[t]
                )
                / len(samples[t])
                for t in task_ids
            ]

        out["hidden_tests_passed"] = _points(paired_bootstrap_diff(hidden(main), hidden(low)))
    return out


def task_values(records: list[dict], task_ids: list[str], temperature: float) -> dict:
    """Per task, the values that model_differences compares, each only if every task has it:
    greedy solved (0 or 1), the share of hidden tests that the greedy round-0 code passes, and
    pass@1 of the samples (taken at `temperature`)."""
    greedy, samples, n = _split(records, task_ids)
    out = {}
    if all(t in greedy for t in task_ids):
        out["greedy"] = [float(greedy[t]["single_shot_pass"]) for t in task_ids]
        expected = _expected_tests()
        if all(t in expected for t in task_ids):
            out["greedy_hidden_tests_passed"] = [
                min(1.0, greedy[t]["attempts"][0]["hidden"]["n_passed"] / expected[t])
                for t in task_ids
            ]
    if n > 0:
        out[f"pass@1_T={temperature}"] = [
            pass_at_k(n, sum(r["single_shot_pass"] for r in samples[t]), 1) for t in task_ids
        ]
    return out


def model_differences(values: dict) -> dict:
    """For each pair of models in MODELS order, the later (larger) one minus the earlier one,
    paired by task, in points as (mean, low, high) of a paired bootstrap over tasks, for every
    value of task_values that both have. `values`: {tag: task_values(...)}."""
    tags = [t for t, _ in MODELS if t in values]
    out = {}
    for i, a in enumerate(tags):
        for b in tags[i + 1 :]:
            out[f"{b} minus {a}"] = {
                key: _points(paired_bootstrap_diff(values[a][key], values[b][key]))
                for key in values[a]
                if key in values[b]
            }
    return out


# Statuses of a run in which every hidden test ran to an outcome (no syntax error, import failure,
# time limit, crash or harness access), so a failed test is a rule the code got wrong.
ALL_TESTS_RAN = ("passed", "wrong answer", "no error raised", "exception")


# The rule kind that the per-task view compares every other kind with: every task has one.
BASE_KIND = "main behaviour"


def rule_following(records: list[dict], tasks) -> dict:
    """Per rule kind (tasks/<id>/task.json, test_rules): of the hidden test functions of that
    kind, the share that pass in every case, over the single-shot (round-0) runs in which all
    tests ran. A test function counts as passed when no stored failed test has its name.

    The pooled share gives more weight to tasks with more tests of a kind and more counted runs.
    per_task weights every task the same: for each task, the share of its tests of the kind that
    pass, averaged over the task's counted runs; then the mean over the tasks that have tests of
    that kind, with a bootstrap interval over those tasks, and the difference from BASE_KIND
    within the same tasks (paired bootstrap)."""
    by_id = {t.id: t for t in tasks}
    checks: Counter = Counter()
    passed: Counter = Counter()
    per_run: dict = defaultdict(lambda: defaultdict(list))  # kind -> task -> share per run
    runs = [r for r in records if r["single_shot_status"] in ALL_TESTS_RAN]
    for r in runs:
        task = by_id[r["task"]]
        failed = {t["test"].split("[")[0] for t in r["attempts"][0]["hidden"]["failed_tests"]}
        ok_by_kind = defaultdict(list)
        for test, kind in task.test_rules:
            checks[kind] += 1
            passed[kind] += test not in failed
            ok_by_kind[kind].append(test not in failed)
        for kind, ok in ok_by_kind.items():
            per_run[kind][task.id].append(sum(ok) / len(ok))
    # per task, in the order of `tasks`, so the bootstrap does not depend on the order of runs
    task_mean = {
        k: {
            t.id: sum(per_run[k][t.id]) / len(per_run[k][t.id]) for t in tasks if t.id in per_run[k]
        }
        for k in RULE_KINDS
    }
    per_task = {}
    for k in RULE_KINDS:
        if not task_mean[k]:
            continue
        per_task[k] = {"tasks": len(task_mean[k]), **_mean_ci(list(task_mean[k].values()))}
        both = [t for t in task_mean[k] if t in task_mean[BASE_KIND]]
        if k != BASE_KIND and both:
            base = [task_mean[BASE_KIND][t] for t in both]
            per_task[k]["minus_main_behaviour_points"] = _points(
                paired_bootstrap_diff(base, [task_mean[k][t] for t in both])
            )
            per_task[k]["tasks_with_main_behaviour"] = len(both)
    return {
        "runs": len(runs),
        "runs_excluded": len(records) - len(runs),
        "by_kind": {
            k: {
                "checks": checks[k],
                "passed": passed[k],
                "pct": round(100 * passed[k] / checks[k], 1),
            }
            for k in RULE_KINDS
            if checks[k]
        },
        "per_task": per_task,
    }


def by_group(records: list[dict], tasks, field: str, groups) -> dict:
    """Greedy single-shot and with-repair pass rate per category or difficulty.

    All models have a greedy run, so this is the one comparable breakdown.
    """
    greedy, samples, _ = _split(records, [t.id for t in tasks])
    out = {}
    for g in groups:
        ids = [t.id for t in tasks if getattr(t, field) == g]
        ids = [i for i in ids if i in greedy]
        if not ids:
            continue
        row = {
            "n_tasks": len(ids),
            "greedy_single": round(
                100 * sum(greedy[i]["single_shot_pass"] for i in ids) / len(ids), 1
            ),
            "greedy_repair": round(100 * sum(greedy[i]["repair_pass"] for i in ids) / len(ids), 1),
        }
        if all(samples[i] for i in ids):
            row["sample_pass@1"] = round(
                100
                * sum(sum(r["single_shot_pass"] for r in samples[i]) / len(samples[i]) for i in ids)
                / len(ids),
                1,
            )
        out[g] = row
    return out


def _style(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=TEXT, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _coverage(model: dict, summary: dict) -> str:
    n = model.get("greedy", {}).get("tasks", summary["n_tasks"])
    return "" if n == summary["n_tasks"] else f" ({n} of {summary['n_tasks']} tasks)"


def _metric(summary: dict, tag: str, metric: tuple[str, str]) -> dict | None:
    source, key = metric
    if source == "greedy":
        g = summary["models"].get(tag, {}).get("greedy", {})
        return g.get("with_repair" if key == "repair" else "single_shot")
    s = summary["models"] if source == "main" else summary.get("low_temperature", {})
    return s.get(tag, {}).get("single_shot", {}).get(key)


def passk_groups(summary: dict) -> tuple[list, bool]:
    """The bar groups of plot_passk, as ((source, key), label), and whether repair changed a
    greedy result. Greedy with repair is a group only if it did; pass@5 (one model) is left to
    the table, and a group no model has is dropped."""
    models = summary["models"]
    repair_changed = any(
        s.get("greedy", {}).get("with_repair") != s.get("greedy", {}).get("single_shot")
        for s in models.values()
    )
    metrics = [(("greedy", "single"), "greedy\n(T = 0)")]
    if repair_changed:
        metrics.append((("greedy", "repair"), "greedy +\n2 repair rounds"))
    for source, temp in (("low", LOW_T), ("main", TEMPERATURE)):
        metrics += [((source, f"pass@{k}"), f"pass@{k}\n(T = {temp})") for k in (1, 3)]
    tags = [t for t, _ in MODELS if t in models]
    return [m for m in metrics if any(_metric(summary, t, m[0]) for t in tags)], repair_changed


def plot_passk(summary: dict) -> Path:
    """Bars per model: greedy, and pass@1 and pass@3 from the samples at both temperatures
    (passk_groups)."""
    models = summary["models"]
    metrics, repair_changed = passk_groups(summary)
    tags = [t for t, _ in MODELS if t in models]
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=150)
    width = 0.8 / len(tags)
    for mi, tag in enumerate(tags):
        s = models[tag]
        n, n_low = (
            s.get("samples_per_task", 0),
            summary.get("low_temperature", {}).get(tag, {}).get("samples_per_task", 0),
        )
        label = f"{dict(MODELS)[tag]}{_coverage(s, summary)}, n = {n} (T = {TEMPERATURE})" + (
            f" and {n_low} (T = {LOW_T}) samples" if n_low else " samples"
        )
        for xi, (metric, _) in enumerate(metrics):
            x = xi + (mi - (len(tags) - 1) / 2) * width
            v = _metric(summary, tag, metric)
            if not v:
                ax.text(
                    x,
                    1.5,
                    "not run",
                    rotation=90,
                    ha="center",
                    va="bottom",
                    fontsize=6.5,
                    color=MUTED,
                    clip_on=True,
                )
                continue
            ax.bar(x, v["value"], width * 0.9, color=COLORS[tag], label=label)
            ax.errorbar(
                x,
                v["value"],
                yerr=[[v["value"] - v["ci95"][0]], [v["ci95"][1] - v["value"]]],
                color=TEXT,
                linewidth=0.7,
                capsize=1.5,
            )
            ax.text(
                x,
                v["ci95"][1] + 1.2,
                f"{v['value']:.0f}",
                ha="center",
                va="bottom",
                fontsize=6.5,
                color=TEXT,
            )
    ax.set_xlim(-0.5, len(metrics) - 0.5)
    ax.set_xticks(range(len(metrics)), [m[1] for m in metrics], fontsize=8)
    ax.set_ylabel("tasks solved (%)", fontsize=9, color=TEXT)
    ax.set_ylim(0, 100)
    _style(ax)
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles, strict=False))
    ax.legend(uniq.values(), uniq.keys(), frameon=False, fontsize=7.5, loc="upper left")
    note = (
        ""
        if repair_changed
        else "\nTwo repair rounds changed no greedy result, so greedy with repair is not drawn."
    )
    ax.set_title(
        f"Share of the {summary['n_tasks']} tasks whose hidden tests all pass, "
        "per model and scoring rule\n"
        "(pass@k: unbiased estimate from n samples per task; "
        f"error bars: 95 % bootstrap interval over tasks){note}",
        fontsize=9,
        color=TEXT,
        loc="left",
    )
    fig.tight_layout()
    out = IMAGES / "pass_at_k.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def plot_heatmap(summary: dict) -> Path:
    # only models with a greedy result on every task, so each cell has the same denominator
    """Write the per-category heatmap figure and return its path."""
    tags = [
        t
        for t, _ in MODELS
        if summary["models"].get(t, {}).get("greedy", {}).get("tasks") == summary["n_tasks"]
    ]
    cats = [c for c in CATEGORIES if all(c in summary["by_category"][t] for t in tags)]
    data = [[summary["by_category"][t][c]["greedy_single"] for t in tags] for c in cats]
    fig, ax = plt.subplots(figsize=(6.2, 4.4), dpi=150)
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    for i, row in enumerate(data):
        for j, v in enumerate(row):
            ax.text(
                j,
                i,
                f"{v:.0f}",
                ha="center",
                va="center",
                fontsize=8,
                color="white" if v > 60 else TEXT,
            )
    n = {c: summary["by_category"][tags[0]][c]["n_tasks"] for c in cats}
    ax.set_yticks(range(len(cats)), [f"{c} ({n[c]})" for c in cats], fontsize=8)
    ax.set_xticks(range(len(tags)), [dict(MODELS)[t] for t in tags], fontsize=8)
    ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax, fraction=0.04)
    cb.set_label("tasks solved, greedy single-shot (%)", fontsize=8)
    cb.ax.tick_params(labelsize=7)
    ax.set_title(
        "Greedy single-shot pass rate by task category\n(number of tasks in brackets)",
        fontsize=9,
        color=TEXT,
        loc="left",
    )
    fig.tight_layout()
    out = IMAGES / "category_heatmap.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def plot_failures(summary: dict) -> Path:
    """Write the single-shot outcome figure and return its path."""
    tags = [t for t, _ in MODELS if t in summary["models"]]
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    for i, tag in enumerate(tags):
        counts = summary["models"][tag]["single_shot_status"]
        total = sum(counts.values())
        left = 0.0
        for st in STATUSES:
            share = 100 * counts.get(st, 0) / total
            if share:
                ax.barh(
                    i,
                    share,
                    left=left,
                    color=STATUS_COLORS[st],
                    edgecolor="white",
                    linewidth=1,
                    label=st,
                    hatch="//" if st in ("no code", "crash") else None,
                )
                if share >= 6:
                    ax.text(
                        left + share / 2,
                        i,
                        f"{share:.0f}",
                        ha="center",
                        va="center",
                        fontsize=7,
                        color="white"
                        if st in ("passed", "exception", "timeout", "crash")
                        else TEXT,
                    )
                left += share
    ax.set_yticks(
        range(len(tags)),
        [
            f"{dict(MODELS)[t]}\n({sum(summary['models'][t]['single_shot_status'].values())} runs)"
            for t in tags
        ],
        fontsize=8,
    )
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of single-shot runs (%)", fontsize=9, color=TEXT)
    ax.invert_yaxis()
    _style(ax)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.grid(axis="y", visible=False)
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles, strict=False))
    ax.legend(
        uniq.values(),
        uniq.keys(),
        frameon=False,
        fontsize=7,
        ncol=5,
        loc="upper left",
        bbox_to_anchor=(0, -0.2),
    )
    ax.set_title(
        "Outcome of every single-shot run on the hidden tests (first failure reason per run)",
        fontsize=9,
        color=TEXT,
        loc="left",
    )
    fig.tight_layout()
    out = IMAGES / "failure_types.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def rule_kinds_per_task(rf: dict, tags: list[str]) -> list[str]:
    """The Markdown tables of the per-task view of rule following (rule_following, per_task)."""
    per_task = {t: rf[t].get("per_task", {}) for t in tags}
    kinds = [k for k in RULE_KINDS if any(k in per_task[t] for t in tags)]
    if not kinds:
        return []

    def tasks_cell(kind: str, key: str) -> str:
        counts = [str(per_task[t].get(kind, {}).get(key, "-")) for t in tags]
        return counts[0] if len(set(counts)) == 1 else " / ".join(counts)

    header = "| Rule kind | tasks | " + " | ".join(dict(MODELS)[t] for t in tags) + " |"
    rule = "|---|---|" + "---|" * len(tags)
    lines = [
        "",
        "Per task: for each task, the share of its test functions of that kind that pass in every "
        "case, averaged over the task's runs counted above; then the mean over the tasks that "
        "have tests of that kind, with the 95 % bootstrap interval over those tasks. Every task "
        "counts once, whatever its number of tests and runs.",
        "",
        header,
        rule,
    ]
    for kind in kinds:
        cells = [per_task[t].get(kind) for t in tags]
        lines.append(
            f"| {kind} | {tasks_cell(kind, 'tasks')} | "
            + " | ".join(cell_ci(c) for c in cells)
            + " |"
        )
    diff_kinds = [
        k
        for k in kinds
        if any("minus_main_behaviour_points" in per_task[t].get(k, {}) for t in tags)
    ]
    if diff_kinds:
        lines += [
            "",
            f"Per task, minus {BASE_KIND} in the same task: points, with the 95 % paired "
            "bootstrap interval over the tasks that have both kinds.",
            "",
            header,
            rule,
        ]
        for kind in diff_kinds:
            cells = [per_task[t].get(kind, {}).get("minus_main_behaviour_points") for t in tags]
            lines.append(
                f"| {kind} | {tasks_cell(kind, 'tasks_with_main_behaviour')} | "
                + " | ".join(f"{d[0]} ({d[1]} to {d[2]})" if d else "-" for d in cells)
                + " |"
            )
    return lines


def cell_ci(v: dict | None) -> str:
    """A share with its interval, as "value (low-high)", or "-"."""
    return f"{v['value']} ({v['ci95'][0]}-{v['ci95'][1]})" if v else "-"


def markdown(summary: dict) -> str:
    """Render `summary` as the Markdown results tables."""
    lines = [
        "# Results",
        "",
        "Share of tasks whose hidden tests all pass, in %, "
        "with the 95 % bootstrap interval over tasks in brackets. "
        "n = temperature-0.8 samples per task (scored single-shot); "
        "pass@k uses the unbiased estimator. "
        "Hidden tests passed: the share of a task's hidden tests that the greedy round-0 code "
        "passes, mean over tasks. Above the stub baseline: the same, counting only the tests "
        "beyond the most that one of the three stubs with no task logic passes on that task "
        "(results/validation.json), out of the tests that stub fails, and 0 for a task where the "
        "code passes no more tests than the stub.",
        "",
        "| Model | tasks | greedy | greedy + repair | hidden tests passed, greedy "
        "| above the stub baseline, greedy | n | pass@1 | pass@3 | pass@5 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    cell = cell_ci

    def share_cell(g, key):
        if f"{key}_ci95" not in g:
            return g.get(f"{key}_pct", "-")
        return cell({"value": g[f"{key}_pct"], "ci95": g[f"{key}_ci95"]})

    for tag, label in MODELS:
        s = summary["models"].get(tag)
        if not s:
            lines.append(f"| {label} | not run | | | | | | | | |")
            continue
        g = s.get("greedy", {})
        lines.append(
            f"| {label} | {g.get('tasks', '-')} | {cell(g.get('single_shot'))} | "
            f"{cell(g.get('with_repair'))} | "
            f"{share_cell(g, 'hidden_tests_passed')} | "
            f"{share_cell(g, 'hidden_tests_above_stub')} | {s['samples_per_task']} | "
            + " | ".join(cell(s.get("single_shot", {}).get(f"pass@{k}")) for k in (1, 3, 5))
            + " |"
        )
    differences = summary.get("model_differences_points", {})
    if differences:
        columns = [
            ("greedy", "greedy"),
            ("greedy_hidden_tests_passed", "hidden tests passed, greedy"),
            (f"pass@1_T={TEMPERATURE}", f"pass@1, T = {TEMPERATURE}"),
            (f"pass@1_T={LOW_T}", f"pass@1, T = {LOW_T}"),
        ]
        names = dict(MODELS)
        lines += [
            "",
            "## Model differences",
            "",
            "For each pair of models, the larger minus the smaller, paired by task: points, with "
            "the 95 % paired bootstrap interval over tasks.",
            "",
            "| Models | " + " | ".join(label for _, label in columns) + " |",
            "|---|" + "---|" * len(columns),
        ]
        for pair, d in differences.items():
            b, a = pair.split(" minus ")
            lines.append(
                f"| {names.get(b, b)} - {names.get(a, a)} | "
                + " | ".join(
                    f"{d[k][0]} ({d[k][1]} to {d[k][2]})" if k in d else "-" for k, _ in columns
                )
                + " |"
            )
    repairs = [
        (label, g[key])
        for tag, label in MODELS
        for g in [summary["models"].get(tag, {}).get("greedy", {})]
        for key in ("repair_superseded", "repair")
        if key in g
    ]
    if repairs:
        lines += [
            "",
            "## Repair rounds (greedy)",
            "",
            "Tasks whose round-0 code fails the prompt's examples (the public tests) get up to two "
            "repair rounds. Feedback v1: test name and pytest's short message; v2: the failing "
            "test's code and pytest's full assert message. The v1 records are in "
            "superseded.jsonl.",
            "",
            "| Model | feedback | tasks repaired | examples pass after repair | hidden result "
            "fixed | code unchanged in every round | public tests passed, round 0 / last "
            "| hidden tests passed, round 0 / last |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for label, r in repairs:
            pub, hid = r["public_tests_passed_round0_last"], r["hidden_tests_passed_round0_last"]
            lines.append(
                f"| {label} | {', '.join(r['feedback'])} | {r['tasks_repaired']} | "
                f"{r['examples_pass_after_repair']} | {r['hidden_fixed']} | "
                f"{r['code_unchanged_every_round']} | {pub[0]} / {pub[1]} | {hid[0]} / {hid[1]} |"
            )
    low = summary.get("low_temperature", {})
    if low:
        lines += [
            "",
            "## Sampling temperature",
            "",
            "Sampled runs at both temperatures, scored single-shot: pass@k, pass@1 minus the "
            "greedy pass rate (points, paired bootstrap interval over tasks), tasks solved by at "
            "least one sample, and the share of hidden tests passed (mean over runs), also above "
            "the stub baseline.",
            "",
            "| Model | T | n | pass@1 | pass@3 | pass@1 - greedy | tasks solved by a sample "
            "| hidden tests passed | above the stub baseline |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        gap = summary.get("pass@1_minus_greedy_points", {})
        for tag, label in MODELS:
            for temp, s in ((TEMPERATURE, summary["models"].get(tag)), (LOW_T, low.get(tag))):
                if s and s.get("samples_per_task"):
                    d = gap.get(tag, {}).get(f"T={temp}")
                    lines.append(
                        f"| {label} | {temp} | {s['samples_per_task']} | "
                        + " | ".join(cell(s["single_shot"].get(f"pass@{k}")) for k in (1, 3))
                        + (f" | {d[0]} ({d[1]} to {d[2]})" if d else " | -")
                        + f" | {s['tasks_solved_by_any_sample']} | "
                        f"{s.get('sampled_hidden_tests_passed_pct', '-')} | "
                        f"{s.get('sampled_hidden_tests_above_stub_pct', '-')} |"
                    )
        temperature_gap = summary.get(TEMPERATURE_GAP, {})
        if temperature_gap:
            lines += [
                "",
                f"T = {LOW_T} minus T = {TEMPERATURE}, paired by task, in points with the 95 % "
                "paired bootstrap interval over tasks: pass@1, and the share of hidden tests "
                "passed (mean over a task's samples).",
                "",
                "| Model | pass@1 | hidden tests passed |",
                "|---|---|---|",
            ]
            for tag, label in MODELS:
                d = temperature_gap.get(tag)
                if d:
                    lines.append(
                        f"| {label} | "
                        + " | ".join(
                            f"{v[0]} ({v[1]} to {v[2]})" if v else "-"
                            for v in (d.get("pass@1"), d.get("hidden_tests_passed"))
                        )
                        + " |"
                    )
    rf = summary.get("rule_following", {})
    tags = [t for t, _ in MODELS if t in rf]
    if tags:
        lines += [
            "",
            "## Rule following",
            "",
            "Share of hidden test functions that pass in every case, by the kind of prompt rule "
            "they check (task.json, test_rules), over the single-shot runs (greedy and the n "
            "samples) in which every test ran.",
            "",
            "| Rule kind | " + " | ".join(dict(MODELS)[t] for t in tags) + " |",
            "|---|" + "---|" * len(tags),
        ]
        for kind in RULE_KINDS:
            cells = [rf[t]["by_kind"].get(kind) for t in tags]
            if any(cells):
                lines.append(
                    f"| {kind} | "
                    + " | ".join(
                        f"{c['pct']} ({c['passed']}/{c['checks']})" if c else "-" for c in cells
                    )
                    + " |"
                )
        lines.append(
            "| runs (left out) | "
            + " | ".join(f"{rf[t]['runs']} ({rf[t]['runs_excluded']})" for t in tags)
            + " |"
        )
        lines += rule_kinds_per_task(rf, tags)
    lines += [
        "",
        "## Per task",
        "",
        "Greedy single-shot status; in brackets, how many of the n samples passed.",
        "",
        "| Task | category | difficulty | " + " | ".join(label for _, label in MODELS) + " |",
        "|---|---|---|" + "---|" * len(MODELS),
    ]
    for row in summary["per_task"]:
        lines.append(
            f"| {row['task']} | {row['category']} | {row['difficulty']} | "
            + " | ".join(row.get(t, "-") for t, _ in MODELS)
            + " |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Command-line entry point: aggregate all results into summary.json, summary.md and figures."""
    tasks = load_tasks()
    ids = [t.id for t in tasks]
    summary: dict = {
        "n_tasks": len(tasks),
        "models": {},
        "by_category": {},
        "by_difficulty": {},
        "low_temperature": {},
        "pass@1_minus_greedy_points": {},
        TEMPERATURE_GAP: {},
        "model_differences_points": {},
        "rule_following": {},
        "per_task": [],
    }
    current = {t.id: prompt_sha(t) for t in tasks}
    per_model = {}
    values = {}  # per-task values for model_differences
    for tag, _ in MODELS:
        recs = load(tag, current)
        if not recs:
            continue
        per_model[tag] = recs
        summary["models"][tag] = model_summary(recs, ids)
        # the greedy repair rounds as first run, before the repair feedback changed
        before = [
            r
            for r in load(tag, current, "superseded.jsonl")
            if r["sample"] == "greedy" and r.get("superseded") == "repair feedback changed"
        ]
        if before and "greedy" in summary["models"][tag]:
            summary["models"][tag]["greedy"]["repair_superseded"] = greedy_repair(before)
        meta_path = ROOT / "results" / tag / "run_meta.json"
        if meta_path.exists():
            # every invocation of minibench.run, including work later superseded by a prompt
            # fix; the sessions of minibench.repair_rerun (kind "repair rerun") are counted apart
            runs = json.loads(meta_path.read_text())["runs"]
            summary["models"][tag]["wall_seconds"] = sum(
                r["wall_seconds"] for r in runs if "kind" not in r
            )
            summary["models"][tag]["repair_rerun_wall_seconds"] = sum(
                r["wall_seconds"] for r in runs if r.get("kind") == "repair rerun"
            )
            summary["models"][tag]["runs"] = [
                {
                    k: r.get(k)
                    for k in (
                        "date",
                        "kind",
                        "jobs_done",
                        "wall_seconds",
                        "greedy",
                        "samples_requested",
                        "hardware",
                    )
                }
                for r in runs
            ]
        greedy, samples, _ = _split(recs, ids)
        used = list(greedy.values()) + [r for t in ids for r in samples[t]]
        summary["rule_following"][tag] = rule_following(used, tasks)
        low = load(f"{tag}-t{LOW_T}", current)
        if low and _split(low, ids)[2] > 0:  # at least one sample of every task
            summary["low_temperature"][tag] = {"temperature": LOW_T, **model_summary(low, ids)}
        values[tag] = task_values(recs, ids, TEMPERATURE)
        if low:
            values[tag].update(task_values(low, ids, LOW_T))
        gaps = {f"T={TEMPERATURE}": pass1_minus_greedy(recs, recs, ids)}
        if low and _split(low, ids)[2] > 0:
            gaps[f"T={LOW_T}"] = pass1_minus_greedy(recs, low, ids)
            temperature_gap = low_minus_main(recs, low, ids)
            if temperature_gap:
                summary[TEMPERATURE_GAP][tag] = temperature_gap
        summary["pass@1_minus_greedy_points"][tag] = {k: v for k, v in gaps.items() if v}
        summary["by_category"][tag] = by_group(recs, tasks, "category", CATEGORIES)
        summary["by_difficulty"][tag] = by_group(recs, tasks, "difficulty", DIFFICULTIES)
    summary["model_differences_points"] = model_differences(values)
    for t in tasks:
        row = {"task": t.id, "category": t.category, "difficulty": t.difficulty}
        for tag, recs in per_model.items():
            g = next((r for r in recs if r["task"] == t.id and r["sample"] == "greedy"), None)
            n = summary["models"][tag]["samples_per_task"]
            sampled = sorted(
                (r for r in recs if r["task"] == t.id and r["sample"] != "greedy"),
                key=lambda r: r["sample"],
            )[:n]
            cell = (
                g["single_shot_status"]
                + ("" if g["single_shot_pass"] or not g["repair_pass"] else " -> repaired")
                if g
                else "-"
            )
            if n:
                cell += f" ({sum(r['single_shot_pass'] for r in sampled)}/{n})"
            row[tag] = cell
        summary["per_task"].append(row)
    (ROOT / "results" / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (ROOT / "results" / "summary.md").write_text(markdown(summary))
    IMAGES.mkdir(parents=True, exist_ok=True)
    for f in (plot_passk(summary), plot_heatmap(summary), plot_failures(summary)):
        print(f)
    print(markdown(summary))


if __name__ == "__main__":
    main()
