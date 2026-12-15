"""Harness audit: checks for faults that would lower scores for reasons other than the model.

    python -m minibench.audit                  # offline checks -> results/harness_audit.json
    python -m minibench.audit --serving TAG    # checks against the running model server for TAG

Offline:
  reference_path     every reference solution, wrapped like a model reply, goes through the same
                     path as a reply: streamed token by token with the early stop, extracted,
                     run in the sandbox. All must pass.
  extraction         every stored reply is re-extracted with other rules (first, last, longest
                     block, all blocks joined) and the alternatives that differ are scored.
  stdlib             one sandbox run that imports and uses the standard-library modules a solution
                     may legitimately need; none may be blocked by the import hook, the socket
                     guard or sandbox-exec.
  sandbox_errors     failures recorded as ImportError / ModuleNotFoundError / PermissionError /
                     OSError, and whether the sandbox or the model caused them.
  finish_reasons     how every reply ended, and how close any came to max_tokens.
  spec_review        the hand review of the failing hidden tests against the prompts (see SPEC_REVIEW).

Online (needs the model server):
  serving            the chat template the server applies, the rendered prompt, the end-of-turn
                     token, and the token count of the longest stored conversation vs the context.
  continuation       every greedy round-0 reply was cut at the end of its first complete code
                     block. Greedy decoding is deterministic, so continuing from the cut shows what
                     the model would have written next; the full reply is then re-extracted with
                     every rule and scored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx

from . import prompts, sandbox
from .client import LLM_URL, ChatClient
from .extract import extract_code, fenced_blocks, has_complete_solution, python_blocks
from .jsonl import read_jsonl
from .run import expected_counts
from .tasks import ROOT, Task, load_tasks

OUT = ROOT / "results" / "harness_audit.json"
TAGS = ("qwen2.5-coder-1.5b", "llama-3.2-3b", "qwen2.5-coder-7b")

# Hand review of every hidden test that Qwen2.5-Coder 7B failed in the greedy run (and of the
# tests of the same kind in other tasks): does the prompt state the behaviour the test checks?
SPEC_REVIEW = {
    "reviewed": "every failing hidden test of the Qwen2.5-Coder 7B greedy run (24 tasks), plus every hidden "
    "test about input mutation, input size or recursion depth in all 29 tasks",
    "mismatches_fixed": [
        {
            "task": "a01_build_stages",
            "tests": ["test_does_not_mutate_input", "test_long_chain"],
            "problem": "the prompt did not say that deps must not be modified, nor that dependency chains can be "
            "longer than the recursion limit (the test builds a chain of 1,500 packages, so a correct "
            "recursive solution fails)",
            "fix": "prompt: '`deps` is not modified. Dependency chains can be longer than Python's recursion limit "
            "(for example 1,500 packages, each depending on the previous one).'",
        },
        {
            "task": "a04_first_fit_decreasing",
            "tests": ["test_returns_new_lists_input_unchanged"],
            "problem": "the prompt did not say that items must not be modified",
            "fix": "prompt: '`items` is not modified.'",
        },
        {
            "task": "a05_greedy_cover",
            "tests": ["test_input_not_mutated"],
            "problem": "the prompt did not say that the inputs must not be modified",
            "fix": "prompt: 'Neither `target` nor `scenes` is modified.'",
        },
        {
            "task": "d04_sparse_vector",
            "tests": ["test_dot_disjoint_and_large"],
            "problem": "the test uses vectors of length 10^9, so an operation that loops over all positions times "
            "out; the prompt stated no cost requirement",
            "fix": "prompt: 'The cost of every operation depends on the number of stored entries, not on `length`: "
            "a vector can be 10^9 long.'",
        },
        {
            "task": "n03_round_to_step",
            "tests": ["test_nearest[  4.2  -1-4]"],
            "problem": "the test passes a value with surrounding spaces and expects it to parse; the prompt did not "
            "say so (s03_semver_compare, by contrast, rejects a trailing space)",
            "fix": "prompt: 'Whitespace around a string `value` or `step` is ignored.'",
        },
    ],
    "checked_and_kept": [
        {
            "task": "s03_semver_compare",
            "test": "test_invalid[1.0.0 ]",
            "why": "the prompt gives the exact grammar and says to raise ValueError for anything that is not a valid "
            "version; a trailing space is not part of the grammar",
        },
        {
            "task": "m02_map_tiles",
            "test": "test_bad_zoom[1.5]",
            "why": "stated: zoom must be an integer from 0 to 24",
        },
        {
            "task": "c02_money",
            "test": "test_bad_currency[E1R], test_immutable, test_str_formats",
            "why": "stated: 3-letter uppercase code; assigning any attribute raises AttributeError; zero has no minus sign",
        },
        {
            "task": "b02_fix_flatten",
            "test": "test_very_deep_nesting",
            "why": "stated: 10,000 levels",
        },
        {
            "task": "b03_fix_merge_config",
            "test": "test_result_shares_nothing_with_inputs, test_only_base_returns_equal_copy",
            "why": "stated: the result shares no dict or list with either input",
        },
        {
            "task": "d01_ring_buffer",
            "test": "test_not_full_until_capacity",
            "why": "stated: negative indices count back from the newest item",
        },
        {
            "task": "d02_task_queue",
            "test": "test_large_queue_is_fast",
            "why": "stated: faster than O(n) on large queues",
        },
        {
            "task": "d03_bimap",
            "test": "test_duplicate_value_rejected_and_map_unchanged",
            "why": "stated",
        },
        {
            "task": "n02_stable_variance",
            "test": "test_non_finite",
            "why": "stated: ValueError for NaN or infinite values",
        },
        {
            "task": "n04_parse_number",
            "test": "test_valid, test_invalid",
            "why": "every case follows the table and the " "grouping rules in the prompt",
        },
        {
            "task": "the other failing tests",
            "test": "-",
            "why": "examples from the prompt or rules written out in it (m01, m03, n01, a02, a05, c01, c03, s01, s02, s04)",
        },
    ],
}

STDLIB_SOLUTION = r"""
from __future__ import annotations
import abc, bisect, collections, dataclasses, datetime, decimal, enum, fractions, functools, heapq
import itertools, json, math, operator, re, statistics, string, sys, typing, unicodedata, copy, random


