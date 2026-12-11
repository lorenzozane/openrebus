"""Evaluate off-the-shelf model responses given in the standard response format.

Each (setting, solver) pair is a run, evaluated and summarized separately.
Repeated responses to the same rebus (``response_index``) are pooled in the
run's aggregates.
"""

from __future__ import annotations

import argparse
from typing import Any

from ..utils.cli import add_ids_argument, build_parser, make_evaluator
from ..utils.dataset import load_expected_ids, load_references
from ..utils.pipeline import evaluate_model_responses
from ..utils.responses import load_responses


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = build_parser(__doc__, "off_the_shelf_models")
    add_ids_argument(parser)
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> list[dict[str, Any]]:
    return evaluate_model_responses(
        load_responses(args.inputs),
        references=load_references(args.reference_csv),
        evaluator=make_evaluator(args),
        output_dir=args.output_dir,
        source="off_the_shelf_models",
        expected_ids=load_expected_ids(args.ids_csv),
    )


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
