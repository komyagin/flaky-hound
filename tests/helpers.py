"""Test helpers: build histories from strings, and real report files on disk."""

from __future__ import annotations

import json
from pathlib import Path

from flaky_hound.model import Build, Outcome, Result

_LETTERS = {"P": Outcome.PASSED, "F": Outcome.FAILED, "E": Outcome.BROKEN, "S": Outcome.SKIPPED}


def history(
    pattern: str,
    durations: list[float] | None = None,
    test_id: str = "Suite#test",
) -> list[Result]:
    """`"PPFFP"` -> the matching list of results for one test."""
    results = []
    for index, letter in enumerate(pattern):
        duration = durations[index] if durations else None
        results.append(Result(test_id, _LETTERS[letter], duration))
    return results


def builds_from(per_test: dict[str, str]) -> list[Build]:
    """`{"login": "PPF", "cart": "PPP"}` -> one Build per build order."""
    length = max(len(pattern) for pattern in per_test.values())
    builds = [Build(index=i + 1, label=f"#{i + 1}", results={}) for i in range(length)]
    for test_id, pattern in per_test.items():
        for index, letter in enumerate(pattern):
            builds[index].results[test_id] = Result(test_id, _LETTERS[letter])
    return builds


def write_junit(directory: Path, cases: list[tuple[str, str, str]], durations=None) -> Path:
    """Write one JUnit XML file; `cases` is [(classname, name, status)]."""
    directory.mkdir(parents=True, exist_ok=True)
    lines = [f'<testsuite name="suite" tests="{len(cases)}">']
    for index, (classname, name, status) in enumerate(cases):
        time = durations[index] if durations else 0.5
        body = "" if status == "passed" else f'<{status} message="boom"/>'
        lines.append(
            f'  <testcase classname="{classname}" name="{name}" time="{time}">{body}</testcase>'
        )
    lines.append("</testsuite>")
    path = directory / "TEST-suite.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_allure(
    directory: Path, cases: list[tuple[str, str]], start_ms: int = 1_700_000_000_000
) -> Path:
    """Write one allure-results directory; `cases` is [(fullName, status)]."""
    directory.mkdir(parents=True, exist_ok=True)
    for index, (full_name, status) in enumerate(cases):
        payload = {
            "fullName": full_name,
            "name": full_name.split("#")[-1],
            "status": status,
            "historyId": f"h{index}",
            "start": start_ms,
            "stop": start_ms + 500,
        }
        (directory / f"{index}-result.json").write_text(json.dumps(payload), encoding="utf-8")
    return directory
