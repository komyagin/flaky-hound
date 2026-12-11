"""Rendering: machine-readable JSON for tooling, Markdown for humans and PR comments."""

from __future__ import annotations

import json
from collections import Counter

from .model import Verdict

_COLUMNS = (
    ("test", "test_id"),
    ("verdict", "label"),
    ("confidence", "confidence"),
    ("runs", "runs"),
    ("fails", "failures"),
    ("flake", "flake_rate"),
    ("switches", "switches"),
    ("why", "evidence"),
)


def to_json(verdicts: list[Verdict], builds: int) -> str:
    payload = {
        "builds": builds,
        "summary": dict(Counter(v.label for v in verdicts)),
        "tests": [
            {
                "test": v.test_id,
                "verdict": v.label,
                "confidence": v.confidence,
                "runs": v.runs,
                "failures": v.failures,
                "flakeRate": v.flake_rate,
                "switches": v.switches,
                "longestPassStreak": v.longest_pass_streak,
                "meanDurationS": v.mean_duration_s,
                "durationDrift": v.duration_drift,
                "evidence": v.evidence,
            }
            for v in verdicts
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def to_markdown(verdicts: list[Verdict], builds: int, only_problems: bool = True) -> str:
    counts = Counter(v.label for v in verdicts)
    shown = [v for v in verdicts if v.label != "stable"] if only_problems else verdicts

    lines = [
        f"## Flaky hound — {builds} build(s), {len(verdicts)} test(s)",
        "",
        " · ".join(f"{label}: {counts[label]}" for label in sorted(counts)) or "nothing observed",
        "",
    ]
    if not shown:
        lines.append("Nothing flaky, broken, regressed or degraded. 👍")
        return "\n".join(lines) + "\n"

    lines.append("| " + " | ".join(name for name, _ in _COLUMNS) + " |")
    lines.append("|" + "|".join("---" for _ in _COLUMNS) + "|")
    for v in shown:
        cells = [str(getattr(v, attr)) for _, attr in _COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
