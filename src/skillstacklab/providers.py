import asyncio
import json
import os
import re
from dataclasses import dataclass
from urllib.parse import quote
from uuid import uuid4

import httpx

SYSTEM = "Complete the user's task. Return your final answer."
KEYS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "opencode-go": "OPENCODE_GO_API_KEY",
}


@dataclass(frozen=True)
class Reply:
    text: str
    inputs: int
    outputs: int
    trace: dict | None = None


class ProviderError(ValueError):
    def __init__(self, message, retryable=False, retry_after=0):
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after


def messages(skills, prompt, base=SYSTEM):
    system = "\n\n".join([base, *(s.instructions for s in skills)])
    return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]


def input_bound(chat):
    # UTF-8 bytes overestimate ordinary text tokens; reserve extra framing per message.
    return sum(len(m["content"].encode()) + 32 for m in chat) + 32


def mock_reply(chat, limit):
    system, task = (m["content"] for m in chat)
    found = re.search(r"\[([^\[\]]+)\]", task)
    answer = found[1] if found else "No simulated answer."
    if "Wrap the answer" in system or "JSON object" in task:
        answer = json.dumps({"answer": answer})
    if "Uppercase the entire response" in system or "in uppercase" in task:
        answer = answer.upper()
    # Synthetic usage uses UTF-8 bytes, so limiting the output is deterministic.
    answer = answer.encode()[:limit].decode(errors="ignore")
    return Reply(answer, sum(len(m["content"].encode()) for m in chat), len(answer.encode()))


async def infer(client, model, chat, limit):
    if model.provider == "mock":
        await asyncio.sleep(0)
        return mock_reply(chat, limit)
    key = os.environ.get(KEYS.get(model.provider, ""))
    if model.provider in KEYS and not key:
        raise ProviderError(f"Set {KEYS[model.provider]} for {model.label}")
    google_wire = model.provider == "gemini" or (
        model.provider == "opencode-go" and model.model.startswith("gemini-")
    )
    if google_wire:
        base = (
            "https://generativelanguage.googleapis.com/v1beta"
            if model.provider == "gemini"
            else "https://opencode.ai/inference/go/google/v1beta"
        )
        url = f"{base}/models/{quote(model.model, safe='')}:generateContent"
        headers = {"x-goog-api-key": key}
        body = {
            "systemInstruction": {"parts": [{"text": chat[0]["content"]}]},
            "contents": [{"role": "user", "parts": [{"text": chat[1]["content"]}]}],
            "generationConfig": {"maxOutputTokens": limit},
        }
    elif model.provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        body = {
            "model": model.model,
            "system": chat[0]["content"],
            "messages": chat[1:],
            "max_tokens": limit,
        }
    else:
        local = model.provider == "local"
        base = {
            "local": f"http://127.0.0.1:{model.local_port or 8080}/v1",
            "openai": "https://api.openai.com/v1",
            "opencode-go": "https://opencode.ai/inference/go/openai/v1",
        }[model.provider]
        url = base + "/chat/completions"
        headers = {} if local else {"Authorization": f"Bearer {key}"}
        body = {"model": model.model, "messages": chat}
        if local:
            body.update(max_tokens=limit, temperature=0)
        elif model.provider == "opencode-go":
            body["max_tokens"] = limit
        else:
            body["max_completion_tokens"] = limit
    if model.temperature is not None:
        (body["generationConfig"] if google_wire else body)["temperature"] = model.temperature
    if model.reasoning_effort is not None:
        body["reasoning_effort"] = model.reasoning_effort
    if model.provider == "opencode-go":
        headers["x-opencode-session"] = str(uuid4())
    try:
        response = await client.post(url, headers=headers, json=body)
    except httpx.TransportError as exc:
        raise ProviderError(f"{model.label}: {type(exc).__name__}", True) from exc
    if not response.is_success:
        status = response.status_code
        wait = response.headers.get("retry-after", "")
        raise ProviderError(
            f"{model.label}: HTTP {status}",
            status == 429 or status >= 500,
            int(wait) if wait.isdigit() else 0,
        )
    try:
        data = response.json()
        usage = data["usageMetadata"] if google_wire else data["usage"]
        if google_wire:
            parts = data["candidates"][0]["content"]["parts"]
            answer = "".join(p["text"] for p in parts if "text" in p and not p.get("thought"))
            inputs = usage["promptTokenCount"]
            outputs = usage["totalTokenCount"] - inputs
        elif model.provider == "anthropic":
            answer = "".join(b["text"] for b in data["content"] if b["type"] == "text")
            inputs, outputs = usage["input_tokens"], usage["output_tokens"]
            inputs += usage.get("cache_read_input_tokens", 0) + usage.get(
                "cache_creation_input_tokens", 0
            )
        else:
            answer = data["choices"][0]["message"]["content"]
            inputs, outputs = usage["prompt_tokens"], usage["completion_tokens"]
        if not isinstance(answer, str) or any(
            type(n) is not int or n < 0 for n in (inputs, outputs)
        ):
            raise ValueError("invalid completion or usage")
    except (ValueError, IndexError, KeyError, TypeError) as exc:
        raise ProviderError(f"{model.label}: malformed completion or usage") from exc
    return Reply(answer, inputs, outputs)
