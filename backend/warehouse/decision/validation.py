"""Matched, independent validation on a training-selected shortlist."""

from ..lab.runner import save
from ..operations.results import estimate
from .ranking import assess
from .search import evaluate


def stress_config(p, c, case):
    if case == "demand":
        return c | {"rate": c["rate"] * p.demand_multiplier}
    if case == "fault":
        return c | {"fault": True}
    if case == "speed":
        return c | {
            "speed": c["speed"] * p.speed_multiplier,
            "variability": min(0.8, c["variability"] + 0.12),
        }
    if case == "charging":
        return c | {"battery": min(c["battery"], 45)}
    return c


def paired(control, trial):
    base = {x["seed"]: x["metrics"] for x in control["samples"]}
    pairs = [
        (base[x["seed"]], x["metrics"]) for x in trial["samples"] if x["seed"] in base
    ]
    return (
        {
            k: estimate(
                [b[k] - a[k] for a, b in pairs if a[k] is not None and b[k] is not None]
            )
            for k in pairs[0][0]
        }
        if pairs
        else {}
    )


def validate(p, ranked, folder, cache, rev):
    cases = list(dict.fromkeys(["nominal", *p.stress]))
    selected = [x for x in ranked if x["eligible"]][: p.shortlist]
    targets = [("baseline", p.base.model_dump(exclude={"seed"}))] + [
        (x["id"], x["config"]) for x in selected
    ]
    out = {}
    for key, c in targets:
        out[key] = {}
        for case in cases:
            config = stress_config(p, c, case)
            trials, hit = evaluate(
                config,
                p.holdout,
                p.workers,
                cache,
                rev,
                lambda: (folder / "cancel").exists(),
            )
            record = assess(p, config, trials)
            if key != "baseline":
                record["delta"] = paired(out["baseline"][case], record)
            out[key][case] = record | {"cached": hit}
            save(
                folder / "progress.json",
                {
                    "state": "validating",
                    "evaluated": len(ranked),
                    "validations": sum(map(len, out.values())),
                    "total": len(targets) * len(cases),
                },
            )
    return out
