import asyncio
import json

import httpx
import pytest
from filelock import FileLock

from skillstacklab.analysis import summarize
from skillstacklab.config import Assertion, Model, Settings, Suite
from skillstacklab.engine import BASE, execute, manifest, plan
from skillstacklab.grading import grade
from skillstacklab.providers import messages


def suite():
    return Suite.model_validate(
        {
            "version": 1,
            "name": "test",
            "tasks": [
                {
                    "id": "t1",
                    "name": "Task",
                    "prompt": "Say a word.",
                    "assertions": [{"type": "contains", "value": "GRADER_SECRET"}],
                }
            ],
        }
    )


def completion():
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": "GRADER_SECRET"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3},
        },
    )


@pytest.mark.parametrize("provider", ["openai", "anthropic", "local"])
def test_provider_contract(provider, tmp_path, monkeypatch):
    key = "test-secret-key"
    for env in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(env, key)
    config = Settings(
        models=[Model(provider=provider, model="m", input_per_million=1, output_per_million=2)],
        retain_responses=True,
    )

    def handler(req):
        body = json.loads(req.content)
        assert "GRADER_SECRET" not in req.content.decode()
        if provider == "anthropic":
            assert req.headers["x-api-key"] == key and req.url.path == "/v1/messages"
            assert "system" in body and body["max_tokens"] == config.max_output_tokens
            return httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": "GRADER_SECRET"}],
                    "usage": {"input_tokens": 10, "output_tokens": 3},
                },
            )
        assert req.url.path == "/v1/chat/completions" and len(body["messages"]) == 2
        if provider == "local":
            assert req.url.host == "127.0.0.1" and "authorization" not in req.headers
        else:
            assert body["max_completion_tokens"] == config.max_output_tokens
            assert req.headers["Authorization"] == f"Bearer {key}"
        return completion()

    jobs = plan(config, suite(), [], 1)
    spec = manifest(config, suite(), "hash", [], jobs)
    rows, account = asyncio.run(
        execute(tmp_path, config, spec, jobs, False, transport=httpx.MockTransport(handler))
    )
    assert rows[0]["passed"] and rows[0]["response"] == "GRADER_SECRET"
    assert rows[0]["estimated_usd"] == 16 / 1e6
    assert account["attempts"] == 1
    assert key.encode() not in (tmp_path / "config.yaml").read_bytes()


def test_failed_request_budget_survives_resume(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "testing")
    settings = Settings(
        models=[Model(provider="openai", model="m", input_per_million=1, output_per_million=1)],
        retries=0,
        max_input_tokens=200,
        max_output_tokens=10,
        max_cost=0.00021,
    )
    jobs = plan(settings, suite(), [], 1)
    spec = manifest(settings, suite(), "hash", [], jobs)

    def run(resume, handler):
        return asyncio.run(
            execute(tmp_path, settings, spec, jobs, resume, transport=httpx.MockTransport(handler))
        )

    with pytest.raises(ValueError, match="HTTP 503"):
        run(False, lambda _: httpx.Response(503))
    with (tmp_path / "results.jsonl").open("ab") as stream:
        stream.write(b'{"event":')
    with pytest.raises(ValueError, match="Cost limit"):
        run(True, lambda _: pytest.fail("budget exhausted"))
    settings.max_cost *= 3
    rows, account = run(True, lambda _: completion())
    assert len(rows) == 1
    assert account == {
        "attempts": 2,
        "unconfirmed_attempts": 1,
        "unconfirmed_reserved_usd": 0.00021,
    }


def test_parallel_reservations_wait_for_settlement(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "testing")
    settings = Settings(
        models=[Model(provider="openai", model="m", input_per_million=1, output_per_million=1)],
        repeat=2,
        max_input_tokens=200,
        max_output_tokens=10,
        max_cost=0.00023,
    )
    jobs = plan(settings, suite(), [], 1)

    async def handler(_):
        await asyncio.sleep(0.01)
        return completion()

    rows, acc = asyncio.run(
        execute(
            tmp_path,
            settings,
            manifest(settings, suite(), "x", [], jobs),
            jobs,
            False,
            transport=httpx.MockTransport(handler),
        )
    )
    assert len(rows) == acc["attempts"] == 2


def test_limits_and_grader():
    assert len(messages([], "only the prompt")) == 2
    with pytest.raises(ValueError, match="max_calls"):
        plan(
            Settings(models=[Model(provider="mock", model="x")], repeat=2, max_calls=1),
            suite(),
            [],
            1,
        )
    with pytest.raises(ValueError, match="input token limit"):
        plan(
            Settings(models=[Model(provider="mock", model="x")], max_input_tokens=4), suite(), [], 1
        )
    rule = Assertion(type="json_equals", path="a.b", value=1)
    assert grade('{"a":{"b":1}}', [rule]) == [True]
    for answer in ('{"a":{"b":true}}', "not json", "{}", "[]", "NaN"):
        assert grade(answer, [rule]) == [False]


def test_paired_interaction_and_regression():
    groups = {BASE: [0, 0, 1, 1], "a": [1, 0, 1, 1], "b": [0, 1, 1, 1], "a + b": [1, 1, 1, 0]}
    rows = [
        {
            "job": ["m", name, f"t{i}", 1],
            "passed": bool(v),
            "checks": [bool(v)],
            "input_tokens": 3,
            "output_tokens": 2,
            "estimated_usd": 0,
            "latency_s": 1,
        }
        for name, scores in groups.items()
        for i, v in enumerate(scores)
    ]
    data = summarize({"settings": {"seed": 42}}, rows, {})["models"]["m"]
    (pair,) = data["pairs"]
    assert pair["interaction"] == -0.25
    assert pair["vs_best_single"] == 0
    assert pair["vs_baseline"] == 0.25
    assert data["configurations"]["a + b"]["regressions"] == [["t3", 1]]


def test_rate_limit_and_active_run_lock(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "testing")
    settings = Settings(
        models=[Model(provider="openai", model="m", input_per_million=1, output_per_million=1)]
    )
    jobs = plan(settings, suite(), [], 1)
    spec = manifest(settings, suite(), "x", [], jobs)
    responses = iter([httpx.Response(429, headers={"retry-after": "1"}), completion()])
    transport = httpx.MockTransport(lambda _: next(responses))

    def run():
        return asyncio.run(execute(tmp_path, settings, spec, jobs, False, transport=transport))

    with FileLock(tmp_path / ".lock"), pytest.raises(ValueError, match="already active"):
        run()
    rows, accounting = run()
    assert len(rows) == 1 and accounting["attempts"] == 2
    assert accounting["unconfirmed_attempts"] == 1
