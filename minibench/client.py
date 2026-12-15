"""Client for an OpenAI-compatible chat endpoint (llama.cpp's llama-server, vLLM, Ollama)."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable

import httpx

LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:8082")


class ChatClient:
    """Chat-completions client for an OpenAI-compatible server (llama-server, vLLM, Ollama)."""

    def __init__(
        self,
        url: str = LLM_URL,
        model: str = "local",
        timeout_s: float = 900.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.url = url.rstrip("/")
        self.model = model
        self._http = httpx.Client(timeout=timeout_s, transport=transport)

    def complete(
        self,
        messages: list[dict],
        temperature: float,
        seed: int,
        max_tokens: int = 1024,
        top_p: float = 0.95,
        stop_when: Callable[[str], bool] | None = None,
        **extra,
    ) -> dict:
        """Returns {"text", "finish_reason", "prompt_tokens", "completion_tokens", "seconds"}.

        With stop_when, the reply is streamed and the connection is closed as soon as
        stop_when(text so far) is true; llama-server then stops generating. This is how the
        harness skips the explanation some models write after the code block: on a CPU the
        generated tokens are the cost, and the text after the code is never used.
        finish_reason is then "stopped_by_client". Token counts come from llama-server's per-chunk
        timings (timings_per_token): prompt_tokens includes the part served from the prompt cache;
        a server without them falls back to counting streamed chunks (one token per chunk)."""
        started = time.monotonic()
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "seed": seed,
            "max_tokens": max_tokens,
            "cache_prompt": True,
            **extra,
        }
        if stop_when is None:
            r = self._http.post(f"{self.url}/v1/chat/completions", json=payload)
            r.raise_for_status()
            body = r.json()
            choice = body["choices"][0]
            usage = body.get("usage", {})
            return {
                "text": choice["message"].get("content") or "",
                "finish_reason": choice.get("finish_reason"),
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "seconds": round(time.monotonic() - started, 2),
            }
        text, chunks, finish, usage, timings = "", 0, None, {}, {}
        with self._http.stream(
            "POST",
            f"{self.url}/v1/chat/completions",
            json={**payload, "stream": True, "timings_per_token": True},
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                event = json.loads(line[6:])
                usage = event.get("usage") or usage
                timings = event.get("timings") or timings
                for choice in event.get("choices", []):
                    piece = (choice.get("delta") or {}).get("content") or ""
                    if piece:
                        text += piece
                        chunks += 1
                    finish = choice.get("finish_reason") or finish
                if finish is None and stop_when(text):
                    finish = "stopped_by_client"
                    break
        prompt_tokens = usage.get("prompt_tokens")
        if prompt_tokens is None and "prompt_n" in timings:
            prompt_tokens = timings["prompt_n"] + timings.get("cache_n", 0)
        completion = (
            timings.get("predicted_n", chunks)
            if finish == "stopped_by_client"
            else usage.get("completion_tokens", chunks)
        )
        return {
            "text": text,
            "finish_reason": finish,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion,
            "cached_prompt_tokens": timings.get("cache_n"),
            "seconds": round(time.monotonic() - started, 2),
        }

    def wait_ready(self, timeout_s: float = 600.0) -> None:
        """Block until the server reports healthy; raise TimeoutError after `timeout_s` seconds."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            try:
                if self._http.get(f"{self.url}/health", timeout=5).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(2)
        raise TimeoutError(f"model server at {self.url} not ready after {timeout_s:.0f} s")

    def server_props(self) -> dict:
        """Return model path, context size, slots and build of the server ({} if unavailable)."""
        try:
            p = self._http.get(f"{self.url}/props", timeout=10).json()
            return {
                "model_path": p.get("model_path"),
                "n_ctx": p.get("default_generation_settings", {}).get("n_ctx"),
                "total_slots": p.get("total_slots"),
                "build": p.get("build_info"),
            }
        except Exception:  # noqa: BLE001 - provenance only
            return {}
