import asyncio
import json

import httpx
import pytest
from typer.testing import CliRunner

from skillstacklab.cli import app
from skillstacklab.config import (
    DATA,
    Assertion,
    Model,
    Settings,
    Skill,
    Suite,
    load_skill,
    read_yaml,
)
from skillstacklab.engine import BASE, ROOT, compatible, label, manifest, plan
from skillstacklab.grading import grade
from skillstacklab.native import installed_skills, resources
from skillstacklab.providers import infer, messages
from skillstacklab.reporting import report_view


def test_pair_orders_ablation_and_limits():
    settings = read_yaml(DATA / "skillstack.yaml", Settings)
    suite = read_yaml(DATA / "benchmarks/skill-interference.yaml", Suite)
    skills = [Skill(n, n, n) for n in "dcba"]
    jobs = plan(settings, suite, skills, 2, both_orders=True)
    variants = {label(group) for _, group, _, _ in jobs}
    assert len(variants) == 17 and {"c + a", "a + c"} <= variants
    jobs = plan(settings, suite, skills, 1, ablate=True)
    variants = {label(group) for _, group, _, _ in jobs}
    assert {"d + c + b + a", "d + c + a", "c + b + a"} <= variants and len(variants) == 10
    settings.max_calls = 169
    with pytest.raises(ValueError, match="max_calls"):
        plan(settings, suite, skills, 2, both_orders=True)


def test_matrix_ci_and_version_comparison(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    def call(args):
        result = runner.invoke(app, args)
        assert result.exit_code == 0, (result.output, result.exception)
        return result.output

    call(["init"])
    call(["matrix", "--both-orders"])
    (first,) = ROOT.iterdir()
    data = json.loads((first / "summary.json").read_bytes())["models"]["mock/demo"]
    view = report_view(data)
    assert view["ordered"] and view["grid"][0][1]["pair"] != view["grid"][1][0]["pair"]
    assert view["best"] == BASE and view["overhead"] == 0
    assert len(data["order_effects"]) == 1
    assert data["configurations"]["json-envelope"]["failures"][0]["assertions"][0]["index"] >= 1
    file = tmp_path / "skills/json-envelope/SKILL.md"
    with file.open("a", encoding="utf-8") as stream:
        stream.write("\nRevised skill.\n")
    call(["ablate", "--repeat", "2"])
    second = next(f for f in ROOT.iterdir() if f != first)
    new = json.loads((second / "summary.json").read_bytes())
    assert set(new["models"]["mock/demo"]["ablations"]) == {"json-envelope", "uppercase-reply"}
    diff = call(["diff", first.name, second.name])
    assert "repeat" in diff and "Skill version changed" in diff
    strict = runner.invoke(app, ["diff", first.name, second.name, "--strict-comparability"])
    assert (
        strict.exit_code == 1
        and "Incomparable experiments" in strict.output
        and "repeat" in strict.output
    )
    call(["diff", first.name, first.name, "--strict-comparability", "--max-drop-pp", "0"])
    gate = ["diff", first.name, second.name, "--max-drop-pp", "0"]
    assert runner.invoke(app, gate).exit_code == 1  # Reverse order is missing.
    call([*gate, "--configuration", BASE])
    new["models"]["mock/demo"]["configurations"][BASE]["rate"] -= 0.1
    (second / "summary.json").write_text(json.dumps(new), encoding="utf-8")
    result = runner.invoke(app, [*gate, "--configuration", BASE])
    assert result.exit_code == 1 and "Quality gate failed" in result.output


def test_discovery_prefers_project_and_native_resources_are_scoped(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, project = tmp_path / "home", tmp_path / "project"
    for root in (home, project):
        path = root / ".agents/skills/example"
        path.mkdir(parents=True)
        (path / "SKILL.md").write_text(
            "---\nname: example\ndescription: Look up a word\n---\nRead references/word.md"
        )
    (path / "references").mkdir()
    (path / "references/word.md").write_text("hello")
    (path / "run.py").write_text("raise RuntimeError")
    assert installed_skills("codex", project, home) == [path]
    assert set(resources(load_skill(path))) == {"SKILL.md", "references/word.md"}


def test_strict_gate_allows_skill_revisions_and_rejects_native_identity_changes(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    assert runner.invoke(app, ["demo"]).exit_code == 0
    first = next(ROOT.iterdir())
    original = json.loads((first / "summary.json").read_bytes())
    original["run"].update(
        mode="native",
        native={
            "agent": "codex",
            "weights_sha256": "weights-a",
            "image_id": "image-a",
            "resource_hashes": {"json-envelope": "revision-a"},
        },
    )
    (first / "summary.json").write_text(json.dumps(original), encoding="utf-8")
    second = ROOT / "candidate"
    second.mkdir()
    candidate = original["run"]["native"]
    candidate["resource_hashes"]["json-envelope"] = "revision-b"
    args = ["diff", first.name, second.name, "--strict-comparability"]
    (second / "summary.json").write_text(json.dumps(original), encoding="utf-8")
    result = runner.invoke(app, args)
    assert result.exit_code == 0 and "Skill version changed" in result.output
    for field in ("agent", "weights_sha256", "image_id"):
        previous = candidate[field]
        candidate[field] = "changed"
        (second / "summary.json").write_text(json.dumps(original), encoding="utf-8")
        result = runner.invoke(app, args)
        assert result.exit_code == 1 and f"native.{field}" in result.output
        candidate[field] = previous


def test_decoding_request_and_fence_contract(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    model = Model(
        provider="openai",
        model="test",
        temperature=0.2,
        reasoning_effort="low",
        input_per_million=1,
        output_per_million=1,
    )

    def handler(req):
        body = json.loads(req.content)
        assert (
            body["messages"][0]["content"] == "Custom"
            and body["reasoning_effort"] == "low"
            and body["temperature"] == 0.2
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await infer(client, model, messages([], "task", "Custom"), 10)

    asyncio.run(check())
    rules = [
        Assertion(type="json_equals", path="x", value="yes", allow_markdown_fence=v)
        for v in (True, False)
    ]
    answer = '```json\n{"x":"yes"}\n```'
    assert grade(answer, rules) == [True, False]
    assert grade(answer + "\nunrelated", rules) == [False, False]


@pytest.mark.parametrize("study", ["formatting", "review"])
def test_default_settings_resume_legacy_manifest(study):
    from pathlib import Path

    folder = Path(__file__).resolve().parents[1] / "studies" / study
    previous = json.loads((folder / "run/manifest.json").read_bytes())
    settings = Settings.model_validate(previous["settings"])
    skill_root = DATA / "skills" if study == "formatting" else folder / "skills"
    skills = [load_skill(skill_root / name) for name in previous["skills"]]
    path = (
        DATA / "benchmarks/skill-interference.yaml"
        if study == "formatting"
        else folder / "suite.yaml"
    )
    suite = read_yaml(path, Suite)
    jobs = plan(settings, suite, skills, 2)
    current = manifest(settings, suite, previous["suite_sha256"], skills, jobs)
    assert compatible(previous, current)
    settings.system_prompt = "Changed"
    assert not compatible(
        previous, manifest(settings, suite, previous["suite_sha256"], skills, jobs)
    )
