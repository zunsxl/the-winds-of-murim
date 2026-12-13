#!/usr/bin/env python3
"""Unit tests for tools/perf/run_perf_profile.py (PROC-006)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_perf_profile as rpp


class TestPerfProfile(unittest.TestCase):
    def test_parse_ue_csv_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "Epic_Run.csv"
            csv_path.write_text(
                "FrameTime,GameThreadTime,RenderThreadTime,GPUTime,RHI/DrawCalls\n"
                "10.0,2.5,3.5,9.0,400\n"
                "12.0,3.0,4.0,11.0,480\n"
                "14.0,3.5,4.5,13.0,520\n",
                encoding="utf-8",
            )
            stats = rpp.parse_ue_csv_profile(csv_path)
            self.assertEqual(stats["meanFrameMs"], 12.0)
            self.assertGreaterEqual(stats["p95FrameMs"], 13.5)
            self.assertEqual(stats["meanGameMs"], 3.0)
            self.assertEqual(stats["meanRenderMs"], 4.0)
            self.assertEqual(stats["meanGpuMs"], 11.0)
            self.assertEqual(stats["peakDrawCalls"], 520.0)

    def test_collect_runtime_telemetry_json_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pt15.json").write_text(
                json.dumps(
                    {
                        "id": "PT-15",
                        "tier": "Epic",
                        "metrics": {
                            "p95FrameMs": 14.2,
                            "meanGpuMs": 11.4,
                            "peakDrawCalls": 530,
                            "assetVramMiB": 910.5,
                        },
                    }
                ),
                encoding="utf-8",
            )
            (root / "low.csv").write_text(
                "FrameTime,GPUTime,DrawCalls\n11.0,9.5,310\n13.0,10.5,350\n",
                encoding="utf-8",
            )
            tel = rpp.collect_runtime_telemetry([root])
            self.assertIn("Epic:PT-15", tel)
            self.assertEqual(tel["Epic:PT-15"]["p95FrameMs"], 14.2)
            self.assertIn("csv:low", tel)
            self.assertEqual(tel["csv:low"]["peakDrawCalls"], 350.0)

    def test_compare_summaries_detects_improvement_and_regression(self) -> None:
        before = {
            "git_sha": "aaa",
            "telemetry": {
                "Epic:PT-15": {"p95FrameMs": 15.0, "meanGpuMs": 12.0, "peakDrawCalls": 600.0},
            },
            "tech_debt": {"total_medium": 31},
        }
        after_better = {
            "git_sha": "bbb",
            "telemetry": {
                "Epic:PT-15": {"p95FrameMs": 13.0, "meanGpuMs": 10.5, "peakDrawCalls": 510.0},
            },
            "tech_debt": {"total_medium": 12},
        }
        diff_ok = rpp.compare_summaries(before, after_better)
        self.assertTrue(diff_ok["passed"])
        self.assertEqual(diff_ok["medium_debt_delta"]["delta"], -19)
        self.assertEqual(len(diff_ok["improvements"]), 3)

        after_worse = {
            "git_sha": "ccc",
            "telemetry": {
                "Epic:PT-15": {"p95FrameMs": 16.5, "meanGpuMs": 12.0, "peakDrawCalls": 600.0},
            },
            "tech_debt": {"total_medium": 31},
        }
        diff_bad = rpp.compare_summaries(before, after_worse)
        self.assertFalse(diff_bad["passed"])
        self.assertEqual(len(diff_bad["regressions"]), 1)

    def test_cli_compare_fail_on_regression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            b = Path(tmp) / "before.json"
            a = Path(tmp) / "after.json"
            b.write_text(json.dumps({"telemetry": {"Epic:PT-15": {"p95FrameMs": 12.0}}}), encoding="utf-8")
            a.write_text(json.dumps({"telemetry": {"Epic:PT-15": {"p95FrameMs": 14.5}}}), encoding="utf-8")
            rc = rpp.main(["--compare", str(b), str(a), "--fail-on-regression"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
