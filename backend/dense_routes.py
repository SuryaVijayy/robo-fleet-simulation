"""Isolate the added connector choice. Keep archived orders for short probes."""

from concurrent.futures import ProcessPoolExecutor

from dense_parking import OUT, SEEDS, run
from warehouse.lab.runner import save
from warehouse.operations.results import estimate

if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        args = [
            (n, s, True, True, r, long)
            for long in (False, True)
            for n in (64, 100)
            for s in (SEEDS[:6] if long else SEEDS)
            for r in ("legacy", "orthogonal")
        ]
        rows = [
            dict(routing=a[-2], extended=a[-1], **row)
            for a, row in zip(args, pool.map(run, args))
        ]
    pairs = []
    for long in [False, True]:
        for n in [64, 100]:
            group = [r for r in rows if r["extended"] == long and r["n"] == n]
            pairs.append(
                dict(
                    n=n,
                    extended=long,
                    **{
                        k: estimate(
                            [b[k] - a[k] for a, b in zip(group[::2], group[1::2])]
                        )
                        for k in ["completed", "completion", "throughput_h"]
                    },
                )
            )
    save(OUT / "routes.json", {"rows": rows, "pairs": pairs})
