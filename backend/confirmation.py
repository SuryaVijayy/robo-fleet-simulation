"""Post-selection confirmation. Frozen designs, no reselection."""

from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from warehouse.decision.economics import breakeven
from warehouse.decision.problem import Problem
from warehouse.decision.ranking import assess
from warehouse.decision.validation import paired
from warehouse.lab.runner import ROOT, Batch, execute, read, save

SEEDS = list(range(19001, 19007))
DATA = ROOT.parent / "benchmarks"


def evaluate_pair(p, cases, runs):
    out = {}
    cash = []
    for name, c in cases.items():
        rows = sorted((x for x in runs if x["case"] == name), key=lambda x: x["seed"])
        out[name] = a = assess(p, c, rows)
        if len(a["samples"]) == len(SEEDS):
            cash.append(
                {k: a["stats"][k]["mean"] for k in ("cost_h", "opex_h", "capex")}
                | {
                    "orders_h": mean(
                        x["metrics"]["total_done"] * 3600 / x["metrics"]["ticks"]
                        for x in rows
                    )
                }
            )
    out["paired"] = paired(out["manual"], out["selected"])
    out["cash"] = breakeven(*cash, margin=2) if len(cash) == 2 else None
    return out


def main():
    results = {}
    for name in ("sizing", "dispatch", "layout", "charging", "robust"):
        x = read(DATA / "phase8" / (name + ".json"))
        p = Problem.model_validate(x["problem"])
        assert not set(p.seeds + p.holdout) & set(SEEDS)
        selection = x["recommendation"]["id"]
        for factor in (1, 1.5):
            cases = {
                "manual": p.baseline(),
                "selected": x["checks"][selection]["nominal"]["config"],
            }
            cases = {k: c | {"rate": c["rate"] * factor} for k, c in cases.items()}
            with TemporaryDirectory() as tmp:
                runs = execute(
                    Batch(cases=cases, seeds=SEEDS, workers=4), Path(tmp) / "run"
                )
            pair = evaluate_pair(p, cases, runs)
            high = p.model_copy(
                update={
                    "prices": p.prices.model_copy(
                        update={
                            "robot": p.prices.robot * 1.5,
                            "electricity_kwh": p.prices.electricity_kwh * 2,
                            "labor_h": 20,
                            "downtime_robot_h": 5,
                        }
                    )
                }
            )
            results[f"{name}-{factor}"] = {
                "selection": selection,
                "runs": runs,
                "result": pair,
                "prices": p.prices.model_dump(),
                "high_prices": high.prices.model_dump(),
                "sensitivity": evaluate_pair(high, cases, runs),
            }
            print(
                name,
                factor,
                pair["manual"]["eligible"],
                pair["selected"]["eligible"],
                flush=True,
            )
    save(DATA / "release" / "confirmation.json", results)


if __name__ == "__main__":
    main()
