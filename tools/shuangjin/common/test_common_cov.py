"""Unit coverage tests for tools/shuangjin/common ({cache_data, dcc, frame}).

All filesystem access stays inside tempfile.TemporaryDirectory(), with mocked
Win32/POSIX OS hooks and zero external tool launches or LFS reads.
"""
from __future__ import annotations

import contextlib
import ctypes
import io
import json
import os
import struct
import sys
import tempfile
import types
import unittest
import zlib
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common import cache_data, dcc, frame  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402


def _make_sjc_frame(tree: object, payload: bytes = b"") -> bytes:
    meta = json.dumps(tree).encode("utf-8")
    crc = zlib.crc32(meta + payload)
    return struct.pack("<4sII", b"SJC\x01", len(meta), crc) + meta + payload


class _FakeFcntl:
    LOCK_EX = 2
    LOCK_NB = 4
    LOCK_UN = 8

    def __init__(self, *, fail_lock: bool = False, fail_unlock: bool = False) -> None:
        self.fail_lock = fail_lock
        self.fail_unlock = fail_unlock
        self.calls: list[tuple[int, int]] = []

    def flock(self, fd: int, op: int) -> None:
        self.calls.append((fd, op))
        if op == self.LOCK_UN and self.fail_unlock:
            raise OSError("unlock failed")
        if op != self.LOCK_UN and self.fail_lock:
            raise OSError("lock busy")


class TestCacheDataEdges(unittest.TestCase):
    def test_mesh_subclass_raises_type_error(self) -> None:
        class _UnsupportedMesh(Mesh):
            pass

        with self.assertRaisesRegex(TypeError, "unsupported mesh type"):
            cache_data.dumps(_UnsupportedMesh("SM_Sub"))

    def test_unhashable_dict_key_maps_to_malformed_value_error(self) -> None:
        blob = _make_sjc_frame(["dict", [[["list", [1]], "v"]]])
        with self.assertRaisesRegex(ValueError, "malformed Shuangjin cache"):
            cache_data.loads(blob)


