import json

import pytest
from typer.testing import CliRunner

from skillstacklab.cli import app
from skillstacklab.config import DATA, Suite, load_skill, read_yaml
from skillstacklab.engine import ROOT
from skillstacklab.grading import grade

runner = CliRunner()


def call(*args):
    result = runner.invoke(app, list(args))
    assert result.exit_code == 0, (result.output, result.exception)
    return result.output


def test_offline_workflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    call("init")
    call("init")
    call("doctor")
    call("validate")
    call("matrix", "--repeat", "2", "--dry-run")
    assert not ROOT.exists()
    call("run", "--skill", "skills/json-envelope")
    call("compare", "--skill", "skills/json-envelope", "--skill", "skills/uppercase-reply")
    call("matrix", "--repeat", "2")
    call("demo")
    runs = list(ROOT.iterdir())
    assert len(runs) == 4
    summary = json.loads(call("report", "--format", "json"))
    assert summary["models"]["mock/demo"]["pairs"]
    matrix = next(
        p for p in runs if json.loads((p / "manifest.json").read_bytes())["planned_calls"] == 80
    )
    events = [json.loads(line) for line in (matrix / "results.jsonl").read_bytes().splitlines()]
    assert sum(e["event"] == "result" for e in events) == 80
    assert all("response" not in e for e in events)
    assert "complete" in call("history")
    assert "declining tasks: none" in call("diff", matrix.name, matrix.name)
    assert "synthetic demo" in call("report", matrix.name, "--format", "terminal")
    assert "report.html" in call("report", matrix.name)
    call("matrix", "--repeat", "2", "--resume", matrix.name)
    assert len((matrix / "results.jsonl").read_bytes().splitlines()) == len(events)
    result = runner.invoke(app, ["matrix", "--resume", matrix.name])
    assert result.exit_code == 1 and "inputs changed" in result.output
    (tmp_path / "skillstack.yaml").write_text("edited", encoding="utf-8")
    assert runner.invoke(app, ["init"]).exit_code == 1
    assert (tmp_path / "skillstack.yaml").read_text() == "edited"


def test_fixtures_are_gradable():
    suites = [read_yaml(p, Suite) for p in sorted((DATA / "benchmarks").glob("*.yaml"))]
    assert sorted(len(s.tasks) for s in suites) == [10, 10, 10, 10, 20]
    ids = [t.id for s in suites for t in s.tasks]
    assert len(set(ids)) == 60
    for suite in suites:
        for task in suite.tasks:
            fields = {r.path: r.value for r in task.assertions if r.type == "json_equals"}
            answer = json.dumps(fields) if fields else task.assertions[0].value
            assert all(grade(answer, task.assertions)), task.id
            assert not all(grade("clearly incorrect", task.assertions)), task.id


def test_skill_loader_reads_only_instructions(tmp_path):
    folder = tmp_path / "sample"
    folder.mkdir()
    file = folder / "SKILL.md"
    marker = folder / "executed"
    (folder / "script.py").write_text(f"open({str(marker)!r}, 'w').close()", encoding="utf-8")
    file.write_text("---\nname: sample\ndescription: test\n---\nRun script.py", encoding="utf-8")
    assert load_skill(file).instructions == "Run script.py"
    assert not marker.exists()
    file.write_text("---\nname: other\ndescription: test\n---\nBody", encoding="utf-8")
    with pytest.raises(ValueError, match="name mismatch"):
        load_skill(folder)


def test_model_comparison_and_html_escaping(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    call("init")
    (tmp_path / "skillstack.yaml").write_text(
        'models:\n  - {provider: mock, model: one}\n  - {provider: mock, model: "<script>alert(1)</script>"}\n',
        encoding="utf-8",
    )
    call("matrix")
    (folder,) = ROOT.iterdir()
    summary = json.loads((folder / "summary.json").read_bytes())
    assert len(summary["models"]) == 2
    html = (folder / "report.html").read_text(encoding="utf-8")
    assert "<script>" not in html and "&lt;script&gt;" in html
