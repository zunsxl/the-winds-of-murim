"""Hardened packaged playtest and deterministic capture sweep pipeline for The Winds of Murim."""

from __future__ import annotations

HARDENED_SCHEMA_VERSION = 1
DEFAULT_BASELINES_REL = "tests/playtest/baselines/v0.3.0-hardened"
DEFAULT_OUT_REL = "Saved/PlaytestHardened"
DEFAULT_REPORT_REL = "Saved/PlaytestHardened/report.json"

__all__ = [
    "DEFAULT_BASELINES_REL",
    "DEFAULT_OUT_REL",
    "DEFAULT_REPORT_REL",
    "HARDENED_SCHEMA_VERSION",
]
