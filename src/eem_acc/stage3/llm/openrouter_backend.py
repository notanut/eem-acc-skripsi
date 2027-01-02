"""OpenRouter chat backend for the API-model cost pilot (stdlib only, runs on Windows without a GPU).

Implements the agent's `LLMBackend` protocol. Differences from the local llama.cpp backend, to be settled before any
confirmatory run: no GBNF grammar (the fallback asks for `response_format: json_object` instead), no exact
repeatability, and the served provider may change between calls (it is recorded per call).
"""
from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from ..agent.backend import Gen

URL = "https://openrouter.ai/api/v1/chat/completions"
KEY_NAME = "OPENROUTER_API_KEY"
RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class BudgetExceeded(RuntimeError):
    pass


class ApiError(RuntimeError):
    """`retry`: try again. `ambiguous`: the server may have run (and billed) the request, so only one more try."""

    def __init__(self, message: str, retry: bool, ambiguous: bool = False, cost: float | None = None,
                 status: int | None = None, code: int | None = None):
        super().__init__(message)
        self.retry, self.ambiguous, self.cost, self.status, self.code = retry, ambiguous, cost, status, code


def load_key(env_file: Path | str | None = None, environ=None) -> str:
    """The key from the environment, else from a `.env` file (`OPENROUTER_API_KEY=...`). Never printed or saved."""
    environ = os.environ if environ is None else environ
    key = (environ.get(KEY_NAME) or "").strip()
    if not key and env_file is not None and Path(env_file).is_file():
        raw = Path(env_file).read_bytes()
        # Notepad may write a UTF-8 byte-order mark; PowerShell 5 `>` writes UTF-16
        enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        for line in raw.decode(enc).splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == KEY_NAME:
                key = value.strip().strip("'\"")
    if not key:
        raise SystemExit(f"No {KEY_NAME} found. Put the line {KEY_NAME}=your-key in a file named .env "
                         "in the repository folder.")
    return key


def http_post(url: str, headers: dict, body: bytes, timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class OpenRouterBackend:
    def __init__(self, model: str, key: str, *, max_usd: float = 0.5, post=http_post, sleep=time.sleep,
                 clock=time.monotonic, retries: int = 5, timeout: float = 120.0):
        self.model, self._key, self.max_usd = model, key, max_usd
        self.post, self.sleep, self.clock, self.retries, self.timeout = post, sleep, clock, retries, timeout
        self.id = f"openrouter:{model}"
        self.calls: list[dict] = []
        self.spent = 0.0
        self.failures: list[dict] = []          # failed attempts: may or may not have been billed
        self.unknown_cost = False

    def payload(self, messages: list[dict], grammar: str | None, max_tokens: int) -> dict:
        p = {"model": self.model, "messages": messages, "max_tokens": max_tokens, "temperature": 0, "seed": 0,
             "reasoning": {"enabled": False}, "usage": {"include": True}}
        if grammar is not None:
            p["response_format"] = {"type": "json_object"}
        return p

    def _once(self, body: bytes) -> dict:
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        try:
            status, raw = self.post(URL, headers, body, self.timeout)
        except (OSError, TimeoutError, http.client.HTTPException) as e:        # URLError is an OSError
            raise ApiError(f"network error: {type(e).__name__}", True, ambiguous=True) from None
        text = raw.decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        err = data.get("error") if isinstance(data, dict) else None
        choices = data.get("choices") if isinstance(data, dict) else None
        broken = bool(choices) and choices[0].get("finish_reason") == "error"
        if status != 200 or err or not choices or broken:
            usage = (data.get("usage") or {}) if isinstance(data, dict) else {}
            cost = usage["cost"] if isinstance(usage.get("cost"), (int, float)) else None
            self.spent += cost or 0.0                                       # billed although it failed
            code = err.get("code") if isinstance(err, dict) else None
            retry = status in RETRY_STATUS or code in RETRY_STATUS or (status == 200 and not err) or broken
            safe = text.replace(self._key, "***")[:300]                     # redact before cutting
            raise ApiError(f"HTTP {status}: {safe}", retry, ambiguous=status == 200, cost=cost,
                           status=status, code=code)
        return data

    def generate(self, messages: list[dict], kind: str, grammar: str | None, max_tokens: int) -> Gen:
        if self.unknown_cost:
            raise BudgetExceeded("a reply came without a cost, so the spend limit cannot be enforced")
        if self.spent >= self.max_usd:
            raise BudgetExceeded(f"spent ${self.spent:.4f}, limit ${self.max_usd:.2f}")
        body = json.dumps(self.payload(messages, grammar, max_tokens)).encode("utf-8")
        t0 = self.clock()
        ambiguous = 0
        for attempt in range(self.retries + 1):
            try:
                data = self._once(body)
                break
            except ApiError as e:
                self.failures.append({"error": str(e)[:200], "ambiguous": e.ambiguous, "cost": e.cost,
                                      "before_call": len(self.calls)})       # index of the call it belongs to
                ambiguous += e.ambiguous
                if not e.retry or attempt == self.retries or ambiguous > 1 or self.spent >= self.max_usd:
                    raise
                self.sleep(min(2.0 ** attempt, 30.0))
        choice, usage = data["choices"][0], data.get("usage") or {}
        cost = usage.get("cost")
        if not isinstance(cost, (int, float)):
            cost, self.unknown_cost = None, True
        self.spent += cost or 0.0
        if "prompt_tokens" not in usage or "completion_tokens" not in usage:
            raise ApiError("response without token usage", False, status=200)
        text = (choice.get("message") or {}).get("content") or ""
        finish = "length" if choice.get("finish_reason") == "length" else "stop"
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        self.calls.append({"kind": kind, "n_in": usage["prompt_tokens"], "n_out": usage["completion_tokens"],
                           "reasoning_tokens": reasoning, "cached_tokens": cached, "cost": cost,
                           "provider": data.get("provider"), "model": data.get("model"),
                           "finish_reason": choice.get("finish_reason"), "attempts": attempt + 1,
                           "seconds": round(self.clock() - t0, 2), "empty": not text})
        return Gen(text, int(usage["prompt_tokens"]), int(usage["completion_tokens"]), finish, grammar)
