"""Resilient, connection-pooled OpenAI-compatible LLM client and tool-calling agent."""

from __future__ import annotations

import http.client
import inspect
import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore[assignment]

DEFAULT_BASE_URL = os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
DEFAULT_MODEL = os.environ.get("LOCAL_LLM_MODEL", "qwen2.5:7b")
DEFAULT_API_KEY = os.environ.get("LOCAL_LLM_API_KEY", "ollama")

_CLIENT_LOCK = threading.Lock()
_HTTP_CLIENTS: dict[str, Any] = {}


def _get_pooled_client(timeout_seconds: int) -> Any:
    """Reuse keep-alive HTTP/HTTPS connections per timeout to avoid TLS handshake overhead across tool hops."""
    if httpx is None:
        return None
    key = str(timeout_seconds)
    with _CLIENT_LOCK:
        client = _HTTP_CLIENTS.get(key)
        if client is None or client.is_closed:
            client = httpx.Client(
                timeout=httpx.Timeout(timeout_seconds, connect=12.0),
                limits=httpx.Limits(max_keepalive_connections=16, max_connections=32),
            )
            _HTTP_CLIENTS[key] = client
        return client


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., str]

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class LocalLLMClient:
    base_url: str = ""
    model: str = ""
    api_key: str = ""
    timeout_seconds: int = 90

    def __post_init__(self) -> None:
        self.base_url = (
            self.base_url or os.environ.get("LOCAL_LLM_BASE_URL", DEFAULT_BASE_URL)
        ).rstrip("/")
        self.model = self.model or os.environ.get("LOCAL_LLM_MODEL", DEFAULT_MODEL)
        self.api_key = self.api_key or os.environ.get("LOCAL_LLM_API_KEY", DEFAULT_API_KEY)

    def _is_gemini(self) -> bool:
        return "generativelanguage.googleapis.com" in self.base_url.lower()

    def _is_ollama(self) -> bool:
        return "11434" in self.base_url or "localhost" in self.base_url or "127.0.0.1" in self.base_url

    def chat(self, messages: list[dict[str, Any]], tools: list[Tool] | None = None) -> dict[str, Any]:
        safe_messages = []
        for m in messages:
            if "content" in m and m["content"] is not None and not isinstance(m["content"], str):
                m = {**m, "content": json.dumps(m["content"])}
            safe_messages.append(m)

        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": safe_messages,
            "temperature": 0.2,
        }
        if tools:
            payload["tools"] = [t.to_openai_schema() for t in tools]
            payload["tool_choice"] = "auto"

        # Fast-response tuning for Gemini 2.5 Flash without sacrificing tool reliability
        if self._is_gemini() and "gemini-2.5" in self.model.lower():
            payload["reasoning_effort"] = os.environ.get("GEMINI_REASONING_EFFORT", "none")

        # Keep Ollama model resident in VRAM cleanly
        if self._is_ollama():
            payload["keep_alive"] = "30m"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        client = _get_pooled_client(self.timeout_seconds)
        if client is not None and not self._is_custom_mocked_urlopen():
            for attempt in range(3):
                try:
                    resp = client.post(url, json=payload, headers=headers)
                    if resp.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                        time.sleep(1.2 * (attempt + 1))
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"LLM HTTP {resp.status_code} from {url}: {resp.text[:500]}")
                    return resp.json()
                except httpx.TimeoutException as exc:
                    if attempt < 2:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    raise RuntimeError(f"LLM request timed out at {url}: {exc}") from exc
                except httpx.TransportError as exc:
                    if attempt < 2:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                    raise RuntimeError(
                        f"Could not connect to LLM at {url}. Ensure Ollama / API endpoint is reachable. ({exc})"
                    ) from exc

        raw_data = json.dumps(payload).encode("utf-8")
        for attempt in range(3):
            req = urllib.request.Request(url, data=raw_data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise RuntimeError(f"LLM HTTP {exc.code} from {url}: {body}") from exc
            except urllib.error.URLError as exc:
                if attempt < 2:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                raise RuntimeError(
                    f"Could not connect to LLM at {url}. "
                    f"Is Ollama / your LLM server running? ({exc.reason})"
                ) from exc
            except (http.client.HTTPException, ConnectionResetError, TimeoutError, OSError) as exc:
                if attempt < 2:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                raise RuntimeError(f"Connection dropped by LLM at {url}: {exc}") from exc
        raise RuntimeError(f"LLM request failed after retries: {url}")

    @staticmethod
    def _is_custom_mocked_urlopen() -> bool:
        """Preserve compatibility when tests monkeypatch `urllib.request.urlopen`."""
        return getattr(urllib.request.urlopen, "__module__", "") != "urllib.request"


@dataclass
class ToolAgent:
    """Reusable tool-calling agent with optional sliding-window memory."""

    name: str
    system_prompt: str
    llm: LocalLLMClient
    tools: dict[str, Tool] = field(default_factory=dict)
    memory_window: int = 0
    max_steps: int = 8
    history: list[dict[str, Any]] = field(default_factory=list)

    def _trimmed_history(self) -> list[dict[str, Any]]:
        if self.memory_window <= 0:
            return []
        return self.history[-(self.memory_window * 2) :]

    def _run_tool(self, name: str, raw_args: str | dict[str, Any]) -> str:
        tool = self.tools.get(name)
        if tool is None:
            return f"Error: unknown tool '{name}'"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            if not isinstance(args, dict):
                return "Error: tool arguments must be a JSON object"
            sig = inspect.signature(tool.func)
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            if not has_var_kw:
                accepted = {
                    k: v
                    for k, v in args.items()
                    if k in sig.parameters
                }
                # Forward any unmapped args into `request` if this tool only takes `request`
                if "request" in sig.parameters and "request" not in accepted and args:
                    accepted["request"] = "\n".join(f"{k}: {v}" for k, v in args.items())
                args = accepted
            return tool.func(**args)
        except Exception as exc:
            return f"Error running tool '{name}': {exc}"

    def run(self, user_input: str) -> str:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *self._trimmed_history(),
            {"role": "user", "content": user_input},
        ]
        tool_list = list(self.tools.values())
        seen_calls: dict[tuple[str, str], str] = {}

        for _ in range(self.max_steps):
            response = self.llm.chat(messages, tools=tool_list or None)
            choices = response.get("choices") or []
            if not choices:
                raise RuntimeError(f"Unexpected LLM response (no choices): {response}")

            message = choices[0]["message"]
            messages.append(message)
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                reply = (message.get("content") or "").strip()
                if self.memory_window > 0:
                    self.history.append({"role": "user", "content": user_input})
                    self.history.append({"role": "assistant", "content": reply})
                return reply

            for call in tool_calls:
                fn = call.get("function") or {}
                t_name = fn.get("name", "")
                t_args = fn.get("arguments", "{}")
                sig = (t_name, t_args if isinstance(t_args, str) else json.dumps(t_args, sort_keys=True))
                if sig in seen_calls:
                    result = f"{seen_calls[sig]}\n[Note: This exact tool call already succeeded above; do not repeat it—write your final concise reply now.]"
                else:
                    result = self._run_tool(t_name, t_args)
                    seen_calls[sig] = result
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "name": t_name,
                        "content": result,
                    }
                )

        return "Stopped: reached maximum tool-calling steps."
