#!/usr/bin/env python3
"""Focused coverage tests for tools/perf/run_perf_profile.py (PROC-006)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_PERF = Path(__file__).resolve().parent
if str(TOOLS_PERF) not in sys.path:
    sys.path.insert(0, str(TOOLS_PERF))

import run_perf_profile as rpp  # noqa: E402


class TestPerfProfileHelpers(unittest.TestCase):
    def test_git_head_sha_success_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(rpp.subprocess, "check_output", return_value="deadbeef1234\n"):
                self.assertEqual(rpp._git_head_sha(root), "deadbeef1234")
            with mock.patch.object(rpp.subprocess, "check_output", side_effect=OSError("no git")):
                self.assertEqual(rpp._git_head_sha(root), "unknown")

    def test_resolve_version_variants(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(rpp._resolve_version(root, "0.3.0"), "v0.3.0")
            self.assertEqual(rpp._resolve_version(root, "v0.3.1"), "v0.3.1")
            self.assertEqual(rpp._resolve_version(root, None), "v0.0.0")

            ver_file = root / "VERSION"
            ver_file.write_text("  \n", encoding="utf-8")
            self.assertEqual(rpp._resolve_version(root, None), "v0.0.0")

            ver_file.write_text("0.4.2\n", encoding="utf-8")
            self.assertEqual(rpp._resolve_version(root, None), "v0.4.2")

            ver_file.write_text("v1.2.0\n", encoding="utf-8")
            self.assertEqual(rpp._resolve_version(root, None), "v1.2.0")

    def test_percentile_edges(self) -> None:
        self.assertEqual(rpp._percentile([], 95.0), 0.0)
        self.assertEqual(rpp._percentile([7.1234], 95.0), 7.123)
        self.assertEqual(rpp._percentile([10.0, 20.0, 30.0], 50.0), 20.0)
        self.assertEqual(rpp._percentile([10.0, 20.0, 30.0], 95.0), 29.0)

    def test_parse_ue_csv_profile_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            empty_csv = root / "empty.csv"
            empty_csv.write_text("", encoding="utf-8")
            self.assertEqual(rpp.parse_ue_csv_profile(empty_csv), {})

            noisy_csv = root / "noisy.csv"
            noisy_csv.write_text(
                "FrameTime,GameThreadTime,DrawCalls\n"
                ",bad,-5.0\n"
                "nan,inf,200\n"
                "16.0,4.0,300\n",
                encoding="utf-8",
            )
            stats = rpp.parse_ue_csv_profile(noisy_csv)
            self.assertEqual(stats["meanFrameMs"], 16.0)
            self.assertEqual(stats["p95FrameMs"], 16.0)
            self.assertEqual(stats["meanGameMs"], 4.0)
            self.assertEqual(stats["peakDrawCalls"], 300.0)
            self.assertNotIn("meanGpuMs", stats)

    def test_extract_measure_entry_and_collect_telemetry_resilience(self) -> None:
        self.assertIsNone(rpp._extract_measure_entry({"id": "X", "metrics": {"p95FrameMs": float("nan")}}, "src"))
        flat = rpp._extract_measure_entry(
            {"scalabilityTier": "Low", "testId": "PT-99", "meanGpuMs": 8.5, "assetVramMiB": "bad"},
            "fallback",
        )
        self.assertEqual(flat, ("Low:PT-99", {"meanGpuMs": 8.5}))

        nested = rpp._extract_measure_entry({"metrics": {"tier": "High", "peakDrawCalls": 412}}, "stem")
        self.assertEqual(nested, ("High:stem", {"peakDrawCalls": 412.0}))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "bad.json").write_text("{not-json", encoding="utf-8")
            (root / "list.json").write_text("[1, 2, 3]", encoding="utf-8")
            (root / "nomatch.json").write_text('{"foo": 1}', encoding="utf-8")
            (root / "empty.csv").write_text("", encoding="utf-8")
            (root / "good.json").write_text(json.dumps({"p95FrameMs": 11.2}), encoding="utf-8")

            missing = root / "does_not_exist"
            tel = rpp.collect_runtime_telemetry([missing, root])
            self.assertEqual(tel, {"default:good": {"p95FrameMs": 11.2}})


class TestPerfProfileGatesAndCompare(unittest.TestCase):
    def test_gate_reports_and_advisory_findings(self) -> None:
        self.assertEqual(rpp._gate_reports(["not-a-dict"]), [])
        self.assertEqual(rpp._gate_reports({"reports": [{"gate": "r1"}]}), [{"gate": "r1"}])
        self.assertEqual(rpp._gate_reports({"gate": "solo"}), [{"gate": "solo"}])

        findings = list(
            rpp._advisory_findings(
                {
                    "findings": [
                        "skip-non-dict",
                        {"severity": "MEDIUM", "waived": True, "location": "a.py:1", "check_id": "W1"},
                        {"severity": "HIGH", "waived": False, "location": "b.py:2", "check_id": "H1"},
                        {"severity": "MEDIUM", "waived": False, "location": "", "check_id": ""},
                        {"severity": "low", "waived": False, "location": "c.py:10", "check_id": "L1"},
                    ]
                }
            )
        )
        self.assertEqual(findings, [("unknown", "UNKNOWN"), ("c.py", "L1")])

    def test_collect_gate_tech_debt_missing_invalid_and_full(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            missing = rpp.collect_gate_tech_debt(repo, sys.executable, None, "HEAD", None)
            self.assertFalse(missing["available"])

            qg_dir = repo / "quality-gates"
            qg_dir.mkdir()
            (qg_dir / "run_gates.py").write_text("# stub\n", encoding="utf-8")

            bad_proc = mock.Mock(returncode=2, stdout="not-json", stderr="boom error")
            with mock.patch.object(rpp.subprocess, "run", return_value=bad_proc):
                err_res = rpp.collect_gate_tech_debt(repo, sys.executable, "HEAD~1", "HEAD", "docs/spec.md")
            self.assertFalse(err_res["available"])
            self.assertEqual(err_res["exit_code"], 2)
            self.assertIn("boom error", err_res["error"])

            ok_payload = {
                "reports": [
                    "not-a-dict",
                    {
                        "gate": "security-privacy",
                        "decision": "WARN",
                        "counts": {"MEDIUM": 1, "LOW": 2},
                        "findings": [
                            {"severity": "MEDIUM", "location": "tools/x.py:5", "check_id": "SP-1"},
                            {"severity": "LOW", "location": "tools/x.py:9", "check_id": "SP-2"},
                        ],
                    },
                ]
            }
            ok_proc = mock.Mock(returncode=0, stdout=json.dumps(ok_payload), stderr="")
            with mock.patch.object(rpp.subprocess, "run", return_value=ok_proc) as run_mock:
                res = rpp.collect_gate_tech_debt(repo, sys.executable, "main", "HEAD", "docs/s.md")
            cmd = run_mock.call_args.args[0]
            self.assertIn("--base", cmd)
            self.assertIn("--spec", cmd)
            self.assertTrue(res["available"])
            self.assertEqual(res["total_medium"], 1)
            self.assertEqual(res["total_low"], 2)
            self.assertEqual(res["by_check"], {"SP-1": 1, "SP-2": 1})

    def test_compare_summaries_edge_branches_and_markdown(self) -> None:
        before = {
            "telemetry": {
                "shared": {"p95FrameMs": 10.0, "peakDrawCalls": 0.0, "meanGpuMs": 8.0},
                "disjoint_metrics": {"p95FrameMs": 12.0},
            },
            "tech_debt": {"total_medium": 5},
        }
        after = {
            "telemetry": {
                "shared": {"p95FrameMs": 10.1, "peakDrawCalls": 100.0, "meanGpuMs": 7.5},
                "disjoint_metrics": {"meanGameMs": 4.0},
            },
            "tech_debt": {"total_medium": 5},
        }
        diff = rpp.compare_summaries(before, after)
        self.assertTrue(diff["passed"])
        self.assertNotIn("disjoint_metrics", diff["metric_deltas"])
        self.assertEqual(diff["metric_deltas"]["shared"]["p95FrameMs"]["status"], "NEUTRAL")
        self.assertEqual(diff["metric_deltas"]["shared"]["peakDrawCalls"]["delta_pct"], 0.0)
        self.assertEqual(diff["metric_deltas"]["shared"]["meanGpuMs"]["status"], "IMPROVED")

        empty_md = rpp.render_markdown({"version": "v0.3.0", "git_sha": "abc", "telemetry": {}, "tech_debt": {}})
        self.assertIn("No packaged Playtest Measure JSON", empty_md)

        full_md = rpp.render_markdown(
            {
                "version": "v0.3.0",
                "git_sha": "abc",
                "timestamp_utc": "2026-12-28T00:00:00Z",
                "telemetry": {"Epic:PT-01": {"p95FrameMs": 11.5, "meanGpuMs": 9.1}},
                "tech_debt": {
                    "total_medium": 3,
                    "total_low": 1,
                    "top_files": [{"path": "tools/a.py", "count": 4}],
                },
            }
        )
        self.assertIn("| Epic:PT-01 | 11.5 | 9.1 |", full_md)
        self.assertIn("| `tools/a.py` | 4 |", full_md)


class TestPerfProfileCli(unittest.TestCase):
    def test_cli_compare_pass_and_advisory_regression(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            b = Path(td) / "b.json"
            a = Path(td) / "a.json"
            b.write_text(json.dumps({"telemetry": {"Epic:T": {"p95FrameMs": 10.0}}}), encoding="utf-8")
            a.write_text(json.dumps({"telemetry": {"Epic:T": {"p95FrameMs": 15.0}}}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = rpp.main(["--compare", str(b), str(a)])
            self.assertEqual(rc, 0)
            self.assertFalse(json.loads(out.getvalue())["passed"])

    def test_cli_run_playtest_missing_fail_and_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_repo = Path(td)
            (fake_repo / "VERSION").write_text("0.3.0\n", encoding="utf-8")
            with mock.patch.object(rpp, "REPO_ROOT", fake_repo), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(rpp.main(["--run-playtest", "--skip-gates"]), 2)

            pt_script = fake_repo / "tests" / "playtest" / "run_playtests.py"
            pt_script.parent.mkdir(parents=True)
            pt_script.write_text("# stub\n", encoding="utf-8")

            with (
                mock.patch.object(rpp, "REPO_ROOT", fake_repo),
                mock.patch.object(rpp.subprocess, "run", return_value=mock.Mock(returncode=7)) as sub_mock,
            ):
                rc = rpp.main(["--run-playtest", "--spec", "s.md", "--filter", "PT-15", "--skip-gates"])
            self.assertEqual(rc, 7)
            self.assertIn("--filter", sub_mock.call_args.args[0])

            out_json = fake_repo / "custom" / "summary.json"
            with (
                mock.patch.object(rpp, "REPO_ROOT", fake_repo),
                mock.patch.object(rpp.subprocess, "run", return_value=mock.Mock(returncode=0)),
                mock.patch.object(rpp, "_git_head_sha", return_value="abc123"),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                rc_ok = rpp.main(
                    ["--run-playtest", "--skip-gates", "--output", str(out_json), "--markdown"]
                )
            self.assertEqual(rc_ok, 0)
            self.assertTrue(out_json.is_file())
            self.assertIn("# Performance & Tech-Debt Profile Summary (v0.3.0)", out.getvalue())

    def test_cli_default_output_and_gates_enabled(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_repo = Path(td)
            tel_dir = fake_repo / "extra_tel"
            tel_dir.mkdir()
            (tel_dir / "sample.json").write_text(json.dumps({"p95FrameMs": 12.5}), encoding="utf-8")
            fake_debt = {"available": True, "gates": {}, "total_medium": 4, "total_low": 1, "top_files": []}
            with (
                mock.patch.object(rpp, "REPO_ROOT", fake_repo),
                mock.patch.object(rpp, "_git_head_sha", return_value="fedcba"),
                mock.patch.object(rpp, "collect_gate_tech_debt", return_value=fake_debt),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                rc = rpp.main(["--version", "0.3.9", "--telemetry-dir", str(tel_dir)])
            self.assertEqual(rc, 0)
            self.assertIn("PERF_PROFILE_OK", out.getvalue())
            self.assertIn("buckets=1 medium_debt=4", out.getvalue())
            expected = fake_repo / "Saved" / "Perf" / "v0.3.9" / "profile-summary.json"
            self.assertTrue(expected.is_file())
            saved = json.loads(expected.read_text(encoding="utf-8"))
            self.assertEqual(saved["git_sha"], "fedcba")
            self.assertEqual(saved["tech_debt"]["total_medium"], 4)


if __name__ == "__main__":
    unittest.main()
