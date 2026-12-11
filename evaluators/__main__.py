"""Run any combination of the evaluators in one command.

Example::

    python -m evaluators --off-the-shelf inputs/off_the_shelf --finetuned inputs/finetuned \
        --human inputs/human.csv --train-csv data/rebuses_train_data.csv

Each suite writes to ``<output-dir>/<suite>``. Options of a single evaluator
that are not exposed here are available by running it directly, e.g.
``python -m evaluators.human_bench --help``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .finetuned_models import evaluate as finetuned
from .human_bench import evaluate as human
from .off_the_shelf_models import evaluate as off_the_shelf
from .utils.cli import DEFAULT_RESULTS_DIR, add_ids_argument, add_resource_arguments

SUITES = (
    ("off_the_shelf", "off_the_shelf_models", off_the_shelf),
    ("finetuned", "finetuned_models", finetuned),
    ("human", "human_bench", human),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--off-the-shelf", type=Path, nargs="+", metavar="PATH",
                        help="Off-the-shelf model response files or directories.")
    parser.add_argument("--finetuned", type=Path, nargs="+", metavar="PATH",
                        help="Fine-tuned model response files or directories.")
    parser.add_argument("--human", type=Path, nargs="+", metavar="PATH",
                        help="Human answer files or directories.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_RESULTS_DIR,
                        help="Root output directory (default: %(default)s).")
    add_resource_arguments(parser)
    add_ids_argument(parser)
    parser.add_argument("--train-csv", type=Path,
                        help="Training split CSV, for the fine-tuned seen_in_training breakdowns.")
    args = parser.parse_args(argv)
    if not any(getattr(args, name) for name, _, _ in SUITES):
        parser.error("give at least one of --off-the-shelf, --finetuned, --human")
    return args


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    shared = {"reference_csv": args.reference_csv, "additional_dictionary": args.additional_dictionary,
              "manual_strip": args.manual_strip}
    options = {
        "off_the_shelf": {"ids_csv": args.ids_csv},
        "finetuned": {"ids_csv": args.ids_csv, "train_csv": args.train_csv},
        "human": {"responses_per_rebus": None, "rebuses_per_solver": None,
                  "rebuses_per_solver_and_difficulty": None},
    }
    for name, directory, module in SUITES:
        inputs = getattr(args, name)
        if not inputs:
            continue
        print(f"== {directory}")
        module.run(argparse.Namespace(inputs=inputs, output_dir=args.output_dir / directory,
                                      **shared, **options[name]))


if __name__ == "__main__":
    main()
