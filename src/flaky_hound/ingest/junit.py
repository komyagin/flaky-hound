"""JUnit XML — the lingua franca of JVM test runners (surefire, pytest --junitxml, ...).

One file, or one directory of files, is one build.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from ..model import Build, Outcome, Result

_OUTCOMES = {
    "failure": Outcome.FAILED,
    "error": Outcome.BROKEN,
    "skipped": Outcome.SKIPPED,
}


def is_junit_file(path: Path) -> bool:
    return path.suffix == ".xml"


def _outcome(case: ET.Element) -> Outcome:
    status = case.get("status", "").lower()
    if status in _OUTCOMES:
        return _OUTCOMES[status]
    for tag, outcome in _OUTCOMES.items():
        if case.find(tag) is not None:
            return outcome
    return Outcome.PASSED


def _duration(case: ET.Element) -> float | None:
    raw = case.get("time")
    try:
        return float(raw) if raw is not None else None
    except ValueError:
        return None


def _cases(root: ET.Element):
    """Every <testcase> anywhere in the document, whether or not it is wrapped."""
    yield from root.iter("testcase")


def junit_build(index: int, source: Path) -> Build:
    """Parse one JUnit XML file, or every XML file in a directory, as one build."""
    files = sorted(source.glob("*.xml")) if source.is_dir() else [source]
    if source.is_dir():
        files = [f for f in files if is_junit_file(f)]
    if not files:
        raise ValueError(f"no JUnit XML found in {source}")

    results: dict[str, Result] = {}
    for file in files:
        # Reports are our own CI output, not untrusted input.
        root = ET.parse(file).getroot()
        for case in _cases(root):
            classname = case.get("classname") or file.stem
            name = case.get("name") or "<unnamed>"
            test_id = f"{classname}.{name}"
            results[test_id] = Result(test_id, _outcome(case), _duration(case))

    return Build(index=index, label=source.name, results=results)
