"""Checks against a running model server (python -m pytest -m slow, with LLM_URL set or a server
on 127.0.0.1:8082). Skipped in CI and whenever no server answers."""

import httpx
import pytest

from minibench import prompts
from minibench.client import LLM_URL

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def server():
    try:
        if httpx.get(f"{LLM_URL}/health", timeout=3).status_code == 200:
            return LLM_URL
    except httpx.HTTPError:
        pass
    pytest.skip("no model server running")


def test_chat_template_keeps_system_and_task_prompt(server):
    msgs = prompts.first_messages("Write `f()` that returns 1.\n")
    rendered = httpx.post(f"{server}/apply-template", json={"messages": msgs}, timeout=30).json()[
        "prompt"
    ]
    assert prompts.SYSTEM in rendered and "Write `f()` that returns 1." in rendered
    assert rendered.index(prompts.SYSTEM) < rendered.index("Write `f()`")


def test_greedy_reply_ends_with_end_of_turn(server):
    msgs = prompts.first_messages("Write `f()` that returns 1.\n")
    body = httpx.post(
        f"{server}/v1/chat/completions",
        timeout=300,
        json={"messages": msgs, "temperature": 0, "max_tokens": 200},
    ).json()
    assert (
        body["choices"][0]["finish_reason"] == "stop"
        and "def f" in body["choices"][0]["message"]["content"]
    )
