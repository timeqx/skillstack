import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from rich.console import Console
from rich.table import Table

from .engine import BASE, atomic_write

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
        for effect in data.get("order_effects", []):
            console.print(
                f"Order change {effect['forward']} → {effect['reverse']}: {pp(effect['delta'])}"
            )
        for skill, effect in data.get("ablations", {}).items():
            console.print(f"Remove {skill} from full stack: {pp(effect['delta'])}")
    console.print(scope_text(summary))
    if summary["accounting"]["unconfirmed_attempts"]:
        console.print(
            f"Unconfirmed attempts: {summary['accounting']['unconfirmed_attempts']}; reserved USD {summary['accounting']['unconfirmed_reserved_usd']:.6f}"
        )


def scope_text(summary):
    if summary["run"].get("mode") == "native":
        return "Experimental native mode evaluates discovery and tool use inside an isolated agent runtime."
    return SCOPE


def display_name(name):
    return "Baseline" if name == BASE else name


def report_view(data):
    configs = data["configurations"]
    skills = sorted(n for n in configs if n != BASE and " + " not in n)
    tokens = {
        n: (c["input_tokens"] + c["output_tokens"]) / c["observations"] for n, c in configs.items()
    }
    best = min(configs, key=lambda n: (-configs[n]["rate"], tokens[n], n != BASE, n))
    base_tokens = tokens[BASE]
    lookup = {tuple(p["pair"].split(" + ")): p for p in data["pairs"]}
    ordered = bool(data.get("order_effects"))
    grid = [
        [lookup.get((a, b)) or (None if ordered else lookup.get((b, a))) for b in skills]
        for a in skills
    ]
    # Efficiency uses total tokens, so a beneficial skill that saves tokens still ranks.
    efficiency = [
        (n, configs[n]["lift"] * 100 * 1000 / t) for n, t in tokens.items() if t and n != BASE
    ]
    return {
        "skills": skills,
        "grid": grid,
        "ordered": ordered,
        "best": best,
        "overhead": (tokens[best] / base_tokens - 1) if base_tokens else None,
        "efficiency": sorted(efficiency, key=lambda entry: (-entry[1], entry[0])),
    }


def signed(value):
    scaled = round(value * 100, 1)
    return (f"{scaled:+g}" if scaled else "0").replace("-", "−")


def html_report(folder, summary):
    env = Environment(
        loader=FileSystemLoader(Path(__file__).parent),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["pp"] = pp
    env.filters.update(signed=signed, display_name=display_name)
    html = env.get_template("report.html").render(
        s=summary, scope=scope_text(summary), view_for=report_view
    )
    atomic_write(folder / "report.html", html)


def read_summary(folder):
    path = folder / "summary.json"
    if not path.is_file():
        raise ValueError(f"{folder.name} has no completed summary. Resume the run to finish it.")
    return json.loads(path.read_text(encoding="utf-8"))
