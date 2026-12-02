import asyncio
import json
import os
import shutil
import sys
from enum import Enum
from functools import wraps
from pathlib import Path
from typing import Annotated

import typer
import yaml
from rich.progress import Progress

from . import __version__
from .analysis import summarize
from .config import DATA, Settings, Suite, digest, load_skill, read_yaml
from .engine import ROOT, execute, manifest, new_run, plan, run_dir, write_json
from .providers import KEYS
from .reporting import console, html_report, pp, read_summary, terminal

app = typer.Typer(
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    help="SkillStack measures how agent skills perform alone and in pairs.",
)


def command_errors(func):
    @wraps(func)
    def guarded(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except (ValueError, OSError, yaml.YAMLError) as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from exc

    return guarded


def config_path(path):
    project = Path("skillstack.yaml")
    return path if path is not None else project if project.exists() else DATA / project


def credentials(settings):
    for model in settings.models:
        key = KEYS.get(model.provider)
        if key and not os.environ.get(key):
            raise ValueError(f"Set {key} for {model.label}")


@app.command()
@command_errors
def init(directory: Path = Path(".")):
    """Copy the five benchmark suites, two example skills and starter configuration."""
    files = [f.relative_to(DATA) for f in DATA.rglob("*") if f.is_file()]
    for path in files:
        dest = directory / path
        if dest.exists() and (
            not dest.is_file() or dest.read_bytes() != (DATA / path).read_bytes()
        ):
            raise ValueError(f"Existing file differs: {dest}. Choose another directory.")
    for path in files:
        dest = directory / path
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(DATA / path, dest)
    console.print(f"Project ready in {directory.resolve()}")


@app.command()
@command_errors
def doctor(config: Annotated[Path | None, typer.Option()] = None):
    """Check Python, configuration and required environment variables offline."""
    path = config_path(config)
    settings = read_yaml(path, Settings)
    console.print(
        f"SkillStack {__version__} · Python {sys.version.split()[0]}\nConfiguration {path}"
    )
    for model in settings.models:
        console.print(model.label)
    credentials(settings)
    console.print("Configuration and required credentials are present.")


def run_experiment(
    settings, suite_path, skill_paths, max_combo, action, dry_run=False, resume=None
):
    raw_suite = suite_path.read_bytes()
    suite = Suite.model_validate(yaml.safe_load(raw_suite.decode("utf-8-sig")))
    skills = [load_skill(p) for p in skill_paths]
    jobs = plan(settings, suite, skills, max_combo)
    spec = manifest(settings, suite, digest(raw_suite), skills, jobs)
    ceiling = sum(m.cost(settings.max_input_tokens, settings.max_output_tokens) for m, *_ in jobs)
    console.print(
        f"{suite.name} · {len(suite.tasks)} tasks · {len(spec['configurations'])} configurations · {len(settings.models)} model(s) · {settings.repeat} trial(s)"
    )
    console.print(
        f"{len(jobs)} planned calls · first-attempt ceiling USD {ceiling:.6f} · spending limit USD {settings.max_cost:.6f}"
    )
    if dry_run or action == "validate":
        return
    credentials(settings)
    folder = run_dir(resume) if resume else new_run()
    console.print(f"Run {folder.name}")
    with Progress(console=console, disable=not console.is_terminal, transient=True) as progress:
        task = progress.add_task("Evaluating", total=len(jobs))
        results, accounting = asyncio.run(
            execute(folder, settings, spec, jobs, bool(resume), lambda: progress.advance(task))
        )
    saved_spec = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    summary = summarize(saved_spec, results, accounting)
    html_report(folder, summary)
    write_json(folder / "summary.json", summary)
    terminal(summary)
    console.print(f"Report {folder / 'report.html'}")


@app.command(help="Validate the suite, skills, settings and experiment plan offline.")
@app.command("matrix", help="Benchmark baseline, individual skills and pairs.")
@app.command("compare", help="Compare two or more individual skills against a shared baseline.")
@app.command("run", help="Benchmark the selected skills against a baseline.")
@command_errors
def validate(
    ctx: typer.Context,
    config: Annotated[
        Path | None, typer.Option(help="Settings YAML. Defaults to skillstack.yaml.")
    ] = None,
    suite: Annotated[Path | None, typer.Option(help="Benchmark YAML file.")] = None,
    skill: Annotated[
        list[Path] | None,
        typer.Option("--skill", help="Skill directory or SKILL.md. Repeat to select several."),
    ] = None,
    skills: Annotated[Path | None, typer.Option(help="Directory containing skill folders.")] = None,
    repeat: Annotated[int | None, typer.Option(min=1)] = None,
    max_combination: Annotated[int | None, typer.Option(min=1, max=2)] = None,
    max_cost: Annotated[float | None, typer.Option(min=0)] = None,
    dry_run: Annotated[
        bool, typer.Option(help="Print the plan without inference or run files.")
    ] = False,
    resume: Annotated[
        str | None, typer.Option(help="Continue a run ID using the same experiment inputs.")
    ] = None,
):
    path = config_path(config)
    settings = read_yaml(path, Settings)
    overrides = {k: v for k, v in {"repeat": repeat, "max_cost": max_cost}.items() if v is not None}
    settings = Settings.model_validate(settings.model_dump(exclude_unset=True) | overrides)
    suite_path = suite if suite is not None else path.parent / "benchmarks/skill-interference.yaml"
    paths = list(skill or ())
    if skills is not None or not paths:
        parent = skills if skills is not None else path.parent / "skills"
        if skills is not None or parent.exists():
            paths.extend(sorted(p.parent for p in parent.glob("*/SKILL.md")))
            if not parent.is_dir() or (skills is not None and not any(parent.glob("*/SKILL.md"))):
                raise ValueError(f"No skill directories found in {parent}")
    action = ctx.info_name
    if action == "compare" and len(paths) < 2:
        raise ValueError("compare needs at least two skills")
    if action == "compare" and max_combination == 2:
        raise ValueError("Use matrix to evaluate pairs")
    run_experiment(
        settings,
        suite_path,
        paths,
        max_combination or (2 if action == "matrix" else 1),
        action,
        dry_run,
        resume,
    )


@app.command()
@command_errors
def demo():
    """Run a synthetic pairwise experiment with bundled data and no network calls."""
    settings = read_yaml(DATA / "skillstack.yaml", Settings)
    run_experiment(
        settings,
        DATA / "benchmarks/skill-interference.yaml",
        sorted((DATA / "skills").iterdir()),
        2,
        "demo",
    )


def folders():
    manifests = ROOT.glob("*/manifest.json")
    newest = sorted(
        manifests, key=lambda p: json.loads(p.read_bytes())["created_utc"], reverse=True
    )
    return [p.parent for p in newest]


@app.command()
@command_errors
def history():
    """List local experiments, including interrupted runs."""
    runs = folders()
    if not runs:
        console.print("No local runs yet.")
    for folder in runs:
        spec = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        status = "complete" if (folder / "summary.json").is_file() else "incomplete"
        console.print(
            f"{folder.name}  {status}  {spec['suite']}  {spec['planned_calls']} planned calls"
        )


class Format(str, Enum):
    terminal = "terminal"
    json = "json"
    html = "html"


@app.command()
@command_errors
def report(
    run_id: Annotated[str | None, typer.Argument()] = None,
    format: Annotated[Format, typer.Option()] = Format.html,
):
    """Render a saved run or the most recent completed run."""
    folder = (
        run_dir(run_id)
        if run_id
        else next((p for p in folders() if (p / "summary.json").exists()), None)
    )
    if not folder:
        raise ValueError("No completed runs found")
    summary = read_summary(folder)
    if format == Format.terminal:
        terminal(summary)
    elif format == Format.json:
        typer.echo(json.dumps(summary, indent=2))
    else:
        html_report(folder, summary)
        console.print(str(folder / "report.html"))


@app.command()
@command_errors
def diff(before: str, after: str):
    """Compare matching models and configurations on the same suite."""
    a, b = (read_summary(run_dir(i)) for i in (before, after))
    if a["run"]["suite_sha256"] != b["run"]["suite_sha256"]:
        raise ValueError("The benchmark suite changed between runs")
    count = 0
    for model in sorted(a["models"].keys() & b["models"].keys()):
        old, new = (s["models"][model]["configurations"] for s in (a, b))
        for name in sorted(old.keys() & new.keys()):
            count += 1
            change = new[name]["rate"] - old[name]["rate"]
            declines = [
                t for t, v in new[name]["task_rates"].items() if v < old[name]["task_rates"][t]
            ]
            console.print(
                f"{model}  {name}  {pp(change)}  declining tasks: {', '.join(declines) or 'none'}"
            )
    if not count:
        raise ValueError("Runs have no matching models and configurations")
