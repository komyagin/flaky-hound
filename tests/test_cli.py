import json

import pytest
from helpers import write_allure, write_junit

from flaky_hound.cli import main

# One test that passes, fails, passes, fails: the classic flake. A single failure
# would not do — one blip is a broken build, not a flaky test.
FLAKY = ["passed", "failure", "passed", "failure"]


def junit_builds(tmp_path, statuses=FLAKY):
    for index, status in enumerate(statuses, start=1):
        write_junit(
            tmp_path / f"build-{index}",
            [("com.example.LoginTest", "opens", status)],
            durations=[1.0],
        )
    return [str(tmp_path / f"build-{i}") for i in range(1, len(statuses) + 1)]


def test_junit_command_reports_a_verdict(capsys, tmp_path):
    builds = junit_builds(tmp_path)
    assert main(["junit", *builds, "--min-samples", "4"]) == 0

    out = capsys.readouterr().out
    assert "Flaky hound" in out
    assert "com.example.LoginTest.opens" in out


def test_json_format_is_machine_readable(capsys, tmp_path):
    builds = junit_builds(tmp_path)
    main(["junit", *builds, "--format", "json", "--min-samples", "4"])

    payload = json.loads(capsys.readouterr().out)
    assert payload["builds"] == 4
    assert payload["tests"][0]["test"] == "com.example.LoginTest.opens"
    assert payload["tests"][0]["verdict"] == "flaky"


def test_output_can_be_written_to_a_file(tmp_path):
    builds = junit_builds(tmp_path)
    target = tmp_path / "report.md"

    assert main(["junit", *builds, "--output", str(target), "--min-samples", "4"]) == 0
    assert "Flaky hound" in target.read_text(encoding="utf-8")


def test_stable_tests_are_hidden_unless_asked(capsys, tmp_path):
    build = tmp_path / "build"
    write_junit(build, [("com.example.Green", "passes", "passed")])

    main(["junit", str(build), "--min-samples", "1"])
    assert "Nothing flaky" in capsys.readouterr().out

    main(["junit", str(build), "--min-samples", "1", "--all"])
    assert "com.example.Green.passes" in capsys.readouterr().out


def test_fail_on_makes_a_matching_verdict_exit_nonzero(tmp_path):
    builds = junit_builds(tmp_path)
    assert main(["junit", *builds, "--min-samples", "4", "--fail-on", "flaky"]) == 1
    assert main(["junit", *builds, "--min-samples", "4", "--fail-on", "broken"]) == 0


def test_thresholds_can_be_loosened_from_the_command_line(capsys, tmp_path):
    """One failure is a blip by default; --min-failures 1 says 'show me blips too'."""
    builds = junit_builds(tmp_path, ["passed", "failure", "passed"])

    main(["junit", *builds, "--min-samples", "3"])
    assert "Nothing flaky" in capsys.readouterr().out

    main(["junit", *builds, "--min-samples", "3", "--min-failures", "1"])
    assert "com.example.LoginTest.opens" in capsys.readouterr().out


def test_allure_command_works_the_same_way(capsys, tmp_path):
    for index, status in enumerate(["passed", "failed", "passed", "failed"], start=1):
        write_allure(tmp_path / f"run-{index}", [("com.example.LoginTest#opens", status)])

    builds = [str(tmp_path / f"run-{i}") for i in (1, 2, 3, 4)]
    assert main(["allure", *builds, "--min-samples", "4"]) == 0
    assert "com.example.LoginTest#opens" in capsys.readouterr().out


def test_a_missing_path_is_a_clean_error_not_a_traceback(capsys):
    assert main(["junit", "/definitely/not/here"]) == 2
    assert "no such file or directory" in capsys.readouterr().err


def test_a_source_is_required():
    with pytest.raises(SystemExit):
        main([])
