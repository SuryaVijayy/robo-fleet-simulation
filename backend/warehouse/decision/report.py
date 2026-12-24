"""Evidence package and CLI. Select in training order, veto on any validation failure."""

import argparse
from pathlib import Path

from ..lab.runner import read, save
from .problem import Problem
from .ranking import assess, rank
from .search import Cancelled, checkpoint, explore
from .validation import validate


def recommend(p, ranked, checks):
    winner = None
    for r in ranked:
        tested = checks.get(r["id"])
        r["status"] = "Rejected" if not r["eligible"] else "Outside shortlist"
        if tested:
            failed = [k for k, x in tested.items() if not x["eligible"]]
            r["status"] = "Failed " + ", ".join(failed) if failed else "Passed"
            if not failed and winner is None:
                winner = r
    if not winner:
        return {
            "id": None,
            "explanation": [
                "No evaluated configuration met all requirements in training and validation. Check rejected seeds and shortlist coverage."
            ],
        }
    tests = checks[winner["id"]]
    nominal = tests["nominal"]

    def mean(k):
        return nominal["stats"][k]["mean"]

    delays = {
        k: mean(k + "_s")
        for k in ("routing", "workstation", "charging", "staging", "recovery")
    }
    largest = max(delays, key=delays.get)
    lines = [
        f"First passing design in training score order. Nominal holdout averaged {mean('throughput_h'):.1f} deliveries/h and an illustrative USD {mean('cost_h'):.2f}/h.",
        f"Largest observed delay was {largest} at {delays[largest]:.1f} robot-seconds per observation."
        if delays[largest]
        else "No classified congestion delay was observed.",
    ]
    if "demand" in tests:
        m = tests["demand"]["stats"]
        lines.append(
            f"At {p.demand_multiplier:g} times demand, completion averaged {m['completion']['mean']:.1%} and backlog growth was {m['growth_h']['mean']:.1f} orders/h."
        )
    for r in [x for x in ranked if x != winner][:3]:
        why = r["status"]
        if why == "Rejected":
            why += ", " + ", ".join(r["violations"])
        elif why == "Passed":
            why = f"training score {r['score']:.4f} versus {winner['score']:.4f} (lower wins, ID breaks ties)"
        lines.append(f"{r['id'][:7]} · {why}.")
    lines.append(
        "Finite simulated sample with hypothetical prices. Validation screens the shortlist and cannot certify unseen workloads."
    )
    return {"id": winner["id"], "explanation": lines, "delays": delays}


def run(p, folder, cache):
    rev = checkpoint(p, folder)
    try:
        ranked = rank(p, explore(p, folder, cache, assess, rev))
        tests = validate(p, ranked, folder, cache, rev)
        recommendation = recommend(p, ranked, tests)
        result = {
            "revision": rev,
            "problem": p.model_dump(),
            "ranked": ranked,
            "checks": tests,
            "recommendation": recommendation,
        }
        save(folder / "report.json", result)
        save(folder / "progress.json", {"state": "complete", "evaluated": len(ranked)})
        return result
    except Cancelled:
        save(folder / "progress.json", {"state": "cancelled"})
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("spec", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    (args.folder / "cancel").unlink(missing_ok=True)
    result = run(
        Problem.model_validate(read(args.spec)),
        args.folder,
        args.folder.parent / "cache",
    )
    if result:
        print(result["recommendation"])
