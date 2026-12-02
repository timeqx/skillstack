import json
from pathlib import Path

import pytest

from skillstacklab.analysis import summarize
from skillstacklab.config import DATA, Suite, digest, fingerprint, load_skill, read_yaml
from skillstacklab.grading import grade
from skillstacklab.native import resources


@pytest.mark.parametrize(
    "study,run,count",
    [
        ("formatting", "run", 80),
        ("review", "run", 264),
        ("holdout", "coder", 144),
        ("holdout", "instruct", 144),
        ("cloud", "gemini", 1),
        ("cloud", "opencode-go", 1),
        ("native-discovery", "codex", 2),
        ("native-discovery", "claude-code", 2),
        ("native-discovery/smoke", "codex", 1),
        ("native-discovery/smoke", "claude-code", 1),
        ("native-discovery", "explicit-codex", 2),
        ("native-discovery", "explicit-claude-code", 2),
    ],
)
def test_recorded_study_can_be_regraded(study, run, count):
    root = Path(__file__).resolve().parents[1] / "studies"
    folder = root / study / run
    manifest = json.loads((folder / "manifest.json").read_bytes())
    path = folder.parent / ("explicit.yaml" if run.startswith("explicit-") else "suite.yaml")
    if study == "formatting":
        path = DATA / "benchmarks/skill-interference.yaml"
    skills = DATA / "skills" if study == "formatting" else folder.parent / "skills"
    if study == "holdout":
        skills = root / "review" / "skills"
    assert digest(path.read_bytes()) == manifest["suite_sha256"]
    for name, expected in manifest["skills"].items():
        skill = load_skill(skills / name)
        assert skill.digest == expected
        if manifest.get("mode") == "native":
            assert fingerprint(resources(skill)) == manifest["native"]["resource_hashes"][name]
    tasks = {t.id: t for t in read_yaml(path, Suite).tasks}
    events = [json.loads(line) for line in (folder / "results.jsonl").read_bytes().splitlines()]
    rows = [e for e in events if e["event"] == "result"]
    assert (
        len({tuple(row["job"]) for row in rows}) == len(rows) == manifest["planned_calls"] == count
    )
    for row in rows:
        checks = grade(row["response"], tasks[row["job"][2]].assertions)
        assert row["checks"] == checks and row["passed"] == all(checks)
        if manifest.get("mode") == "native":
            assert (
                0 < row["native_trace"]["requests"] <= manifest["settings"]["native_max_requests"]
            )
    summary = json.loads((folder / "summary.json").read_bytes())
    assert summarize(manifest, rows, summary["accounting"]) == summary
