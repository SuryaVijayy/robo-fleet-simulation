"""Run one saved experiment or a named set of scenarios without a web server."""

import argparse
from pathlib import Path

from .model import Scenario
from .results import Batch, batch, run, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch", action="store_true")
    args = parser.parse_args()
    model, simulate = (Batch, batch) if args.batch else (Scenario, run)
    spec = model.model_validate_json(args.input.read_text(encoding="utf8"))
    save(simulate(spec), args.output)


if __name__ == "__main__":
    main()
