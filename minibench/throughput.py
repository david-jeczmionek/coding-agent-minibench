"""Measures generation throughput before a benchmark run.

Usage: python -m minibench.throughput --tag <model>

Sends one request, then `parallel` concurrent requests, each forced to generate `tokens` tokens
(ignore_eos), with a real task prompt. Reports tokens per second per request and in total, and
appends the numbers to results/throughput.json. The total rate with parallel requests is what
the budget for the sampled runs is planned from. The warm-up caches the prompt in one server slot
only, so the parallel measurement can include prompt evaluation on the other slots: it is a lower
bound on the decoding rate.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor

from . import prompts
from .client import LLM_URL, ChatClient
from .tasks import ROOT, load_tasks


def measure(client: ChatClient, parallel: int, tokens: int, prompt: str) -> dict:
    """Time `parallel` concurrent requests of `tokens` tokens each; return the measured rates."""
    msgs = prompts.first_messages(prompt)

    def one(i: int) -> dict:
        return client.complete(
            msgs, temperature=0.8, seed=1000 + i, max_tokens=tokens, ignore_eos=True
        )

    started = time.monotonic()
    with ThreadPoolExecutor(parallel) as pool:
        replies = list(pool.map(one, range(parallel)))
    wall = time.monotonic() - started
    generated = sum(r["completion_tokens"] for r in replies)
    return {
        "parallel": parallel,
        "tokens_per_request": tokens,
        "wall_seconds": round(wall, 1),
        "total_tokens_per_s": round(generated / wall, 1),
        "per_request_tokens_per_s": round(generated / parallel / wall, 1),
    }


def main() -> None:
    """Command-line entry point: measure throughput and append it to results/throughput.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--url", default=LLM_URL)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--tokens", type=int, default=128)
    args = ap.parse_args()
    client = ChatClient(args.url)
    client.wait_ready()
    prompt = next(t for t in load_tasks() if t.id == "a02_detect_events").prompt
    measure(client, 1, 16, prompt)  # warm-up: loads the prompt into the cache
    rows = [
        measure(client, 1, args.tokens, prompt),
        measure(client, args.parallel, args.tokens, prompt),
    ]
    path = ROOT / "results" / "throughput.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data[args.tag] = {
        "date": time.strftime("%Y-%m-%d %H:%M"),
        "server": client.server_props(),
        "runs": rows,
    }
    path.write_text(json.dumps(data, indent=1) + "\n")
    print(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
