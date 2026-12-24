"""Replay candidate selection over complete measured training tables."""

from random import Random

from decision_cases import OUT
from warehouse.decision.problem import Problem
from warehouse.decision.ranking import assess, rank
from warehouse.decision.search import choose
from warehouse.lab.runner import digest, read, save
from warehouse.operations.results import estimate


def compare(report):
    p = Problem.model_validate(report["problem"])
    table = {r["id"]: r for r in report["ranked"]}
    configs = list(p.candidates())
    assert {digest(x) for x in configs} == table.keys()
    opt = min(x["score"] for x in table.values() if x["eligible"])
    result = {}
    for method in ("random", "adaptive"):
        q = p.model_copy(update={"method": method})
        runs = []
        for seed in range(100):
            rng = Random(seed)
            history = []
            left = list(configs)
            for _ in range(min(len(left), 5)):
                pick = choose(q, left, history, rng)
                history.append(table[digest(left.pop(pick))])
            winner = min(
                (r for r in history if r["eligible"]),
                key=lambda r: r["score"],
                default=None,
            )
            runs.append(
                {
                    "seed": seed,
                    "order": [r["id"][:10] for r in history],
                    "regret": winner["score"] - opt if winner else None,
                }
            )
        result[method] = {
            "runs": runs,
            "exact": sum(r["regret"] == 0 for r in runs),
            "no_feasible": sum(r["regret"] is None for r in runs),
            "conditional_regret": estimate([r["regret"] for r in runs]),
        }
    return result


def sensitivity(report):
    p = Problem.model_validate(report["problem"])
    out = []
    for key in ["electricity_kwh", "robot", "service_slot"]:
        for factor in [0.5, 2]:
            q = p.model_copy(
                update={
                    "prices": p.prices.model_copy(
                        update={key: getattr(p.prices, key) * factor}
                    )
                }
            )
            estimates = rank(
                q,
                [
                    assess(q, r["config"], r["samples"])
                    for r in report["ranked"]
                    if len(r["samples"]) == len(p.seeds)
                ],
            )
            first = next((x for x in estimates if x["eligible"]), None)
            out.append(
                {
                    "key": key,
                    "factor": factor,
                    "id": first["id"] if first else None,
                    "cost_h": first["stats"]["cost_h"]["mean"] if first else None,
                }
            )
    return out


if __name__ == "__main__":
    results = {}
    for case in ["sizing", "dispatch", "layout", "charging", "robust"]:
        report = read(OUT / (case + ".json"))
        results[case] = {"search": compare(report), "sensitivity": sensitivity(report)}
    save(OUT / "comparison.json", results)