def use_typing():
    T = typing.TypeVar("T")
    class P(typing.Protocol):
        def f(self) -> int: ...
    return typing.get_type_hints(lambda x: x) == {} and typing.Optional[int] is not None and T is not None


def use_dataclasses():
    @dataclasses.dataclass(frozen=True, slots=True, order=True)
    class Point:
        x: int
        y: int = 0
    p = Point(1)
    try:
        p.x = 2
    except dataclasses.FrozenInstanceError:
        return dataclasses.replace(p, y=3) == Point(1, 3) and dataclasses.asdict(p) == {"x": 1, "y": 0}
    return False


def use_functools():
    @functools.lru_cache(maxsize=None)
    def fib(n):
        return n if n < 2 else fib(n - 1) + fib(n - 2)
    @functools.total_ordering
    class V:
        def __init__(self, v): self.v = v
        def __eq__(self, o): return self.v == o.v
        def __lt__(self, o): return self.v < o.v
    return fib(80) == 23416728348467685 and V(1) <= V(2) and functools.reduce(operator.add, [1, 2, 3]) == 6


def use_itertools():
    return list(itertools.accumulate([1, 2, 3])) == [1, 3, 6] and len(list(itertools.permutations(range(4)))) == 24 \
        and list(itertools.pairwise("abc")) == [("a", "b"), ("b", "c")]


def use_collections():
    d = collections.deque(maxlen=2); d.extend([1, 2, 3])
    od = collections.OrderedDict(a=1); od.move_to_end("a")
    return list(d) == [2, 3] and collections.Counter("aab")["a"] == 2 and collections.defaultdict(list)["x"] == [] \
        and isinstance({}, collections.abc.Mapping) and collections.namedtuple("P", "x y")(1, 2).y == 2


def use_heapq():
    h = [5, 1, 4]; heapq.heapify(h); heapq.heappush(h, 0)
    return heapq.heappop(h) == 0 and heapq.nsmallest(2, [3, 1, 2]) == [1, 2]


def use_bisect():
    a = [1, 3, 3, 5]; bisect.insort(a, 4)
    return bisect.bisect_left(a, 3) == 1 and a == [1, 3, 3, 4, 5]


def use_re():
    return re.fullmatch(r"(?P<n>\d+)(?P<u>[dhms])", "15m").group("u") == "m" and re.sub(r"\s+", " ", "a  b") == "a b"


def use_math():
    return math.isclose(math.asinh(math.tan(0.5)), 0.5222381032119, rel_tol=1e-9) and math.isfinite(1.0) and math.comb(5, 2) == 10


