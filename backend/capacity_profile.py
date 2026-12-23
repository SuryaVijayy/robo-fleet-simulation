"""Profile identical finite trajectories in isolated interpreters."""

import csv
import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "benchmarks" / "capacity"
BASE = "b6d7a17"


@contextmanager
def archived():
    with TemporaryDirectory() as d:
        data = subprocess.check_output(
            ["git", "archive", BASE, "backend"], cwd=ROOT.parent
        )
        subprocess.run(["tar", "-xf", "-", "-C", d], input=data, check=True)
        yield (Path(d) / "backend").resolve()


def measure(path, trace, profile):
    from cProfile import Profile
    from pstats import Stats

    sys.path.insert(0, str(path))
    from physical_benchmark import setups
    from scale_benchmark import peak
    from warehouse.physical import engine

    assert Path(engine.__file__).resolve().is_relative_to(path)
    s = setups(16, 0.75)[1]
    for u in s.robots:
        u.profile = u.profile.model_copy(update={"motion": "differential"})
    pr = Profile()
    start = perf_counter()
    if profile:
        pr.enable()
    e = engine.Engine(s, check_clearance=True).run()
    if profile:
        pr.disable()
    elapsed = perf_counter() - start
    size = peak()
    start = perf_counter()
    encoded = json.dumps(e.frames, separators=(",", ":"))
    encoding = perf_counter() - start
    for frame in e.frames:
        for r in frame["robots"]:
            r.pop("blockers", None)
    trace.write_text(json.dumps([e.frames, e.events], sort_keys=True))
    result = {
        "tick_ms": 1000 * elapsed / s.ticks,
        "planning_queries": sum(e.plans.values()),
        "peak_mib": size,
        "trace_bytes": len(encoded.encode()),
        "encode_ms": 1000 * encoding,
    }
    if profile:
        stats = Stats(pr).stats
        for category, module, functions in [
            ("sweep", "geometry.py", ["sweep"]),
            ("geometry_check", "geometry.py", ["segment"]),
            ("planning", "kinetic.py", ["query"]),
            ("energy", "budget.py", ["estimate"]),
            ("reservation", "timed.py", ["commit"]),
            ("audit", "kinetic.py", ["inspect"]),
            ("sampling", "kinetic.py", ["sample"]),
        ]:
            hits = [
                info
                for (file, _, name), info in stats.items()
                if file.endswith(module) and name in functions
            ]
            result[category + "_ms"] = 1000 * sum(info[3] for info in hits)
            result[category + "_calls"] = sum(info[1] for info in hits)
    print(json.dumps(result))


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    with archived() as base:
        for trial in range(4):
            for name, root in [("phase5", base), ("cached", ROOT)]:
                trace = base.parent / name
                raw = subprocess.check_output(
                    [
                        sys.executable,
                        __file__,
                        str(root),
                        str(trace),
                        str(int(trial == 3)),
                    ]
                )
                rows.append(
                    {
                        "engine": name,
                        "trial": trial + 1,
                        "profiled": trial == 3,
                        **json.loads(raw),
                    }
                )
                if name == "cached":
                    assert trace.read_bytes() == (base.parent / "phase5").read_bytes()
    with (OUT / "profile.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[-1]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        measure(Path(sys.argv[1]), Path(sys.argv[2]), bool(int(sys.argv[3])))
