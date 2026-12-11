"""Readers turn a directory of one build's reports into a Build."""

from .allure import allure_build, is_allure_dir
from .junit import is_junit_file, junit_build

__all__ = ["allure_build", "is_allure_dir", "is_junit_file", "junit_build"]
