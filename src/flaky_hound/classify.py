"""Deterministic classification of test histories.

No model, no randomness: the same history always produces the same verdict. That
is deliberate. A classifier you can argue with is what makes an agent layer on
top of it useful — the agent explains and gathers evidence, it does not decide
whether a test is flaky.

Labels, checked in this order:

`broken`    never passed in any observed build
`regressed` was passing, then failed every build since some point
`flaky`     passes and fails alternately — at least `min_switches` transitions and
            `min_failures` failures, so a single blip stays `stable`
`degraded`  passes, but got materially slower
`stable`    passes, nothing notable
`unknown`   too few observations to say anything

Every verdict carries the numbers it came from, so a human — or a later agent —
can disagree with a reason rather than a vibe.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import Build, Outcome, Result, Verdict

LABELS = ("broken", "regressed", "flaky", "degraded", "stable", "unknown")


@dataclass(frozen=True)
class Thresholds:
    """Knobs for the rules. Defaults are conservative on purpose: silence beats noise.

    `min_failures` is the subtle one. A single failure sitting between passes is
    already two state switches, so counting switches alone would call every
    one-off blip a flake — and in a 500-test suite that is hundreds of tickets
    about nothing. Requiring the failure to repeat is what keeps the report worth
    reading.
    """

    min_samples: int = 5
    min_switches: int = 2
    min_failures: int = 2
    regression_window: int = 3
    drift_ratio: float = 0.5
    min_duration_s: float = 1.0
    suspicious_flake_rate: float = 0.6


def histories(builds: list[Build]) -> dict[str, list[Result]]:
    """Group results per test, oldest build first."""
    ordered: dict[str, list[Result]] = {}
    for build in sorted(builds, key=lambda b: b.index):
        for test_id, result in build.results.items():
            ordered.setdefault(test_id, []).append(result)
    return ordered


def _states(outcomes: list[Outcome]) -> list[bool]:
    """True where the test failed, skips dropped — they say nothing about the test."""
    return [o.counts_as_failure for o in outcomes if o.counts_as_run]


def _switches(outcomes: list[Outcome]) -> int:
    states = _states(outcomes)
    return sum(1 for a, b in zip(states, states[1:], strict=False) if a != b)


def _longest_pass_streak(outcomes: list[Outcome]) -> int:
    best = current = 0
    for outcome in outcomes:
        current = current + 1 if outcome is Outcome.PASSED else 0
        best = max(best, current)
    return best


def _duration_stats(results: list[Result]) -> tuple[float | None, float | None]:
    """Mean duration, and how much the recent half drifted from the earlier half."""
    durations = [r.duration_s for r in results if r.duration_s is not None]
    if not durations:
        return None, None
    mean = sum(durations) / len(durations)
    if len(durations) < 4:
        return round(mean, 3), None
    half = len(durations) // 2
    first = sum(durations[:half]) / half
    second = sum(durations[half:]) / (len(durations) - half)
    drift = None if first <= 0 else round(second / first - 1, 3)
    return round(mean, 3), drift


def classify(test_id: str, results: list[Result], t: Thresholds = Thresholds()) -> Verdict:
    outcomes = [r.outcome for r in results]
    runs = [o for o in outcomes if o.counts_as_run]
    passes = sum(1 for o in runs if o is Outcome.PASSED)
    failures = sum(1 for o in runs if o.counts_as_failure)
    switches = _switches(outcomes)
    flake_rate = round(switches / (len(runs) - 1), 3) if len(runs) > 1 else 0.0
    mean_duration, drift = _duration_stats(results)

    label, evidence = _decide(
        outcomes, passes, failures, switches, flake_rate, mean_duration, drift, t
    )
    return Verdict(
        test_id=test_id,
        label=label,
        confidence=_confidence(len(runs), switches, flake_rate, t),
        runs=len(runs),
        failures=failures,
        flake_rate=flake_rate,
        switches=switches,
        longest_pass_streak=_longest_pass_streak(outcomes),
        mean_duration_s=mean_duration,
        duration_drift=drift,
        evidence=evidence,
    )


def _decide(
    outcomes: list[Outcome],
    passes: int,
    failures: int,
    switches: int,
    flake_rate: float,
    mean_duration: float | None,
    drift: float | None,
    t: Thresholds,
) -> tuple[str, str]:
    runs = sum(1 for o in outcomes if o.counts_as_run)

    if runs < t.min_samples:
        return "unknown", f"only {runs} observed run(s); need {t.min_samples} to judge"

    if failures and passes == 0:
        return "broken", f"failed {failures}/{runs} runs and never passed"

    window = outcomes[-t.regression_window :]
    if all(o.counts_as_failure for o in window) and any(o is Outcome.PASSED for o in outcomes):
        return "regressed", (
            f"passing before the last {len(window)} runs, failing every run since"
        )

    if switches >= t.min_switches and passes and failures >= t.min_failures:
        suspect = (
            " — fails more often than it passes, a real break is likely"
            if flake_rate > t.suspicious_flake_rate
            else ""
        )
        why = f"{switches} pass/fail switch(es) over {runs} runs, flake rate {flake_rate}"
        return "flaky", why + suspect

    if (
        drift is not None
        and mean_duration is not None
        and drift >= t.drift_ratio
        and mean_duration >= t.min_duration_s
    ):
        return "degraded", (
            f"duration drifted {drift:+.0%} against its own history ({mean_duration}s mean)"
        )

    if failures:
        return "stable", (
            f"{passes}/{runs} runs passed; {failures} isolated failure(s), too few to "
            "call a pattern (raise min_failures down or watch the next builds)"
        )
    return "stable", f"{passes}/{runs} runs passed, no pattern of concern"


def _confidence(runs: int, switches: int, flake_rate: float, t: Thresholds) -> str:
    """How well the sample supports the verdict, independent of what it says."""
    if runs < 2 * t.min_samples:
        return "low"
    if switches and flake_rate > t.suspicious_flake_rate:
        return "low"
    return "high" if runs >= 4 * t.min_samples else "medium"


def analyze(builds: list[Build], t: Thresholds = Thresholds()) -> list[Verdict]:
    """Classify every test seen in `builds`, most actionable first."""
    verdicts = [classify(test_id, results, t) for test_id, results in histories(builds).items()]
    severity = {"flaky": 0, "broken": 1, "regressed": 2, "degraded": 3, "unknown": 4, "stable": 5}
    return sorted(verdicts, key=lambda v: (severity[v.label], -v.switches, v.test_id))
