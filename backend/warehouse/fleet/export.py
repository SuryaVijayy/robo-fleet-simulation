import csv
import json
from dataclasses import asdict
from io import StringIO

from .engine import Engine
from .metrics import summarize


def csv_text(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0].keys())
    writer.writeheader()
    for row in rows:
        # Quote user-provided spreadsheet formulas as literal labels.
        writer.writerow(
            {
                k: "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for k, v in row.items()
            }
        )
    return out.getvalue()


def inputs_for(scenario):
    inputs = asdict(scenario)
    inputs["obstacles"] = sorted(inputs["obstacles"])
    return inputs


def report(engine):
    if not engine.stop:
        raise ValueError("Complete the run before exporting")
    frames, robots, tasks = summarize(engine)
    inputs = inputs_for(engine.scenario)
    return {
        "version": "2.0",
        "inputs": inputs,
        "stop": engine.stop,
        "elapsed": engine.t,
        "limits": {
            "horizon": 16,
            "recovery_horizon": 32,
            "search": engine.budget.per_search,
            "expansions": engine.initial_budget,
        },
        "expansions": engine.initial_budget - engine.budget.remaining,
        "searches": dict(engine.searches),
        "frames": frames,
        "events": [asdict(e) for e in engine.events],
        "robots": robots,
        "tasks": tasks,
        "metrics": frames[-1]["metrics"],
    }


def tables(data):
    summary = {k: data["inputs"][k] for k in ("seed", "policy", "ticks")}
    summary.update(
        version=data["version"],
        stop=data["stop"],
        elapsed=data["elapsed"],
        fleet_size=len(data["robots"]),
        orders=len(data["tasks"]),
        **data["metrics"],
    )
    return {
        "run": csv_text([summary]),
        "robots": csv_text(data["robots"]),
        "tasks": csv_text(data["tasks"]),
    }


def save(data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "experiment.json").write_text(
        json.dumps(data, sort_keys=True), encoding="utf8"
    )
    for name, text in tables(data).items():
        (folder / f"{name}.csv").write_text(text, encoding="utf8")


def replay(data):
    from .model import Order, Start
    from .routing import Budget
    from .workload import generate

    params = dict(data["inputs"])
    params["obstacles"] = map(tuple, params["obstacles"])
    params["robots"] = [Start(r["id"], tuple(r["cell"])) for r in params["robots"]]
    params["orders"] = [
        Order(o["id"], tuple(o["pickup"]), tuple(o["delivery"]), o["release"])
        for o in params["orders"]
    ]
    limits = data["limits"]
    return report(
        Engine(generate(**params), Budget(limits["expansions"], limits["search"])).run()
    )
