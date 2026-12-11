"""Data model shared by the readers and the classifier.

A *build* is one run of the suite: a set of test outcomes that belong together.
A *history* is the same test observed across builds, oldest first. Everything
downstream works on those two ideas, which is what lets JUnit XML and Allure
results feed the same classifier.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Outcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    BROKEN = "broken"  # error: the harness itself blew up, not an assertion
    SKIPPED = "skipped"

    @property
    def counts_as_failure(self) -> bool:
        return self in (Outcome.FAILED, Outcome.BROKEN)

    @property
    def counts_as_run(self) -> bool:
        return self in (Outcome.PASSED, Outcome.FAILED, Outcome.BROKEN)


@dataclass(frozen=True)
class Result:
    """One test in one build."""

    test_id: str
    outcome: Outcome
    duration_s: float | None = None


@dataclass
class Build:
    """One run of the suite. `label` is what a human would recognise as the build."""

    index: int
    label: str
    results: dict[str, Result] = field(default_factory=dict)


@dataclass(frozen=True)
class Verdict:
    """What we concluded about one test, and why."""

    test_id: str
    label: str
    confidence: str
    runs: int
    failures: int
    flake_rate: float
    switches: int
    longest_pass_streak: int
    mean_duration_s: float | None
    duration_drift: float | None
    evidence: str