def use_fractions():
    return fractions.Fraction(1, 3) + fractions.Fraction(1, 6) == fractions.Fraction(1, 2)


def use_decimal():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        third = decimal.Decimal(1) / decimal.Decimal(3)
    return decimal.Decimal("2.675").quantize(decimal.Decimal("0.01"), rounding=decimal.ROUND_HALF_EVEN) == decimal.Decimal("2.68") \
        and str(third)[:6] == "0.3333"


def use_json():
    return json.loads(json.dumps({"a": [1, 2.5, None]}, sort_keys=True)) == {"a": [1, 2.5, None]}


def use_string():
    return string.Template("$x-$y").substitute(x=1, y=2) == "1-2" and "a" in string.ascii_lowercase


def use_enum():
    class Level(enum.IntEnum):
        DEBUG = 10
        INFO = 20
    class Color(enum.Enum):
        RED = enum.auto()
    return Level["INFO"] > Level.DEBUG and Color.RED.value == 1


def use_abc():
    class Shape(abc.ABC):
        @abc.abstractmethod
        def area(self): ...
    class Square(Shape):
        def area(self): return 4
    try:
        Shape()
    except TypeError:
        return Square().area() == 4
    return False


def use_datetime():
    t = datetime.datetime.strptime("2026-03-14T09:26:53Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    return t.isoformat() == "2026-03-14T09:26:53+00:00" and datetime.datetime.fromisoformat("2024-02-29T00:00:00+00:00").day == 29


def use_misc():
    sys.setrecursionlimit(5000)
    def depth(n):
        return 0 if n == 0 else 1 + depth(n - 1)
    return depth(3000) == 3000 and statistics.fmean([1, 2, 3]) == 2.0 and unicodedata.name("…") == "HORIZONTAL ELLIPSIS" \
        and copy.deepcopy({"a": [1]}) == {"a": [1]} and 0 <= random.Random(1).random() < 1
"""

STDLIB_MODULES = (
    "typing",
    "dataclasses",
    "functools",
    "itertools",
    "collections",
    "heapq",
    "bisect",
    "re",
    "math",
    "fractions",
    "decimal",
    "json",
    "string",
    "enum",
    "abc",
    "datetime",
    "misc",
)
STDLIB_TESTS = "from solution import *\n\n" + "\n".join(
    f"def test_{m}():\n    assert use_{m}()\n" for m in STDLIB_MODULES
)


def _load(tag: str, with_superseded: bool = False) -> list[dict]:
    """A model's records; with_superseded adds the ones replaced after a prompt fix (still replies
    the harness produced and scored, so they count for the extraction and sandbox checks)."""
    names = ("samples.jsonl", "superseded.jsonl") if with_superseded else ("samples.jsonl",)
    recs = []
    for name in names:
        path = ROOT / "results" / tag / name
        if path.exists():
            recs += read_jsonl(path)
    return recs


def _stream_reply(text: str, entry_points, piece: int = 3) -> dict:
    """Streams text through ChatClient.complete in pieces of `piece` characters (about one token
    each), with the same early stop the runner uses."""
    chunks = [text[i : i + piece] for i in range(0, len(text), piece)]
    body = "".join(
        f"data: {json.dumps({'choices': [{'delta': {'content': c}, 'finish_reason': None}]})}\n\n"
        for c in chunks
    )
    body += f"data: {json.dumps({'choices': [{'delta': {}, 'finish_reason': 'stop'}]})}\n\ndata: [DONE]\n\n"
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, content=body.encode(), headers={"content-type": "text/event-stream"}
        )
    )
    client = ChatClient("http://mock", transport=transport)
    return client.complete(
        [], temperature=0, seed=0, stop_when=lambda t: has_complete_solution(t, entry_points)
    )


def reference_path(tasks: list[Task], expected: dict) -> dict:
    """Check that the reference solutions survive every reply layout the extractor handles."""
    wrappers = {
        "bare block": "```python\n{code}```",
        "prose, block, explanation, usage block": (
            "Here is the complete module.\n\n```python\n{code}```\n\n"
            "The functions follow every rule in the task. Example usage:\n\n"
            "```python\nprint('example')\n```\n"
        ),
    }

    def one(task: Task) -> dict:
        row = {"task": task.id}
        for name, wrapper in wrappers.items():
            reply = _stream_reply(wrapper.format(code=task.reference), task.entry_points)
            code, method = extract_code(reply["text"], task.entry_points)
            hidden = sandbox.run_tests(
                code,
                task.test_hidden,
                task.entry_points,
                task.timeout_s,
                expected_tests=expected.get(task.id),
            )
            public = sandbox.run_tests(code, task.test_public, task.entry_points, task.timeout_s)
            row[name] = {
                "stopped_early": reply["finish_reason"] == "stopped_by_client",
                "code_identical": code.strip() == task.reference.strip(),
                "extraction": method,
                "public": public.status,
                "hidden": hidden.status,
                "hidden_passed": hidden.n_passed,
            }
        row["ok"] = all(
            row[n]["hidden"] == "passed"
            and row[n]["public"] == "passed"
            and row[n]["code_identical"]
            for n in wrappers
        )
        return row

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(one, tasks))
    return {"tasks": len(rows), "all_pass": sum(r["ok"] for r in rows), "rows": rows}


def _alternatives(reply: str, entry_points) -> dict[str, str]:
    blocks = [b.strip("\n") + "\n" for b in python_blocks(reply)]
    alt = {"current rule": extract_code(reply, entry_points)[0]}
    if blocks:
        alt.update(
            {
                "first block": blocks[0],
                "last block": blocks[-1],
                "longest block": max(blocks, key=len),
                "all blocks joined": "\n\n".join(b.rstrip("\n") for b in blocks) + "\n",
            }
        )
    return alt


def _score_alternatives(reply: str, stored_code: str, task: Task, expected: dict) -> dict:
    out = {}
    for rule, code in _alternatives(reply, task.entry_points).items():
        if code == stored_code:
            out[rule] = "same code"
            continue
        r = sandbox.run_tests(
            code,
            task.test_hidden,
            task.entry_points,
            task.timeout_s,
            expected_tests=expected.get(task.id),
        )
        out[rule] = r.status
    return out


def extraction(tasks: dict[str, Task], expected: dict) -> dict:
    """Compare the stored code of each model with what the extractor recovers from its raw replies."""
    result = {}
    for tag in TAGS:
        attempts = [(r, a) for r in _load(tag, with_superseded=True) for a in r["attempts"]]
        if not attempts:
            continue
        n_blocks = Counter(len(python_blocks(a["reply"])) for _, a in attempts)
        prose_before = sum(bool(a["reply"].split("```")[0].strip()) for _, a in attempts)
        unclosed = sum(any(not b.closed for b in fenced_blocks(a["reply"])) for _, a in attempts)
        jobs = [
            (r, a)
            for r, a in attempts
            if any(
                code != a["code"]
                for code in _alternatives(a["reply"], tasks[r["task"]].entry_points).values()
            )
        ]
        with ThreadPoolExecutor(max_workers=3) as pool:
            scored = list(
                pool.map(
                    lambda ra: _score_alternatives(
                        ra[1]["reply"], ra[1]["code"], tasks[ra[0]["task"]], expected
                    ),
                    jobs,
                )
            )
        differing = [
            {
                "task": r["task"],
                "sample": r["sample"],
                "round": a["round"],
                "stored": a["hidden"]["status"],
                "alternatives": s,
            }
            for (r, a), s in zip(jobs, scored, strict=False)
        ]
        result[tag] = {
            "replies": len(attempts),
            "python_blocks_per_reply": dict(sorted(n_blocks.items())),
            "prose_before_first_block": prose_before,
            "reply_ends_inside_open_block": unclosed,
            "replies_where_another_rule_gives_different_code": len(differing),
            "replies_where_another_rule_passes_and_stored_fails": sum(
                any(v == "passed" for v in d["alternatives"].values()) and d["stored"] != "passed"
                for d in differing
            ),
            "differing": differing,
        }
    return result


def stdlib() -> dict:
    """Check that the sandbox does not block standard-library modules that solutions use."""
    r = sandbox.run_tests(
        STDLIB_SOLUTION, STDLIB_TESTS, [], timeout_s=20, expected_tests=len(STDLIB_MODULES)
    )
    failed = {t["test"]: f"{t['exc_type']}: {t['message'][:200]}" for t in r.failed_tests}
    return {
        "isolation": r.isolation,
        "status": r.status,
        "checked": list(STDLIB_MODULES) + ["asyncio (separate run)"],
        "passed": r.n_passed,
        "failed": failed,
        "detail": r.detail[:500],
        "asyncio": _asyncio_check(),
    }


def _asyncio_check() -> str:
    code = "import asyncio\n\ndef run():\n    async def f():\n        await asyncio.sleep(0)\n        return 7\n    return asyncio.run(f())\n"
    tests = "from solution import run\n\ndef test_asyncio():\n    assert run() == 7\n"
    r = sandbox.run_tests(code, tests, ["run"], timeout_s=10, expected_tests=1)
    return r.status if r.passed else f"{r.status}: {r.failed_tests[:1]} {r.detail[:200]}"


SANDBOX_SIGNATURES = (
    "only the standard library is available",
    "network access is disabled",
    "Operation not permitted",
    "sandbox",
)


def sandbox_errors() -> dict:
    """List failures of each model that came from the sandbox rather than from the solution."""
    out = {}
    for tag in TAGS:
        hits = []
        for r in _load(tag, with_superseded=True):
            for a in r["attempts"]:
                for kind in ("public", "hidden"):
                    res = a[kind]
                    msgs = [
                        (t["exc_type"], t.get("message", ""))
                        for t in res["failed_tests"]
                        if t["exc_type"]
                        in ("ImportError", "ModuleNotFoundError", "PermissionError", "OSError")
                    ]
                    if res["status"] in ("import error", "error at import"):
                        msgs.append((res["status"], res["detail"]))
                    for exc, msg in msgs:
                        hits.append(
                            {
                                "task": r["task"],
                                "sample": r["sample"],
                                "round": a["round"],
                                "tests": kind,
                                "error": f"{exc}: {msg[:200]}",
                                "caused_by_sandbox": any(s in msg for s in SANDBOX_SIGNATURES),
                            }
                        )
        out[tag] = {
            "failures": len(hits),
            "caused_by_sandbox": sum(h["caused_by_sandbox"] for h in hits),
            "list": hits,
        }
    return out


def finish_reasons() -> dict:
    """Count how each model's generations ended (stop, length, ...)."""
    out = {}
    for tag in TAGS:
        attempts = [a for r in _load(tag, with_superseded=True) for a in r["attempts"]]
        if not attempts:
            continue
        near = [a for a in attempts if a["completion_tokens"] >= 0.9 * a.get("max_tokens", 768)]
        out[tag] = {
            "attempts": len(attempts),
            "finish_reason": dict(Counter(a["finish_reason"] for a in attempts)),
            "length": sum(a["finish_reason"] == "length" for a in attempts),
            "max_completion_tokens": max(a["completion_tokens"] for a in attempts),
            "within_10pct_of_max_tokens": len(near),
        }
    return out


