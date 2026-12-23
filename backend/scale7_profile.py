"""Isolated process timing and output equality against archived Phase 6."""

import hashlib
import json
import subprocess
import sys
import time
from cProfile import Profile
from pathlib import Path
from pstats import Stats

import capacity_profile as archive
from capacity_benchmark import warehouse


def run(root, profile):
    sys.path.insert(0, root)
    from scale_benchmark import peak
    from warehouse.operations.results import metrics
    from warehouse.physical import engine
    from warehouse.physical.capacity import analyze
    from warehouse.physical.layout import Layout

    assert Path(engine.__file__).resolve().is_relative_to(root)
    if sys.argv[3] == "rotation":
        from warehouse.physical.kinetic import KineticEngine

        original = KineticEngine.inspect

        def uncached(e, lo, hi):
            e.static_audit = None
            return original(e, lo, hi)

        KineticEngine.inspect = uncached
    data = json.load(sys.stdin)
    s = Layout.model_validate(data)
    pr = Profile()
    if profile:
        pr.enable()
    start = time.perf_counter()
    e = engine.Engine(s, True).run()
    simulate = time.perf_counter()
    stats = metrics(e)
    result = analyze(e)
    end = time.perf_counter()
    raw = json.dumps(
        [e.events, e.frames, stats, result], sort_keys=True, separators=(",", ":")
    ).encode()
    encoded = time.perf_counter()
    if profile:
        pr.disable()
    functions = {
        f"{Path(path).name}:{name}": round(total * 1000, 3)
        for (path, _, name), (_, _, _, total, _) in (
            Stats(pr).stats.items() if profile else []
        )
        if "/warehouse/" in path
    }
    return {
        "sim_ms": (simulate - start) * 1000,
        "metrics_ms": (end - simulate) * 1000,
        "encode_ms": (encoded - end) * 1000,
        "hash": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "peak_mb": peak(),
        "inclusive_ms": functions,
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(run(sys.argv[1], int(sys.argv[2]))))
    else:
        archive.BASE = "5fd4d53"
        results = []
        with archive.archived() as old:
            for n in [16, 100]:
                for seed in [7, 42, 101, 137]:
                    body, *_ = warehouse(12, seed, density="dense", size=n)
                    body["access"] = {"admission": "scheduled", "parking": "clear"}
                    pair = []
                    for version, root in [
                        ("5fd4d53", old),
                        ("rotation", archive.ROOT),
                        ("current", archive.ROOT),
                    ]:
                        r = json.loads(
                            subprocess.check_output(
                                [
                                    sys.executable,
                                    __file__,
                                    str(root),
                                    str(int(seed == 7)),
                                    version,
                                ],
                                input=json.dumps(body),
                                text=True,
                            )
                        )
                        pair.append(dict(n=n, seed=seed, version=version, **r))
                    assert len({r["hash"] for r in pair}) == 1
                    results.extend(pair)
        out = archive.OUT.parent / "scale7"
        out.mkdir(exist_ok=True)
        (out / "profile.json").write_text(json.dumps(results, indent=1))
