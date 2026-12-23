"""Summarize independent runs and paired policy differences, then draw the report."""

import csv
import gzip
import math
from collections import defaultdict
from statistics import mean

from capacity_profile import OUT
from warehouse.operations.results import estimate

METRICS = [
    "throughput_h",
    "growth_h",
    "completion",
    "backlog_stop",
    "backlog_final",
    "mean_s",
    "p95_s",
    "clear_s",
    "utilization",
    "mean_queue",
    "routing_s",
    "workstation_s",
    "staging_s",
    "charging_s",
    "recovery_s",
    "deadlocks",
    "recoveries",
    "tick_ms",
    "peak_mib",
]
COLORS = {"baseline": "#57667d", "guarded": "#c26323", "combined": "#00766d"}
LABELS = {
    "baseline": "Phase 5",
    "guarded": "Guard only",
    "combined": "Scheduled + clear",
}


def write(name, rows):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def data():
    groups = defaultdict(dict)
    for experiment in ("demand", "stations", "fleet"):
        with (OUT / f"{experiment}.csv").open() as f:
            for row in csv.DictReader(f):
                label = row["case"]
                if experiment == "fleet":
                    label += "_" + row["robots"]
                if experiment == "stations" and label == "split1":
                    experiment_key, label = "demand", "6"
                else:
                    experiment_key = experiment
                key = experiment_key, label, row["policy"]
                assert row["seed"] not in groups[key]
                groups[key][row["seed"]] = {
                    k: float(row[k]) if row[k] else None for k in METRICS
                }
    return groups


def summarize(groups):
    rows = []
    for (exp, label, policy), values in groups.items():
        for metric in METRICS:
            record = {
                "experiment": exp,
                "case": label,
                "policy": policy,
                "metric": metric,
            }
            rows.append(
                {
                    **record,
                    "minus": "",
                    **estimate([v[metric] for v in values.values()]),
                }
            )
            if exp == "stations":
                controls = [("demand", "6", "combined")]
                if label == "charging2":
                    controls.append(("stations", "charging1", "combined"))
            else:
                controls = [
                    (exp, label, p)
                    for p in ("baseline", "guarded")
                    if (exp, label, p) in groups
                    and p != policy
                    and policy != "baseline"
                ]
                if policy == "staged":
                    controls.append((exp, label, "combined"))
            for control in controls:
                original = groups[control]
                assert original.keys() == values.keys()
                diff = [
                    v[metric] - original[k][metric]
                    for k, v in values.items()
                    if v[metric] is not None and original[k][metric] is not None
                ]
                rows.append(
                    {**record, "minus": control[1] + " " + control[2], **estimate(diff)}
                )
    return rows


