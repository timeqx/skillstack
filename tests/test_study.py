import json
from pathlib import Path

from skillstacklab.analysis import summarize
from skillstacklab.config import DATA, Suite, digest, load_skill, read_yaml
from skillstacklab.grading import grade


def test_recorded_study_can_be_regraded():
    folder = Path(__file__).resolve().parents[1] / "studies/formatting/run"
    manifest = json.loads((folder / "manifest.json").read_bytes())
    path = DATA / "benchmarks/skill-interference.yaml"
    assert digest(path.read_bytes()) == manifest["suite_sha256"]
    for name, expected in manifest["skills"].items():
        assert load_skill(DATA / "skills" / name).digest == expected
    tasks = {t.id: t for t in read_yaml(path, Suite).tasks}
    events = [json.loads(line) for line in (folder / "results.jsonl").read_bytes().splitlines()]
    rows = [e for e in events if e["event"] == "result"]
    assert len({tuple(row["job"]) for row in rows}) == len(rows) == manifest["planned_calls"] == 80
    for row in rows:
        checks = grade(row["response"], tasks[row["job"][2]].assertions)
        assert row["checks"] == checks and row["passed"] == all(checks)
    summary = json.loads((folder / "summary.json").read_bytes())
    assert summarize(manifest, rows, summary["accounting"]) == summary