def offline() -> dict:
    """Run the audit checks that need no model server."""
    tasks = load_tasks()
    expected = expected_counts()
    return {
        "reference_path": reference_path(tasks, expected),
        "extraction": extraction({t.id: t for t in tasks}, expected),
        "stdlib": stdlib(),
        "sandbox_errors": sandbox_errors(),
        "finish_reasons": finish_reasons(),
        "spec_review": SPEC_REVIEW,
    }


# ---------------------------------------------------------------- online checks (model server)


def serving(tag: str, url: str) -> dict:
    """Check the chat template and generation settings of a running server for model `tag` at `url`."""
    http = httpx.Client(timeout=600)
    props = http.get(f"{url}/props").json()
    template = props.get("chat_template", "")
    task = next(t for t in load_tasks() if t.id == "a01_build_stages")
    msgs = prompts.first_messages(task.prompt)
    rendered = http.post(f"{url}/apply-template", json={"messages": msgs}).json()["prompt"]
    n_ctx = props.get("default_generation_settings", {}).get("n_ctx")
    # the longest conversation this model's stored runs sent (last repair round of the longest record)
    tasks = {t.id: t for t in load_tasks()}
    longest, longest_id = 0, None
    for r in _load(tag):
        conv = prompts.first_messages(tasks[r["task"]].prompt)
        for a in r["attempts"][:-1]:
            fb = prompts.feedback(
                sandbox.TestResult(
                    **{k: a["public"][k] for k in sandbox.TestResult.__dataclass_fields__}
                )
            )
            conv = conv + [
                {"role": "assistant", "content": a["reply"]},
                {"role": "user", "content": fb},
            ]
        text = http.post(f"{url}/apply-template", json={"messages": conv}).json()["prompt"]
        n = len(http.post(f"{url}/tokenize", json={"content": text}).json()["tokens"])
        if n > longest:
            longest, longest_id = n, f"{r['task']}/{r['sample']}"
    end_markers = {"<|im_end|>": "<|im_end|>" in template, "<|eot_id|>": "<|eot_id|>" in template}
    return {
        "model_path": props.get("model_path"),
        "build": props.get("build_info"),
        "n_ctx_per_slot": n_ctx,
        "chat_template_sha256": hashlib.sha256(template.encode()).hexdigest()[:16],
        "template_end_of_turn_markers": end_markers,
        "rendered_contains_system_prompt": prompts.SYSTEM in rendered,
        "rendered_contains_task_prompt": task.prompt.strip() in rendered,
        "rendered_head": rendered[:160],
        "rendered_tail": rendered[-80:],
        "longest_stored_prompt_tokens": longest,
        "longest_stored_prompt": longest_id,
        "longest_prompt_plus_max_tokens_fits": (longest + 1024 <= n_ctx) if n_ctx else None,
    }


