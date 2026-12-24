"""Replay fixed studies into scratch space. No reselection or extra evidence."""

from pathlib import Path
from tempfile import TemporaryDirectory

import confirmation
import release_trials
from warehouse.lab.runner import read

VOLATILE = {
    "wall_s",
    "planning_ms_tick",
    "ms_tick",
    "speed",
    "peak_mb",
    "revision",
    "id",
}


def stable(values):
    return {k: v for k, v in values.items() if k not in VOLATILE}


def verify():
    original = release_trials.OUT
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "phase8").symlink_to(original.parent / "phase8")
        release_trials.OUT = root / "release"
        confirmation.DATA = root
        for name in ("pilot", "shift", "dock_probe", "confirmation"):
            if name == "confirmation":
                confirmation.main()
            else:
                release_trials.main(name != "pilot", name == "dock_probe")
            a, b = (read(p / (name + ".json")) for p in (original, release_trials.OUT))
            for key in a if name == "confirmation" else ["runs"]:

                def rows(obj, name=name, key=key):
                    items = obj[key]["runs"] if name == "confirmation" else obj[key]
                    return {(x["case"], x["seed"]): x for x in items}

                source, repeat = rows(a), rows(b)
                assert source.keys() == repeat.keys()
                for index, row in source.items():
                    other = repeat[index]
                    for field in ("config", "series", "states", "orders_hash"):
                        assert row.get(field) == other.get(field), (key, index, field)
                    assert stable(row["metrics"]) == stable(other["metrics"]), (
                        name,
                        key,
                        index,
                    )
                if name == "confirmation":
                    for variant in ("result", "sensitivity"):
                        for side in ("manual", "selected"):
                            for field in (
                                "eligible",
                                "components",
                                "violations",
                                "score",
                            ):
                                assert (
                                    a[key][variant][side][field]
                                    == b[key][variant][side][field]
                                ), (key, variant, side, field)
            print("Verified", name, flush=True)


if __name__ == "__main__":
    verify()
