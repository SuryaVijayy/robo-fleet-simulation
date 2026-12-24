"""Bounded candidate search. A decision uses complete replicated outcomes only."""

from random import Random

from ..lab.runner import Batch, digest, execute, read, revision, rows, save
from .problem import Problem


class Cancelled(Exception):
    pass


def evaluate(config, seeds, workers, cache, rev, cancelled):
    folder = cache / digest([rev, config, seeds])
    if cancelled():
        raise Cancelled
    if revision() != rev:
        raise ValueError("Revision changed during search")
    prior = rows(folder)
    if len(prior) == len(seeds) and all("metrics" in r for r in prior):
        return prior, True
    batch = Batch(cases={"candidate": config}, seeds=seeds, workers=workers)
    trials = execute(batch, folder, retry=True, cancelled=cancelled)
    if cancelled():
        raise Cancelled
    return trials, False


def choose(problem, remaining, history, rng):
    if problem.method == "exhaustive":
        return 0
    valid = [x for x in history if x.get("eligible")]
    if problem.method == "random" or not valid or len(history) % 4 == 0:
        return rng.randrange(len(remaining))
    best = min(valid, key=lambda r: r["score"])["config"]

    def value(c, k):
        if "." not in k:
            return c[k]
        a, b = k.split(".")
        return c[a].get(b)

    def distance(c):
        return sum(value(best, k) != value(c, k) for k in problem.variables)

    closest = min(map(distance, remaining))
    return rng.choice([i for i, c in enumerate(remaining) if distance(c) == closest])


def explore(problem: Problem, folder, cache, assess, rev):
    rng = Random(problem.search_seed)
    remaining = list(problem.candidates())
    budget = min(problem.budget, len(remaining))
    history = []

    def cancelled():
        return (folder / "cancel").exists()

    for i in range(budget):
        if cancelled():
            raise Cancelled
        c = remaining.pop(choose(problem, remaining, history, rng))
        path = folder / f"candidate-{i}.json"
        if path.exists():
            result = read(path)
            if result["config"] != c:
                raise ValueError("Checkpoint order changed")
        else:
            trials, hit = evaluate(
                c, problem.seeds, problem.workers, cache, rev, cancelled
            )
            result = assess(problem, c, trials) | {"cached": hit}
            save(path, result)
        history.append(result)
        save(
            folder / "progress.json",
            {
                "state": "searching",
                "evaluated": len(history),
                "budget": budget,
                "cached": sum(r["cached"] for r in history),
            },
        )
    return history


def checkpoint(problem, folder):
    folder.mkdir(parents=True, exist_ok=True)
    rev = revision()
    meta = {"revision": rev, "problem": problem.model_dump(mode="json")}
    if (folder / "input.json").exists() and read(folder / "input.json") != meta:
        raise ValueError("Changed problem or revision. Start a new search.")
    save(folder / "input.json", meta)
    return rev
