from collections import Counter
from math import isfinite

from ..lab.runner import digest
from ..operations.results import estimate
from .problem import SCALES


def assess(p, c, trials):
    samples = []
    reasons = Counter()
    costs = []
    failures = []
    for row in trials:
        seed = row["seed"]
        if "metrics" not in row:
            reasons["invalid trial"] += 1
            failures.append({"seed": seed, "error": row["error"]})
            continue
        m = row["metrics"]
        cost, parts = p.prices.evaluate(c, m)
        values = m | cost
        bad = []
        if m["collisions"] != 0:
            bad.append("collision audit")
        if not m["arrivals"]:
            bad.append("empty release cohort")
        if m["backlog_final"] or m["completion"] != 1:
            bad.append("unfinished work")
        for k in sorted(set(p.objectives) | set(p.minimum) | set(p.maximum)):
            v = values.get(k)
            if v is None or not isfinite(v):
                bad.append(f"{k} undefined")
            elif k in p.minimum and v < p.minimum[k]:
                bad.append(f"{k} below {p.minimum[k]:g}")
            elif k in p.maximum and v > p.maximum[k]:
                bad.append(f"{k} above {p.maximum[k]:g}")
        if bad:
            failures.append({"seed": seed, "error": ", ".join(bad)})
        reasons.update(bad)
        samples.append({"seed": seed, "metrics": values})
        costs.append(parts)
    if not samples:
        reasons["no valid runs"] += 1
    stats = (
        {k: estimate([x["metrics"][k] for x in samples]) for k in samples[0]["metrics"]}
        if samples
        else {}
    )
    components = (
        {k: estimate([x[k] for x in costs])["mean"] for k in costs[0]} if costs else {}
    )
    return {
        "id": digest(c),
        "config": c,
        "eligible": not reasons,
        "score": p.score({k: v["mean"] for k, v in stats.items()})
        if not reasons
        else None,
        "stats": stats,
        "components": components,
        "violations": dict(reasons),
        "failures": failures,
        "samples": samples,
    }


def dominates(a, b, keys):
    if not a["eligible"] or not b["eligible"]:
        return False
    changes = [
        (a["stats"][k]["mean"] - b["stats"][k]["mean"]) / SCALES[k] for k in keys
    ]
    return all(x <= 0 for x in changes) and any(x < 0 for x in changes)


def rank(p, results):
    keys = [k for k, w in p.objectives.items() if w]
    good = [x for x in results if x["eligible"]]
    for x in results:
        x["pareto"] = x["eligible"] and not any(dominates(y, x, keys) for y in good)
    return sorted(results, key=lambda x: (not x["eligible"], x["score"] or 0, x["id"]))
