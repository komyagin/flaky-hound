"""Allure results — one `allure-results` directory is one build.

This reads the raw `*-result.json` files, not the generated HTML report, so it
works straight out of `target/allure-results` before anything is published.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..model import Build, Outcome, Result

_OUTCOMES = {
    "passed": Outcome.PASSED,
    "failed": Outcome.FAILED,
    "broken": Outcome.BROKEN,
    "skipped": Outcome.SKIPPED,
}


def is_allure_dir(path: Path) -> bool:
    return path.is_dir() and any(path.glob("*-result.json"))


def _result_files(source: Path) -> list[Path]:
    files = sorted(source.glob("*-result.json"))
    if not files:
        raise ValueError(f"no Allure results (*-result.json) in {source}")
    return files


def _duration(data: dict) -> float | None:
    stop, start = data.get("stop"), data.get("start")
    if isinstance(stop, int) and isinstance(start, int) and stop >= start:
        return round((stop - start) / 1000, 3)
    return None


def allure_build(index: int, source: Path) -> Build:
    results: dict[str, Result] = {}
    for file in _result_files(source):
        data = json.loads(file.read_text(encoding="utf-8"))
        test_id = data.get("fullName") or data.get("name") or file.stem
        outcome = _OUTCOMES.get(str(data.get("status", "")).lower(), Outcome.BROKEN)
        results[test_id] = Result(test_id, outcome, _duration(data))

    return Build(index=index, label=source.name, results=results)
