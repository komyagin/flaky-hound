"""The eval set is a test like any other: if a rule change breaks a labelled
case, the build goes red and the failure message says which case and why.
"""

from pathlib import Path

from flaky_hound.classify import LABELS
from flaky_hound.eval import accuracy, load_cases, run_eval

CASES = Path(__file__).resolve().parent.parent / "eval" / "cases"


def test_every_case_is_classified_the_way_a_human_labelled_it():
    results = run_eval(load_cases(CASES))
    misses = [
        f"{r.id}: expected {r.expected}, got {r.actual} — {r.evidence}"
        for r in results
        if not r.passed
    ]
    assert not misses, f"{len(misses)} case(s) wrong:\n" + "\n".join(misses)


def test_the_eval_set_covers_every_label():
    """An eval set that only covers the easy labels measures nothing."""
    covered = {case.expected for case in load_cases(CASES)}
    assert covered == set(LABELS), f"missing {set(LABELS) - covered}"


def test_the_eval_set_is_big_enough_to_be_a_regression_guard():
    assert len(load_cases(CASES)) >= 25


def test_accuracy_is_reported_as_a_fraction():
    results = run_eval(load_cases(CASES))
    assert accuracy(results) == 1.0
