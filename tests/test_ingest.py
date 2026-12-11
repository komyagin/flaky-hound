from pathlib import Path

import pytest
from helpers import write_allure, write_junit

from flaky_hound.ingest import allure_build, is_allure_dir, junit_build
from flaky_hound.model import Outcome


def test_junit_reads_passes_failures_errors_and_skips(tmp_path: Path):
    file = write_junit(
        tmp_path,
        [
            ("com.example.LoginTest", "opens", "passed"),
            ("com.example.LoginTest", "rejects", "failure"),
            ("com.example.ApiTest", "times out", "error"),
            ("com.example.SlowTest", "waits", "skipped"),
        ],
    )
    build = junit_build(1, file)

    outcomes = {name: result.outcome for name, result in build.results.items()}
    assert outcomes == {
        "com.example.LoginTest.opens": Outcome.PASSED,
        "com.example.LoginTest.rejects": Outcome.FAILED,
        "com.example.ApiTest.times out": Outcome.BROKEN,
        "com.example.SlowTest.waits": Outcome.SKIPPED,
    }


def test_junit_keeps_durations(tmp_path: Path):
    file = write_junit(tmp_path, [("A", "a", "passed")], durations=[2.5])
    assert junit_build(1, file).results["A.a"].duration_s == 2.5


def test_a_directory_of_junit_files_is_one_build(tmp_path: Path):
    write_junit(tmp_path / "reports", [("A", "a", "passed")])
    write_junit(tmp_path / "reports" / "extra", [("B", "b", "passed")])
    (tmp_path / "reports" / "notes.txt").write_text("not a report")

    build = junit_build(3, tmp_path / "reports")
    assert build.label == "reports"
    assert len(build.results) == 1  # only *.xml at the top level


def test_junit_rejects_an_empty_directory(tmp_path: Path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError):
        junit_build(1, tmp_path / "empty")


def test_junit_reads_a_testsuites_wrapper(tmp_path: Path):
    (tmp_path / "wrapped.xml").write_text(
        "<testsuites><testsuite name=\"s\"><testcase classname=\"A\" name=\"a\" "
        "time=\"0.1\"/></testsuite></testsuites>"
    )
    assert junit_build(1, tmp_path / "wrapped.xml").results["A.a"].outcome is Outcome.PASSED


def test_allure_reads_a_results_directory(tmp_path: Path):
    write_allure(
        tmp_path / "allure-results",
        [("com.example.LoginTest#opens", "passed"), ("com.example.ApiTest#boom", "broken")],
    )
    build = allure_build(2, tmp_path / "allure-results")

    assert build.label == "allure-results"
    assert build.results["com.example.LoginTest#opens"].outcome is Outcome.PASSED
    assert build.results["com.example.ApiTest#boom"].outcome is Outcome.BROKEN
    assert build.results["com.example.LoginTest#opens"].duration_s == 0.5


def test_is_allure_dir_only_matches_real_results(tmp_path: Path):
    write_allure(tmp_path / "real", [("A#a", "passed")])
    (tmp_path / "fake").mkdir()

    assert is_allure_dir(tmp_path / "real") is True
    assert is_allure_dir(tmp_path / "fake") is False
    assert is_allure_dir(tmp_path / "missing") is False


def test_allure_rejects_a_directory_without_results(tmp_path: Path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError):
        allure_build(1, tmp_path / "empty")