def plot(name, title, subtitle, panels, xlabel, history=False):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="444" viewBox="0 0 1160 444">',
        '<rect width="1160" height="444" fill="#f7f9fc" rx="14"/>',
        '<g font-family="Helvetica,Arial,sans-serif" fill="#162d43" font-size="14">',
    ]

    def text(x, y, value, attrs=""):
        svg.append(f'<text x="{x:g}" y="{y:g}" {attrs}>{value}</text>')

    text(30, 37, title, 'font-size="23" font-weight="bold"')
    text(30, 62, subtitle, 'fill="#536379"')
    for i, key in enumerate(panels[0][1]):
        x = 670 + i * 141
        svg.append(f'<rect x="{x}" y="28" width="18" height="4" fill="{COLORS[key]}"/>')
        text(x + 24, 35, LABELS[key])
    for i, (heading, lines) in enumerate(panels):
        x0 = 80 + 570 * i
        text(x0 - 28, 110, heading, 'font-size="17" font-weight="bold"')
        values = [v for series in lines.values() for _, v in series]
        high = max(v["high95"] or v["mean"] for v in values)
        scale = 10 ** math.floor(math.log10(high / 5))
        step = math.ceil(high / (scale * 5)) * scale
        if "(%)" in heading:
            step = 20
        xs = sorted({p for series in lines.values() for p, _ in series})

        def X(p, left=x0, points=xs):
            return left + 466 * (p - points[0]) / (points[-1] - points[0])

        def Y(v, unit=step):
            return 361 - 218 * min(5 * unit, max(v, 0)) / (5 * unit)

        for j in range(6):
            y = Y(step * j)
            text(x0 - 11, y + 5, f"{j * step:g}", 'text-anchor="end" fill="#5b6a7e"')
            svg.append(f'<path d="M{x0} {y}h466" stroke="#d7dfe9"/>')
        if history:
            for t, label in ((120, "Observation"), (600, "Drain")):
                svg.append(
                    f'<path d="M{X(t)} 143V361" stroke="#8695a5" stroke-dasharray="5 4"/>'
                )
                text(X(t) + 6, 137, label, 'fill="#57667d" font-size="12"')
        for p in xs:
            if not history or p in (30, 120, 300, 450, 600, 750, 900):
                text(X(p), 384, f"{p:g}", 'text-anchor="middle"')
        text(x0 + 233, 418, xlabel, 'text-anchor="middle" fill="#536379"')
        for key, series in lines.items():
            color = COLORS[key]
            pts = " ".join(f"{X(p):.2f},{Y(v['mean']):.2f}" for p, v in series)
            svg.append(
                f'<polyline stroke="{color}" stroke-width="2.7" points="{pts}" fill="none"/>'
            )
            for p, v in series:
                x, y = X(p), Y(v["mean"])
                if not history and v["low95"] is not None:
                    lo, hi = Y(v["low95"]), Y(v["high95"])
                    svg.append(
                        f'<path d="M{x} {lo}V{hi}m-4 0h8M{x - 4} {lo}h8" stroke="{color}" opacity=".6" stroke-width="1.6"/>'
                    )
                svg.append(
                    f'<circle cx="{x}" cy="{y}" r="{2 if history else 4}" fill="{color}"><title>{key}, {p:g} · {v["mean"]:.2f}</title></circle>'
                )
    svg.append("</g></svg>")
    (OUT / name).write_text("\n".join(svg) + "\n")


def figures(groups):
    def curve(exp, metric, prefix="", factor=1):
        lines = defaultdict(list)
        for (kind, label, policy), values in groups.items():
            if kind != exp or not label.startswith(prefix) or policy not in COLORS:
                continue
            sample = [
                v[metric] * factor for v in values.values() if v[metric] is not None
            ]
            lines[policy].append((float(label.removeprefix(prefix)), estimate(sample)))
        return {key: sorted(lines[key]) for key in COLORS if key in lines}

    plot(
        "demand.svg",
        "Offered demand and completed work",
        "Three robots · Run means and 95% intervals",
        [
            ("Deliveries per hour", curve("demand", "throughput_h")),
            (
                "Cohort completed by drain end (%)",
                curve("demand", "completion", factor=100),
            ),
        ],
        "Requested orders per minute",
    )
    plot(
        "fleet.svg",
        "Fleet size and throughput",
        "75-second stress tests · Run means and 95% intervals",
        [
            (
                "Sparse floor · deliveries per hour",
                curve("fleet", "throughput_h", "sparse_"),
            ),
            (
                "Dense floor · deliveries per hour",
                curve("fleet", "throughput_h", "dense_"),
            ),
        ],
        "Robots",
    )
    with gzip.open(OUT / "demand_series.csv.gz", "rt") as f:
        bins = defaultdict(list)
        for row in csv.DictReader(f):
            if row["case"] == "6":
                for field in ("backlog", "station_queue"):
                    t = 30 * math.ceil(int(row["second"]) / 30)
                    bins[field, row["policy"], t].append(int(row[field]))
    panels = []
    for k, heading in [
        ("backlog", "Open orders"),
        ("station_queue", "Robots waiting for station access"),
    ]:
        lines = {
            key: [
                (t, {"mean": mean(bins[k, key, t]), "high95": None})
                for t in range(30, 901, 30)
            ]
            for key in COLORS
        }
        panels.append((heading, lines))
    plot(
        "history.svg",
        "How congestion develops",
        "Six requests per minute · 30-second means across all seeds",
        panels,
        "End of interval (s)",
        True,
    )


if __name__ == "__main__":
    groups = data()
    write("estimates.csv", summarize(groups))
    figures(groups)
