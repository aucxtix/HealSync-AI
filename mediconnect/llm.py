"""Zero-dependency OpenAI-compatible local LLM client and tool-calling agent."""

from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

DEFAULT_BASE_URL = os.environ.get("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1")
DEFAULT_MODEL = os.environ.get("LOCAL_LLM_MODEL", "llama3.2")
DEFAULT_API_KEY = os.environ.get("LOCAL_LLM_API_KEY", "ollama")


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
    timeout_seconds: int = 120

    def __post_init__(self) -> None:
        self.base_url = (
            self.base_url or os.environ.get("LOCAL_LLM_BASE_URL", DEFAULT_BASE_URL)
        ).rstrip("/")
        self.model = self.model or os.environ.get("LOCAL_LLM_MODEL", DEFAULT_MODEL)
        self.api_key = self.api_key or os.environ.get("LOCAL_LLM_API_KEY", DEFAULT_API_KEY)

    def chat(self, messages: list[dict[str, Any]], tools: list[Tool] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        if tools:
            payload["tools"] = [t.to_openai_schema() for t in tools]

        raw_data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        for attempt in range(3):
            req = urllib.request.Request(url, data=raw_data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code in {429, 503} and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"LLM HTTP {exc.code} from {url}: {body}") from exc
            except urllib.error.URLError as exc:
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise RuntimeError(
                    f"Could not connect to local LLM at {url}. "
                    f"Is Ollama / your local server running? ({exc.reason})"
                ) from exc
            except (http.client.HTTPException, ConnectionResetError, TimeoutError, OSError) as exc:
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise RuntimeError(
                    f"Connection dropped by LLM at {url}: {exc}"
                ) from exc
        raise RuntimeError(f"LLM request failed after retries: {url}")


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
        # Keep the last `memory_window` user/assistant message pairs
        return self.history[-(self.memory_window * 2) :]

    def _run_tool(self, name: str, raw_args: str | dict[str, Any]) -> str:
        tool = self.tools.get(name)
        if tool is None:
            return f"Error: unknown tool '{name}'"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            if not isinstance(args, dict):
                return "Error: tool arguments must be a JSON object"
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
                result = self._run_tool(fn.get("name", ""), fn.get("arguments", "{}"))
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "name": fn.get("name", ""),
                        "content": result,
                    }
                )

        return "Stopped: reached maximum tool-calling steps."
