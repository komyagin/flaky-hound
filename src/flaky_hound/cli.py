"""`flaky-hound` command line.

    flaky-hound junit  build-1.xml build-2.xml ...      # oldest first
    flaky-hound allure results-1 results-2 ...          # oldest first
    flaky-hound eval [eval/cases]                       # score the classifier

Both report subcommands accept a directory or a file (JUnit) and a directory
(Allure). The order of arguments is the order of builds: the tool has no way to
know which run came first otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .classify import LABELS, Thresholds, analyze
from .eval import accuracy, format_report, load_cases, run_eval
from .ingest import allure_build, junit_build
from .model import Build
from .report import to_json, to_markdown


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flaky-hound",
        description="Classify test histories: flaky, broken, regressed, degraded.",
    )
    sub = parser.add_subparsers(dest="source", required=True)

    for name, help_text in (
        ("junit", "read JUnit XML files or directories (one per build)"),
        ("allure", "read allure-results directories (one per build)"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("builds", nargs="+", type=Path, help="build reports, oldest first")
        p.add_argument("--format", choices=("markdown", "json"), default="markdown")
        p.add_argument("--output", type=Path, help="write here instead of stdout")
        p.add_argument("--all", action="store_true", help="also list stable tests")
        p.add_argument("--min-samples", type=int, default=5)
        p.add_argument("--min-switches", type=int, default=2)
        p.add_argument("--min-failures", type=int, default=2)
        p.add_argument("--regression-window", type=int, default=3)
        p.add_argument("--drift-ratio", type=float, default=0.5)
        p.add_argument(
            "--fail-on",
            default="",
            help=f"exit 1 if any verdict matches, comma separated: {','.join(LABELS)}",
        )

    ev = sub.add_parser(
        "eval",
        help="score the classifier against the labelled eval set",
    )
    ev.add_argument(
        "cases",
        nargs="?",
        type=Path,
        default=Path("eval/cases"),
        help="case file or directory of case files (default: eval/cases)",
    )
    ev.add_argument("--min-accuracy", type=float, default=1.0, help="exit 1 below this fraction")
    ev.add_argument("--verbose", action="store_true", help="list every case, not just the misses")
    return parser


def _read(source: str, paths: list[Path]) -> list[Build]:
    builds: list[Build] = []
    for index, path in enumerate(paths, start=1):
        if not path.exists():
            raise FileNotFoundError(f"no such file or directory: {path}")
        builds.append(junit_build(index, path) if source == "junit" else allure_build(index, path))
    return builds


def _eval(args) -> int:
    try:
        cases = load_cases(args.cases)
    except (FileNotFoundError, ValueError) as error:
        print(f"flaky-hound: {error}", file=sys.stderr)
        return 2

    results = run_eval(cases)
    print(format_report(results, verbose=args.verbose))
    score = accuracy(results)
    if score < args.min_accuracy:
        print(f"flaky-hound: accuracy {score:.1%} is below the required {args.min_accuracy:.0%}",
              file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.source == "eval":
        return _eval(args)

    thresholds = Thresholds(
        min_samples=args.min_samples,
        min_switches=args.min_switches,
        min_failures=args.min_failures,
        regression_window=args.regression_window,
        drift_ratio=args.drift_ratio,
    )

    try:
        builds = _read(args.source, args.builds)
    except (FileNotFoundError, ValueError) as error:
        print(f"flaky-hound: {error}", file=sys.stderr)
        return 2

    verdicts = analyze(builds, thresholds)
    text = to_json(verdicts, len(builds)) if args.format == "json" else to_markdown(
        verdicts, len(builds), only_problems=not args.all
    )

    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)

    wanted = {label.strip() for label in args.fail_on.split(",") if label.strip()}
    return 1 if wanted & {v.label for v in verdicts} else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
