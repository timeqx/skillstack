import math
import random
from collections import defaultdict
from statistics import fmean, median, pstdev

from .engine import BASE


def interval(values, seed):
    """Percentile bootstrap of task means, keeping repeated trials together."""
    rng = random.Random(seed)
    if len(set(values)) == 1:
        return [values[0], values[0]]
    samples = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(1000))
    return [samples[24], samples[974]]


def summarize(spec, results, accounting):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in results:
        model, config, _, _ = row["job"]
        grouped[model][config].append(row)
    summary = {"run": spec, "accounting": accounting, "models": {}}
    seed = spec["settings"]["seed"]
    for model, configs in sorted(grouped.items()):
        rates = {}
        paired = {}
        for name, rows in configs.items():
            per_task = defaultdict(list)
            paired[name] = {}
            for r in rows:
                _, _, task, trial = r["job"]
                per_task[task].append(r["passed"])
                paired[name][task, trial] = r["passed"]
            rates[name] = {task: fmean(values) for task, values in sorted(per_task.items())}
        metrics = {}
        for name, rows in sorted(configs.items()):
            task_rates = rates[name]
            count = len(rows)
            passes = sum(r["passed"] for r in rows)
            usd = sum(r["estimated_usd"] for r in rows)
            seconds = sorted(r["latency_s"] for r in rows)
            lifts = [score - rates[BASE][task] for task, score in task_rates.items()]
            regressions = sorted(
                [
                    list(key)
                    for key, passed in paired[BASE].items()
                    if passed and not paired[name][key]
                ]
            )
            trials = defaultdict(list)
            for (_, trial), passed in paired[name].items():
                trials[trial].append(passed)
            metrics[name] = {
                "passes": passes,
                "observations": count,
                "rate": passes / count,
                "rate_ci95": interval(list(task_rates.values()), seed),
                "lift": fmean(lifts),
                "lift_ci95": interval(lifts, seed),
                "trial_rate_sd": pstdev([fmean(x) for x in trials.values()]),
                "input_tokens": sum(r["input_tokens"] for r in rows),
                "output_tokens": sum(r["output_tokens"] for r in rows),
                "estimated_usd": usd,
                "passes_per_dollar": passes / usd if usd else None,
                "median_s": median(seconds),
                "p95_s": seconds[math.ceil(0.95 * count) - 1],
                "assertion_rate": sum(sum(r["checks"]) for r in rows)
                / sum(len(r["checks"]) for r in rows),
                "regressions": regressions,
                "task_rates": task_rates,
            }
            if any("failed_assertions" in r for r in rows):
                metrics[name]["failures"] = [
                    {
                        "task": r["job"][2],
                        "trial": r["job"][3],
                        "assertions": r["failed_assertions"],
                    }
                    for r in rows
                    if r.get("failed_assertions")
                ]
        pairs = []
        for group, scores in sorted(rates.items()):
            if group.count(" + ") != 1:
                continue
            a, b = group.split(" + ")
            effects = [v - rates[a][t] - rates[b][t] + rates[BASE][t] for t, v in scores.items()]
            pairs.append(
                {
                    "pair": group,
                    "interaction": fmean(effects),
                    "ci95": interval(effects, seed),
                    "vs_best_single": metrics[group]["rate"]
                    - max(metrics[a]["rate"], metrics[b]["rate"]),
                    "vs_baseline": metrics[group]["lift"],
                }
            )
        summary["models"][model] = {"configurations": metrics, "pairs": pairs}
        details = summary["models"][model]
        for p in pairs:
            a, b = p["pair"].split(" + ")
            reverse = f"{b} + {a}"
            if a < b and reverse in metrics:
                delta = [v - rates[p["pair"]][t] for t, v in rates[reverse].items()]
                details.setdefault("order_effects", []).append(
                    {
                        "forward": p["pair"],
                        "reverse": reverse,
                        "delta": fmean(delta),
                        "ci95": interval(delta, seed),
                    }
                )
        if stack := spec.get("ablation_stack"):
            full = " + ".join(stack)
            details["ablations"] = {}
            for skill in stack:
                subset = " + ".join(s for s in stack if s != skill)
                delta = [v - rates[full][t] for t, v in rates[subset].items()]
                details["ablations"][skill] = {"delta": fmean(delta), "ci95": interval(delta, seed)}
    return summary
