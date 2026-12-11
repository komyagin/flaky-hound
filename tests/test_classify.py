from helpers import builds_from, history

from flaky_hound.classify import Thresholds, analyze, classify
from flaky_hound.model import Outcome

T = Thresholds(min_samples=4)


def label(pattern, durations=None, thresholds=T):
    return classify("Suite#test", history(pattern, durations), thresholds).label


def test_a_test_that_never_passed_is_broken():
    assert label("FFFFF") == "broken"
    assert label("EEFEF") == "broken"


def test_passing_then_failing_from_some_point_on_is_a_regression():
    assert label("PPFFFF") == "regressed"
    assert label("FPFFF") == "regressed"


def test_alternating_pass_and_fail_is_flaky():
    assert label("PFPFPF") == "flaky"
    assert label("PPFFPP") == "flaky"


def test_a_single_failure_in_an_otherwise_green_history_is_not_flaky():
    # One failure is a broken build, not a flaky test. Calling it flaky is how
    # real breakages get retried into silence.
    assert label("PPPPF") == "stable"


def test_flakiness_needs_the_failure_to_come_back():
    assert label("PPPFP") == "stable"
    assert label("PPPFPPF") == "flaky"


def test_too_few_observations_is_unknown_rather_than_a_guess():
    assert label("PF") == "unknown"
    assert label("PPP") == "unknown"


def test_a_test_that_only_got_slower_is_degraded():
    slow = [1.0, 1.1, 4.0, 4.2]
    assert label("PPPP", slow) == "degraded"


def test_fast_tests_are_not_judged_on_duration():
    # 50ms -> 120ms is real noise, not a regression worth a ticket.
    assert label("PPPP", [0.05, 0.06, 0.12, 0.13]) == "stable"


def test_skips_are_not_evidence_about_the_test():
    assert label("PPSSPP") == "stable"
    assert label("SSSS") == "unknown"


def test_an_error_counts_as_a_failure_not_as_a_pass():
    assert label("PPEPEF") == "flaky"


def test_verdicts_carry_the_numbers_they_came_from():
    verdict = classify("Suite#test", history("PFPFPF"), T)
    assert verdict.runs == 6
    assert verdict.failures == 3
    assert verdict.switches == 5
    assert verdict.flake_rate == 1.0
    assert "switch" in verdict.evidence


def test_a_flake_that_fails_most_runs_is_flagged_as_suspicious():
    verdict = classify("Suite#test", history("PFFPFP"), T)
    assert verdict.label == "flaky"
    assert "real break is likely" in verdict.evidence


def test_confidence_grows_with_the_sample():
    assert classify("Suite#test", history("PPFF"), T).confidence == "low"
    assert classify("Suite#test", history("PPPPPPPP"), T).confidence == "medium"
    assert classify("Suite#test", history("P" * 16), T).confidence == "high"


def test_longest_pass_streak_is_reported():
    assert classify("Suite#test", history("PPPPPFFPP"), T).longest_pass_streak == 5


def test_analyze_sorts_the_actionable_tests_first():
    builds = builds_from(
        {
            "com.example.Flaky#maybe": "PFPFPF",
            "com.example.Broken#never": "FFFFFF",
            "com.example.Steady#green": "PPPPPP",
            "com.example.Regressed#since": "PPPFFF",
        }
    )
    order = [v.label for v in analyze(builds, T)]
    assert order == ["flaky", "broken", "regressed", "stable"]


def test_analyze_groups_results_by_test_across_builds():
    builds = builds_from({"a": "PPP", "b": "FFF"})
    verdicts = {v.test_id: v.label for v in analyze(builds, Thresholds(min_samples=3))}
    assert verdicts == {"a": "stable", "b": "broken"}


def test_thresholds_are_just_numbers():
    lenient = Thresholds(min_samples=2, min_switches=1, min_failures=1)
    assert label("PF", thresholds=lenient) == "flaky"
    assert label("PF", thresholds=T) == "unknown"


def test_classification_is_deterministic():
    results = history("PFFPFP")
    first = classify("Suite#test", results, T)
    assert classify("Suite#test", results, T) == first
    assert first.label in {"flaky", "stable"}


def test_outcome_semantics_are_used_consistently():
    assert Outcome.SKIPPED.counts_as_run is False
    assert Outcome.BROKEN.counts_as_failure is True
