"""The eval set: labelled histories the classifier is measured against.

This is the part that tells you whether a rule change helped. Every case is a
history a human has decided the label of, plus the reason. `flaky-hound eval`
runs the classifier with the shipped defaults over all of them and reports
accuracy — so a threshold tweak that fixes one suite and breaks three others
shows up as a red build instead of a surprise.

Cases live in `eval/cases/*.json`, grouped by expected label. A case is:

    {"id": "flaky-alternating", "outcomes": "PFPFPF", "why": "..."}

`outcomes` is one letter per build, oldest first: P passed, F failed,
E broken (the harness blew up), S skipped. Optional `durations` is a list of
seconds, same length. `thresholds` may override the defaults for one case only —
used sparingly, and never to paper over a rule that is simply wrong.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .classify import Thresholds, classify
from .model import Outcome, Result

_LETTERS = {"P": Outcome.PASSED, "F": Outcome.FAILED, "E": Outcome.BROKEN, "S": Outcome.SKIPPED}


@dataclass(frozen=True)
class Case:
    id: str
    expected: str
    results: list[Result]
    why: str = ""
    thresholds: Thresholds = Thresholds()


@dataclass(frozen=True)
class EvalResult:
    id: str
    expected: str
    actual: str
    evidence: str

    @property
    def passed(self) -> bool:
        return self.expected == self.actual


def parse_case(raw: dict) -> Case:
    outcomes = raw["outcomes"]
    if isinstance(outcomes, list):
        outcomes = "".join(
            {"passed": "P", "failed": "F", "broken": "E", "skipped": "S"}[o] for o in outcomes
        )
    letters = [ch.upper() for ch in outcomes if not ch.isspace()]
    unknown = set(letters) - set(_LETTERS)
    if unknown:
        raise ValueError(f"{raw.get('id', '?')}: unknown outcome(s) {''.join(sorted(unknown))}")

    durations = raw.get("durations")
    if durations and len(durations) != len(letters):
        raise ValueError(
            f"{raw.get('id', '?')}: {len(durations)} durations for {len(letters)} builds"
        )

    results = [
        Result(raw["id"], _LETTERS[ch], durations[index] if durations else None)
        for index, ch in enumerate(letters)
    ]
    thresholds = Thresholds(**raw["thresholds"]) if "thresholds" in raw else Thresholds()
    return Case(
        id=raw["id"],
        expected=raw["expected"],
        results=results,
        why=raw.get("why", ""),
        thresholds=thresholds,
    )


def load_cases(source: Path) -> list[Case]:
    """Load every case from a JSON file, or from every JSON file under a directory."""
    files = sorted(source.rglob("*.json")) if source.is_dir() else [source]
    if not files:
        raise ValueError(f"no eval cases in {source}")

    cases: list[Case] = []
    for file in files:
        payload = json.loads(file.read_text(encoding="utf-8"))
        raws = payload if isinstance(payload, list) else [payload]
        cases.extend(parse_case(raw) for raw in raws)
    if not cases:
        raise ValueError(f"no eval cases in {source}")
    return cases


def run_eval(cases: list[Case]) -> list[EvalResult]:
    results = []
    for case in cases:
        verdict = classify(case.id, case.results, case.thresholds)
        results.append(
            EvalResult(
                id=case.id,
                expected=case.expected,
                actual=verdict.label,
                evidence=verdict.evidence,
            )
        )
    return results


def accuracy(results: list[EvalResult]) -> float:
    return sum(1 for r in results if r.passed) / len(results) if results else 0.0


def format_report(results: list[EvalResult], verbose: bool = False) -> str:
    hits = sum(1 for r in results if r.passed)
    lines = [f"eval: {hits}/{len(results)} cases correct ({accuracy(results):.1%})", ""]

    for label in sorted({r.expected for r in results}):
        group = [r for r in results if r.expected == label]
        correct = sum(1 for r in group if r.passed)
        lines.append(f"  {label:<10} {correct}/{len(group)}")

    misses = [r for r in results if not r.passed]
    if misses:
        lines.append("")
        lines.append("misses:")
        for miss in misses:
            lines.append(f"  {miss.id}: expected {miss.expected}, got {miss.actual}")
            lines.append(f"    {miss.evidence}")
    elif verbose:
        lines.append("")
        lines.extend(f"  ok  {r.id} -> {r.actual}" for r in results)

    return "\n".join(lines)
