"""Run a physical layout or a named batch without a web server."""

import argparse
from pathlib import Path

from ..operations.results import batch, save
from .layout import Layout
from .results import PhysicalBatch, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch", action="store_true")
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args()
    raw = args.input.read_text(encoding="utf8")
    result = (
        batch(PhysicalBatch.model_validate_json(raw), runner=run)
        if args.batch
        else run(
            Layout.model_validate_json(raw),
            check_clearance=True,
            diagnostics=args.diagnostics,
        )
    )
    save(result, args.output)


if __name__ == "__main__":
    main()