class TestFrameHelpers(unittest.TestCase):
    def test_coordinate_transforms_and_write_json(self) -> None:
        self.assertEqual(frame.ue(225.0, 275.0, 1.5), (0.0, 0.0, 150.0))
        self.assertEqual(frame.plan(100.0, -200.0, 300.0), (226.0, 273.0, 3.0))
        self.assertEqual(frame.world_bl(235.0, 265.0, 2.5), (10.0, 10.0, 2.5))
        e, s = frame.lot_to_plan({"e": 10.0, "s": 20.0, "yaw": 90.0}, 2.0, 0.0)
        self.assertAlmostEqual(e, 10.0, places=6)
        self.assertAlmostEqual(s, 22.0, places=6)

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "nested" / "out.json"
            frame.write_json(dest, {"ok": True, "n": 3})
            self.assertEqual(dest.read_text(encoding="utf-8"), '{"ok":true,"n":3}\n')

    def test_load_plan_valid_and_error_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "index.html"
            with mock.patch.object(frame, "PLAN_HTML", html_path):
                html_path.write_text("<html><body>no dataset</body></html>", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "dataset missing"):
                    frame.load_plan()

                one_row = ["D1-01", "house", 10.0, 20.0, 5.0, 6.0, 0.0, 1, "N", 0.0, 0.0]
                html_path.write_text(
                    '<script id="dataset" type="application/json">'
                    + json.dumps({"lots": [one_row]})
                    + "</script>",
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(RuntimeError, "Expected 213 footprints"):
                    frame.load_plan()

                rows = [[f"L{i:03d}", *one_row[1:]] for i in range(213)]
                html_path.write_text(
                    '<script id="dataset" type="application/json">'
                    + json.dumps({"lots": rows, "meta": "ok"})
                    + "</script>",
                    encoding="utf-8",
                )
                loaded = frame.load_plan()
                self.assertEqual(len(loaded["lots"]), 213)
                self.assertEqual(loaded["lots"][0]["id"], "L000")
                self.assertEqual(loaded["meta"], "ok")

    def test_load_city_reads_from_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            (src / "city.json").write_text('{"lots":[]}\n', encoding="utf-8")
            with mock.patch.object(frame, "SOURCE", src):
                self.assertEqual(frame.load_city(), {"lots": []})


class TestDccEnvAndConfig(unittest.TestCase):
    def test_env_local_parses_values_and_handles_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(dcc.env_local(root), {})
            (root / ".env.local").write_text(
                '# comment\n\nKEY_A = "value a"\nKEY_B=plain\nNO_EQUALS_LINE\n',
                encoding="utf-8",
            )
            self.assertEqual(dcc.env_local(root), {"KEY_A": "value a", "KEY_B": "plain"})

    def test_host_tool_limit_and_ddc_dir_handle_malformed_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / ".agents" / "orchestrator.json"
            cfg.parent.mkdir(parents=True)
            cfg.write_text("{corrupt json", encoding="utf-8")
            clean_env = {"USERPROFILE": str(root / "home"), "HOME": str(root / "home")}
            with mock.patch.dict(os.environ, {**clean_env, "TWOM_DCC_MAX_CONCURRENT": "not-int"}, clear=True):
                self.assertEqual(dcc.host_tool_limit("UNKNOWN", root=root), dcc.DEFAULT_CONCURRENCY)
                self.assertEqual(dcc.resolve_ddc_dir({}, root=root), root / "home" / ".t3" / "murim-ue-ddc")

    def test_host_slots_dir_respects_env_and_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            override = str(Path(tmp) / "custom-slots")
            with mock.patch.dict(os.environ, {"TWOM_DCC_SLOTS_DIR": override}, clear=False):
                self.assertEqual(dcc.host_slots_dir(), Path(override))
            with mock.patch.dict(os.environ, {"TWOM_DCC_SLOTS_DIR": ""}, clear=False):
                self.assertEqual(dcc.host_slots_dir().name, "murim-dcc-slots")


class TestDccProcessesAndLocks(unittest.TestCase):
    def test_live_processes_editors_and_tool_count(self) -> None:
        if os.name == "nt":
            procs = dcc.live_processes()
            self.assertIn(os.getpid(), procs)

        with mock.patch.object(dcc.os, "name", "posix"):
            self.assertEqual(dcc.live_processes(), {})

        if os.name == "nt":
            fake_kernel = mock.MagicMock()
            fake_kernel.CreateToolhelp32Snapshot.return_value = ctypes.wintypes.HANDLE(-1).value
            with mock.patch("ctypes.WinDLL", return_value=fake_kernel):
                self.assertEqual(dcc.live_processes(), {})

        sample = {10: "unrealeditor.exe", 11: "blender.exe", 12: "notepad.exe", 13: "gaea.swarm.exe"}
        with (
            mock.patch.object(dcc, "live_processes", return_value=sample),
            mock.patch.object(dcc, "alive", side_effect=lambda pid: pid != 13),
        ):
            self.assertEqual(dcc.live_editors(), {10})
            self.assertEqual(dcc.live_tool_count(), 2)

    def test_alive_branches_across_platforms(self) -> None:
        self.assertFalse(dcc.alive(0))
        self.assertFalse(dcc.alive(-5))
        self.assertTrue(dcc.alive(os.getpid()))

        with mock.patch.object(dcc.os, "name", "posix"):
            with mock.patch.object(dcc.os, "kill", return_value=None):
                self.assertTrue(dcc.alive(1234))
            with mock.patch.object(dcc.os, "kill", side_effect=OSError("no process")):
                self.assertFalse(dcc.alive(1234))

        if os.name == "nt":
            fake_kernel = mock.MagicMock()
            fake_kernel.OpenProcess.return_value = 0
            with (
                mock.patch("ctypes.WinDLL", return_value=fake_kernel),
                mock.patch("ctypes.get_last_error", return_value=5),
            ):
                self.assertTrue(dcc.alive(999999))
            with (
                mock.patch("ctypes.WinDLL", return_value=fake_kernel),
                mock.patch("ctypes.get_last_error", return_value=87),
            ):
                self.assertFalse(dcc.alive(999999))

    def test_discard_and_file_lock_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file.tmp"
            p.write_bytes(b"x")
            with mock.patch.object(Path, "unlink", side_effect=OSError("locked")):
                dcc.discard(p)
            self.assertTrue(p.exists())
            dcc.discard(p)
            self.assertFalse(p.exists())

            lock_path = Path(tmp) / "lock.bin"
            with open(lock_path, "a+b") as handle:
                fake_fcntl = _FakeFcntl()
                with (
                    mock.patch.object(dcc.os, "name", "posix"),
                    mock.patch.object(dcc, "fcntl", fake_fcntl, create=True),
                ):
                    self.assertTrue(dcc._try_lock_file(handle))
                    dcc._unlock_file(handle)
                failing_fcntl = _FakeFcntl(fail_lock=True, fail_unlock=True)
                with (
                    mock.patch.object(dcc.os, "name", "posix"),
                    mock.patch.object(dcc, "fcntl", failing_fcntl, create=True),
                ):
                    self.assertFalse(dcc._try_lock_file(handle))
                    dcc._unlock_file(handle)

    def test_checkout_lock_queue_wait_stale_cleanup_and_contention(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lock_file = root / "Saved" / "dcc.lock"
            queue_dir = root / "Saved" / "dcc.queue"
            queue_dir.mkdir(parents=True)
            dead_ticket = queue_dir / "00000000000000000001_999999"
            live_ticket = queue_dir / "00000000000000000002_888888"
            dead_ticket.touch()
            live_ticket.touch()
            lock_file.write_text("777777", encoding="utf-8")

            sleep_calls = 0

            def fake_sleep(_sec: float) -> None:
                nonlocal sleep_calls
                sleep_calls += 1
                live_ticket.unlink(missing_ok=True)

            with (
                mock.patch.object(dcc, "LOCK", lock_file),
                mock.patch.object(dcc, "QUEUE", queue_dir),
                mock.patch.object(dcc, "alive", side_effect=lambda pid: pid in (888888, os.getpid())),
                mock.patch.object(dcc.time, "sleep", side_effect=fake_sleep),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                with dcc.Lock() as lk:
                    self.assertEqual(lk.owner(), os.getpid())
                    # Missing own ticket causes first() to recreate it and return False.
                    lk.ticket.unlink()
                    self.assertFalse(lk.first())
                    self.assertTrue(lk.ticket.exists())
                    # Already held lock makes os.open fail with FileExistsError.
                    self.assertFalse(lk.take())
                self.assertFalse(lock_file.exists())
            self.assertEqual(sleep_calls, 1)
            self.assertIn("queued behind checkout pid 777777", out.getvalue())

    def test_host_slot_edge_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            slots_root = Path(tmp) / "slots"
            slot = dcc.HostSlot(kind="ue", limit=1, slots_root=slots_root, poll_sec=0.0)
            slot.queue_dir.mkdir(parents=True)
            dead = slot.queue_dir / "00000000000000000001_999999_abcd_ue.wait"
            dead.touch()
            slot.ticket = slot.queue_dir / f"00000000000000000002_{os.getpid()}_abcd_ue.wait"

            with (
                mock.patch.object(dcc, "alive", side_effect=lambda pid: pid == os.getpid()),
                mock.patch.object(dcc, "live_tool_count", return_value=0),
            ):
                # Ticket absent -> _my_turn touches it and discards dead earlier ticket.
                self.assertTrue(slot._my_turn())
                self.assertFalse(dead.exists())
                self.assertTrue(slot.ticket.exists())

            # _take_slot returns False when all slot locks fail; tolerates rename OSError when lock succeeds.
            with mock.patch.object(dcc, "_try_lock_file", return_value=False):
                self.assertFalse(slot._take_slot())

            with mock.patch.object(Path, "rename", side_effect=OSError("rename failed")):
                self.assertTrue(slot._take_slot())
            slot.__exit__()


class TestDccLaunchAndMain(unittest.TestCase):
    def test_wait_foreign_editors_waits_and_times_out(self) -> None:
        with (
            mock.patch.object(dcc, "live_editors", side_effect=[{100}, set()]),
            mock.patch.object(dcc.time, "sleep") as sleep_mock,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertTrue(dcc.wait_foreign_editors())
            sleep_mock.assert_called_once_with(20)
            self.assertIn("waiting without the lock", out.getvalue())

        ticks = iter([0.0, float(dcc.FOREIGN_WAIT_SEC + 1)])
        with (
            mock.patch.object(dcc, "live_editors", return_value={100}),
            mock.patch.object(dcc.time, "monotonic", side_effect=ticks),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertFalse(dcc.wait_foreign_editors())
            self.assertIn("proceeding beside another editor", out.getvalue())

    def test_platform_helpers_tty_and_run_child(self) -> None:
        with mock.patch.object(dcc.os, "name", "posix"):
            self.assertIsNone(dcc.hidden_startupinfo())
            self.assertEqual(dcc.background_creationflags(), 0)
            with mock.patch.object(dcc.subprocess, "run", return_value=types.SimpleNamespace(returncode=7)) as run_m:
                self.assertEqual(dcc.run_child(["echo"], REPO_ROOT, {}), 7)
                run_m.assert_called_once()

        class _TtyStream:
            def __init__(self, result: object) -> None:
                self._result = result

            def isatty(self) -> bool:
                if isinstance(self._result, Exception):
                    raise self._result
                return bool(self._result)

        with mock.patch.object(dcc.sys, "stdout", _TtyStream(True)), mock.patch.object(dcc.sys, "stderr", _TtyStream(False)):
            self.assertTrue(dcc._output_is_tty())
        with (
            mock.patch.object(dcc.sys, "stdout", _TtyStream(ValueError("closed"))),
            mock.patch.object(dcc.sys, "stderr", _TtyStream(False)),
        ):
            self.assertFalse(dcc._output_is_tty())

        if os.name == "nt":
            for set_info_ok in (False, True):
                fake_kernel = mock.MagicMock()
                fake_kernel.CreateJobObjectW.return_value = 42
                fake_kernel.SetInformationJobObject.return_value = 1 if set_info_ok else 0
                fake_proc = mock.MagicMock(_handle=99)
                fake_proc.wait.return_value = 0
                with (
                    mock.patch("ctypes.WinDLL", return_value=fake_kernel),
                    mock.patch.object(dcc, "_output_is_tty", return_value=True),
                    mock.patch.object(dcc.subprocess, "Popen", return_value=fake_proc),
                ):
                    self.assertEqual(dcc.run_child(["echo"], REPO_ROOT, {}), 0)
                if set_info_ok:
                    fake_kernel.AssignProcessToJobObject.assert_called_once_with(42, 99)
                else:
                    fake_kernel.AssignProcessToJobObject.assert_not_called()
                fake_kernel.CloseHandle.assert_called_with(42)

    def test_main_usage_and_missing_tool_binaries(self) -> None:
        empty_env = {"BLENDER_BIN": "", "UE_EDITOR_CMD": "", "GAEA_SWARM": ""}
        with (
            mock.patch.dict(os.environ, empty_env, clear=False),
            mock.patch.object(dcc, "env_local", return_value={}),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            self.assertEqual(dcc.main([]), 2)
            self.assertEqual(dcc.main(["unknown", "arg"]), 2)
            self.assertEqual(dcc.main(["blender", "script.py"]), 2)
            self.assertEqual(dcc.main(["gaea", "file.terrain"]), 2)
            self.assertEqual(dcc.main(["ue", "-nullrhi"]), 2)
        self.assertIn("BLENDER_BIN", err.getvalue())
        self.assertIn("GAEA_SWARM", err.getvalue())
        self.assertIn("UE_EDITOR_CMD", err.getvalue())


if __name__ == "__main__":
    unittest.main()
