import asyncio
import json

import httpx
import pytest

from skillstacklab.config import Model
from skillstacklab.providers import infer, messages


@pytest.mark.parametrize(
    "provider,model_id",
    [
        ("opencode-go", "deepseek-v4.1-flash"),
        ("opencode-go", "gemini-4-argon"),
        ("gemini", "gemini-3.5-flash-lite"),
    ],
)
def test_cloud_provider_wire(provider, model_id, monkeypatch):
    for key in ("OPENCODE_GO_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(key, "test-only")
    model = Model(
        provider=provider,
        model=model_id,
        temperature=0.25,
        input_per_million=1,
        output_per_million=1,
    )

    def handler(req):
        body = json.loads(req.content)
        assert req.url.host == (
            "opencode.ai" if provider == "opencode-go" else "generativelanguage.googleapis.com"
        )
        assert ("x-opencode-session" in req.headers) == (provider == "opencode-go")
        if model_id.startswith("gemini-"):
            assert req.url.path.endswith(f"/models/{model_id}:generateContent")
            assert req.headers["x-goog-api-key"] == "test-only"
            assert body["generationConfig"] == {"maxOutputTokens": 12, "temperature": 0.25}
            assert body["systemInstruction"]["parts"][0]["text"] == "rules"
            assert body["contents"][0]["parts"][0]["text"] == "task"
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "parts": [{"text": "private", "thought": True}, {"text": "READY"}]
                            }
                        }
                    ],
                    "usageMetadata": {"promptTokenCount": 8, "totalTokenCount": 13},
                },
            )
        assert (
            req.url.path.endswith("/openai/v1/chat/completions")
            and req.headers["Authorization"] == "Bearer test-only"
        )
        assert body["max_tokens"] == 12 and body["messages"][1]["content"] == "task"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "READY"}}],
                "usage": {"prompt_tokens": 8, "completion_tokens": 5},
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await infer(client, model, messages([], "task", "rules"), 12)

    reply = asyncio.run(run())
    assert (reply.text, reply.inputs, reply.outputs) == ("READY", 8, 5)
