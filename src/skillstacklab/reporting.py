import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from rich.console import Console
from rich.table import Table

from .engine import atomic_write

console = Console(highlight=False, markup=False)
SCOPE = "Instruction mode injects SKILL.md bodies. Skill discovery, resource loading and script execution are outside its scope."


def pp(value):
    return f"{100 * value:+.1f} pp"


def terminal(summary):
    console.print(f"SkillStack  /  {summary['run']['suite']}")
    for model, data in summary["models"].items():
        table = Table(title=f"{model}" + (" (synthetic demo)" if model.startswith("mock/") else ""))
        for col in ("Configuration", "Passed", "Rate", "Lift", "Tokens", "Est. USD"):
            table.add_column(col)
        for label, v in data["configurations"].items():
            table.add_row(
                label,
                f"{v['passes']}/{v['observations']}",
                f"{v['rate']:.0%}",
                pp(v["lift"]),
                str(v["input_tokens"] + v["output_tokens"]),
                f"{v['estimated_usd']:.6f}",
            )
        console.print(table)
        for p in data["pairs"]:
            console.print(
                f"{p['pair']}   Interaction {pp(p['interaction'])}   95% CI [{pp(p['ci95'][0])}, {pp(p['ci95'][1])}]   vs best single {pp(p['vs_best_single'])}"
            )
    console.print(SCOPE)
    if summary["accounting"]["unconfirmed_attempts"]:
        console.print(
            f"Unconfirmed attempts: {summary['accounting']['unconfirmed_attempts']}; reserved USD {summary['accounting']['unconfirmed_reserved_usd']:.6f}"
        )


def html_report(folder, summary):
    env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)
    env.filters["pp"] = pp
    html = env.get_template("report.html").render(s=summary, scope=SCOPE)
    atomic_write(folder / "report.html", html)


def read_summary(folder):
    path = folder / "summary.json"
    if not path.is_file():
        raise ValueError(f"{folder.name} has no completed summary. Resume the run to finish it.")
    return json.loads(path.read_text(encoding="utf-8"))
