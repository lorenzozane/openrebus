"""Command-line options shared by the evaluators."""

from __future__ import annotations

import argparse
from pathlib import Path

from .dataset import DEFAULT_REFERENCE_CSV, REPO_ROOT
from .metrics import ADDITIONAL_DICTIONARY_PATH, MANUAL_STRIP_PATH, RebusEvaluator

DEFAULT_RESULTS_DIR = REPO_ROOT / "results"


def add_resource_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--reference-csv", type=Path, default=DEFAULT_REFERENCE_CSV,
                        help="Dataset CSV with the gold solutions (default: %(default)s).")
    parser.add_argument("--additional-dictionary", type=Path, default=ADDITIONAL_DICTIONARY_PATH,
                        help="Words added to the Italian spellchecker (default: %(default)s).")
    parser.add_argument("--manual-strip", type=Path, default=MANUAL_STRIP_PATH,
                        help="Strings trimmed from readings before scoring (default: %(default)s).")


def add_ids_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ids-csv", type=Path, nargs="+",
                        help="Split CSV(s) with an 'id' column. When given, each run is evaluated on "
                             "exactly these rebuses: missing responses count as failures, others are excluded.")


def build_parser(description: str, default_output: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("inputs", type=Path, nargs="+",
                        help="Response files (.csv/.json) or directories containing them.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_RESULTS_DIR / default_output,
                        help="Output directory (default: %(default)s).")
    add_resource_arguments(parser)
    return parser


def make_evaluator(args: argparse.Namespace) -> RebusEvaluator:
    return RebusEvaluator(args.additional_dictionary, args.manual_strip)
