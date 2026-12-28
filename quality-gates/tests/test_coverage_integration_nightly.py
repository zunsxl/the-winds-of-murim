"""Live subprocess integration tests for report-only Nightly coverage.py collection (TI-3).

Routed strictly under --tier nightly (and coverage_report.py) so PR-tier test suites
remain fast (<=5s) while still exercising real coverage.py subprocess failure isolation.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

QG_ROOT = Path(__file__).resolve().parents[1]
if str(QG_ROOT) not in sys.path:
    sys.path.insert(0, str(QG_ROOT))

import coverage_report as cr
from gates.test_impact_gate import run_test_impact_gate


class NightlyCoverageIntegrationTests(unittest.TestCase):
    def test_live_coverage_errors_and_ambient_env_remain_strictly_report_only(self) -> None:
        if not cr.coverage_available():
            return
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "mini"
            pkg = repo / "pkg"
            pkg.mkdir(parents=True)
            (pkg / "mod.py").write_text("def inc(n: int) -> int:\n    return n + 1\n", encoding="utf-8")
            (pkg / "test_mod.py").write_text(
                "import unittest\nfrom pkg.mod import inc\n"
                "class T(unittest.TestCase):\n"
                "    def test_inc(self):\n"
                "        self.assertEqual(inc(2), 3)\n",
                encoding="utf-8",
            )
            valid_rc = repo / ".coveragerc"
            valid_rc.write_text(
                "[run]\nparallel = True\nsource = pkg\nomit = pkg/test_*.py\n[report]\nskip_empty = True\n",
                encoding="utf-8",
            )

            # 1. Invalid .coveragerc patch option -> TI-2 PASS (authoritative unittest), TI-3 SKIP.
            bad_rc = root / "bad.rc"
            bad_rc.write_text("[run]\npatch = bogus_nonexistent_patch\nsource = pkg\n", encoding="utf-8")
            rep_bad = run_test_impact_gate(
                repo,
                paths=["pkg/test_mod.py"],
                tier="nightly",
                coverage_enabled=True,
                coverage_config=bad_rc,
            )
            self.assertEqual(rep_bad.decision, "PASS", rep_bad.to_markdown())
            self.assertEqual(rep_bad.findings, [])
            by_id = {c.check_id: c.status for c in rep_bad.checks}
            self.assertEqual((by_id["TI-2"], by_id["TI-3"]), ("PASS", "SKIP"))

            # 2. --coverage-out occupied by an existing file -> TI-2 PASS, TI-3 SKIP (no uncaught FileExistsError).
            occupied = root / "occupied_file"
            occupied.write_text("not a directory\n", encoding="utf-8")
            rep_occ = run_test_impact_gate(
                repo,
                paths=["pkg/test_mod.py"],
                tier="nightly",
                coverage_enabled=True,
                coverage_out=occupied,
                coverage_config=valid_rc,
            )
            self.assertEqual(rep_occ.decision, "PASS", rep_occ.to_markdown())
            self.assertEqual(rep_occ.findings, [])
            by_occ = {c.check_id: c.status for c in rep_occ.checks}
            self.assertEqual((by_occ["TI-2"], by_occ["TI-3"]), ("PASS", "SKIP"))

            # 3. Malformed coverage JSON -> TI-2 PASS, TI-3 SKIP (no uncaught JSONDecodeError).
            with mock.patch.object(cr.json, "loads", side_effect=json.JSONDecodeError("bad", "{", 1)):
                rep_js = run_test_impact_gate(
                    repo,
                    paths=["pkg/test_mod.py"],
                    tier="nightly",
                    coverage_enabled=True,
                    coverage_config=valid_rc,
                )
            self.assertEqual(rep_js.decision, "PASS", rep_js.to_markdown())
            self.assertEqual(rep_js.findings, [])
            by_js = {c.check_id: c.status for c in rep_js.checks}
            self.assertEqual((by_js["TI-2"], by_js["TI-3"]), ("PASS", "SKIP"))

            # 4. Ambient COVERAGE_FILE in outer env does not break combine/json aggregation.
            out_dir = root / "clean_out"
            with mock.patch.dict(os.environ, {"COVERAGE_FILE": str(root / "external.cov")}, clear=False):
                rep_env = run_test_impact_gate(
                    repo,
                    paths=["pkg/test_mod.py"],
                    tier="nightly",
                    coverage_enabled=True,
                    coverage_out=out_dir,
                    coverage_config=valid_rc,
                )
            self.assertEqual(rep_env.decision, "PASS", rep_env.to_markdown())
            by_env = {c.check_id: c for c in rep_env.checks}
            self.assertEqual(by_env["TI-3"].status, "PASS")
            self.assertIn("100.00%", by_env["TI-3"].evidence)


if __name__ == "__main__":
    unittest.main()
