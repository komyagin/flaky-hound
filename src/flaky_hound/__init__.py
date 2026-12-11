"""flaky-hound: tell flaky tests from broken ones, from a history of reports."""

from .classify import Thresholds, analyze, classify
from .model import Build, Outcome, Result, Verdict

__all__ = ["Build", "Outcome", "Result", "Thresholds", "Verdict", "analyze", "classify"]
__version__ = "0.1.0"