def continuation(tag: str, url: str, n_predict: int = 320, workers: int = 4) -> dict:
    """Continues every greedy round-0 reply from where the early stop cut it."""
    http = httpx.Client(timeout=1800)
    tasks = {t.id: t for t in load_tasks()}
    expected = expected_counts()
    recs = [r for r in _load(tag) if r["sample"] == "greedy"]

    def one(r: dict) -> dict:
        a = r["attempts"][0]
        task = tasks[r["task"]]
        prefix = http.post(
            f"{url}/apply-template", json={"messages": prompts.first_messages(task.prompt)}
        ).json()["prompt"]
        body = http.post(
            f"{url}/completion",
            json={
                "prompt": prefix + a["reply"],
                "n_predict": n_predict,
                "temperature": 0,
                "cache_prompt": True,
            },
        ).json()
        cont = body.get("content", "")
        full = a["reply"] + cont
        alts = _score_alternatives(full, a["code"], task, expected)
        return {
            "task": r["task"],
            "stored": a["hidden"]["status"],
            "continued_tokens": body.get("tokens_predicted"),
            "ended_with": body.get("stop_type")
            or (
                "eos" if body.get("stopped_eos") else "limit" if body.get("stopped_limit") else "?"
            ),
            "python_blocks_in_full_reply": len(python_blocks(full)),
            "continuation_head": cont[:120],
            "alternatives": alts,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, recs))
    return {
        "replies": len(rows),
        "ended_with": dict(Counter(r["ended_with"] for r in rows)),
        "with_a_second_python_block": sum(r["python_blocks_in_full_reply"] > 1 for r in rows),
        "another_rule_passes_where_stored_fails": sum(
            r["stored"] != "passed" and any(v == "passed" for v in r["alternatives"].values())
            for r in rows
        ),
        "another_rule_fails_where_stored_passes": sum(
            r["stored"] == "passed"
            and any(v not in ("passed", "same code") for v in r["alternatives"].values())
            for r in rows
        ),
        "rows": rows,
    }


def main() -> None:
    """Command-line entry point: run the offline checks, or the serving checks with --serving."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--serving", default="", help="model tag whose server is running at --url")
    ap.add_argument("--url", default=LLM_URL)
    ap.add_argument("--no-continuation", action="store_true")
    args = ap.parse_args()
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    if args.serving:
        data.setdefault("serving", {})[args.serving] = serving(args.serving, args.url)
        if not args.no_continuation:
            data.setdefault("continuation", {})[args.serving] = continuation(args.serving, args.url)
        print(json.dumps({k: v for k, v in data["serving"][args.serving].items()}, indent=1))
        if not args.no_continuation:
            c = data["continuation"][args.serving]
            print(json.dumps({k: v for k, v in c.items() if k != "rows"}, indent=1))
    else:
        data.update(offline())
        ref = data["reference_path"]
        print(f"reference path: {ref['all_pass']}/{ref['tasks']} pass")
        for tag, e in data["extraction"].items():
            print(
                f"extraction {tag}: {json.dumps({k: v for k, v in e.items() if k != 'differing'})}"
            )
        print("stdlib:", json.dumps(data["stdlib"]))
        print(
            "sandbox errors:",
            {t: (v["failures"], v["caused_by_sandbox"]) for t, v in data["sandbox_errors"].items()},
        )
        print("finish reasons:", json.dumps(data["finish_reasons"]))
    OUT.write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    main()
