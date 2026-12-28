"""Regression tests for tools/shuangjin/common/dcc.py host concurrency limits and locking."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common import dcc  # noqa: E402


class TestDccHostConcurrency(unittest.TestCase):
    def test_repo_orchestrator_host_limits(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TWOM_DCC_MAX_CONCURRENT", None)
            os.environ.pop("MURIM_DCC_SLOTS", None)
            self.assertEqual(dcc.host_tool_limit("DESKTOP-R78U3KH", root=REPO_ROOT), 4)
            self.assertEqual(dcc.host_tool_limit("desktop-r78u3kh", root=REPO_ROOT), 4)
            self.assertEqual(dcc.host_tool_limit("DESKTOP-17M6601", root=REPO_ROOT), 3)
            self.assertEqual(dcc.host_tool_limit("LAPTOP-UNKNOWN", root=REPO_ROOT), 3)

    def test_env_override_takes_precedence(self) -> None:
        with mock.patch.dict(os.environ, {"TWOM_DCC_MAX_CONCURRENT": "6"}):
            self.assertEqual(dcc.host_tool_limit("DESKTOP-17M6601", root=REPO_ROOT), 6)
        with mock.patch.dict(os.environ, {"MURIM_DCC_SLOTS": "2"}):
            os.environ.pop("TWOM_DCC_MAX_CONCURRENT", None)
            self.assertEqual(dcc.host_tool_limit("DESKTOP-R78U3KH", root=REPO_ROOT), 2)

    def test_config_file_fallback_and_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("TWOM_DCC_MAX_CONCURRENT", None)
                os.environ.pop("MURIM_DCC_SLOTS", None)
                # Without orchestrator.json, falls back to built-in host defaults
                self.assertEqual(dcc.host_tool_limit("DESKTOP-R78U3KH", root=root), 4)
                self.assertEqual(dcc.host_tool_limit("DESKTOP-17M6601", root=root), 3)
                self.assertEqual(dcc.host_tool_limit("OTHER-HOST", root=root), 3)

                cfg_path = root / ".agents" / "orchestrator.json"
                cfg_path.parent.mkdir(parents=True)
                cfg_path.write_text(
                    json.dumps({"workspace": {"toolConcurrency": {"default": 2, "hosts": {"CUSTOM-BOX": 5}}}}),
                    encoding="utf-8",
                )
                self.assertEqual(dcc.host_tool_limit("custom-box", root=root), 5)
                self.assertEqual(dcc.host_tool_limit("OTHER-HOST", root=root), 2)

    def test_host_slot_enforces_concurrency_cap_and_fifo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            slots_root = Path(tmp) / "slots"
            active = 0
            peak = 0
            lock = threading.Lock()
            full = threading.Event()  # set once two workers hold a slot at the same time
            errors: list[Exception] = []

            def worker() -> None:
                nonlocal active, peak
                try:
                    with dcc.HostSlot(kind="blender", limit=2, slots_root=slots_root, poll_sec=0.02):
                        with lock:
                            active += 1
                            peak = max(peak, active)
                            if active == 2:
                                full.set()
                        full.wait(timeout=5)  # on a busy machine the second worker can come late
                        time.sleep(0.08)      # time for a third one to break the cap
                        with lock:
                            active -= 1
                except Exception as exc:  # pragma: no cover - surfaced in assertion below
                    errors.append(exc)

            with mock.patch.object(dcc, "live_tool_count", return_value=0):
                threads = [threading.Thread(target=worker) for _ in range(5)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(timeout=10)
            self.assertEqual(errors, [])
            self.assertEqual(active, 0)
            self.assertEqual(peak, 2)
            self.assertEqual(list((slots_root / "queue").iterdir()), [])

    def test_host_slot_waits_for_external_processes_until_free(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            slots_root = Path(tmp) / "slots"
            counts = iter([3, 3, 2, 2])
            entered = []

            def fake_count() -> int:
                return next(counts, 2)

            with mock.patch.object(dcc, "live_tool_count", side_effect=fake_count):
                with dcc.HostSlot(kind="ue", limit=3, slots_root=slots_root, poll_sec=0.01):
                    entered.append(True)
            self.assertEqual(entered, [True])

    def test_main_dispatches_blender_ue_and_gaea(self) -> None:
        fake_env = {
            "BLENDER_BIN": "blender.exe",
            "UE_EDITOR_CMD": "UnrealEditor-Cmd.exe",
            "GAEA_SWARM": "Gaea.Swarm.exe",
            "TWOM_UE_DDC_DIR": "E:/DDC",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slots_root = root / "slots"
            with (
                # Paths set on this machine win over .env.local in dcc.main and would replace the fake ones.
                mock.patch.dict(
                    os.environ,
                    {key: "" for key in ("BLENDER_BIN", "UE_EDITOR_CMD", "GAEA_SWARM",
                                         "TWOM_UE_DDC_DIR", "UE-LocalDataCachePath")},
                ),
                mock.patch.object(dcc, "ROOT", root),
                mock.patch.object(dcc, "LOCK", root / "Saved" / "dcc.lock"),
                mock.patch.object(dcc, "QUEUE", root / "Saved" / "dcc.queue"),
                mock.patch.object(dcc, "env_local", return_value=fake_env),
                mock.patch.object(dcc, "host_slots_dir", return_value=slots_root),
                mock.patch.object(dcc, "live_tool_count", return_value=0),
                mock.patch.object(dcc, "run_child", return_value=0) as runner,
            ):
                self.assertEqual(dcc.main(["blender", "script.py", "--foo"]), 0)
                self.assertEqual(runner.call_args.args[0][0], "blender.exe")

                self.assertEqual(dcc.main(["gaea", "terrain.terrain"]), 0)
                self.assertEqual(runner.call_args.args[0], ["Gaea.Swarm.exe", "terrain.terrain"])

                self.assertEqual(dcc.main(["ue", "-nullrhi"]), 0)
                ue_cmd, _, ue_env = runner.call_args.args
                self.assertEqual(ue_cmd[0], "UnrealEditor-Cmd.exe")
                self.assertTrue(ue_cmd[1].endswith("TheWindsOfMurim.uproject"))
                self.assertEqual(ue_env["UE-LocalDataCachePath"], "E:\\DDC")


class TestDccCacheResolution(unittest.TestCase):
    def test_resolve_ddc_dir_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "home"
            base_env = {"USERPROFILE": str(fake_home), "HOME": str(fake_home)}
            env_local_ddc = root / "local-ddc"
            env_twom_ddc = root / "env-twom-ddc"
            env_ue_ddc = root / "env-ue-ddc"

            with mock.patch.dict(os.environ, base_env, clear=True):
                # 4) Default fallback when nothing is configured.
                self.assertEqual(dcc.resolve_ddc_dir({}, root), fake_home / ".t3" / "murim-ue-ddc")

                # 3) orchestrator.json verificationPipeline.cache.ddcDir overrides default (with ~ expansion).
                cfg_path = root / ".agents" / "orchestrator.json"
                cfg_path.parent.mkdir(parents=True)
                cfg_path.write_text(
                    json.dumps({"verificationPipeline": {"cache": {"ddcDir": "~/.t3/custom-ddc"}}}),
                    encoding="utf-8",
                )
                self.assertEqual(dcc.resolve_ddc_dir({}, root), fake_home / ".t3" / "custom-ddc")

                # 2b) .env.local TWOM_UE_DDC_DIR overrides orchestrator.json.
                self.assertEqual(dcc.resolve_ddc_dir({"TWOM_UE_DDC_DIR": env_local_ddc.as_posix()}, root), env_local_ddc)

            # 2a) Process env TWOM_UE_DDC_DIR overrides .env.local.
            with mock.patch.dict(os.environ, {**base_env, "TWOM_UE_DDC_DIR": env_twom_ddc.as_posix()}, clear=True):
                self.assertEqual(dcc.resolve_ddc_dir({"TWOM_UE_DDC_DIR": env_local_ddc.as_posix()}, root), env_twom_ddc)

            # 1) Process env UE-LocalDataCachePath overrides TWOM_UE_DDC_DIR (case-insensitively).
            with mock.patch.dict(
                os.environ,
                {**base_env, "UE-LOCALDATACACHEPATH": env_ue_ddc.as_posix(), "TWOM_UE_DDC_DIR": env_twom_ddc.as_posix()},
                clear=True,
            ):
                self.assertEqual(dcc.resolve_ddc_dir({"TWOM_UE_DDC_DIR": env_local_ddc.as_posix()}, root), env_ue_ddc)

    def test_main_ue_creates_configured_fallback_and_preserves_process_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "home"
            base_env = {"USERPROFILE": str(fake_home), "HOME": str(fake_home)}
            slots_root = root / "slots"
            cfg_ddc = root / "shared-ddc"
            preset_ddc = root / "preset-ddc"
            cfg_path = root / ".agents" / "orchestrator.json"
            cfg_path.parent.mkdir(parents=True)
            cfg_path.write_text(
                json.dumps({"verificationPipeline": {"cache": {"ddcDir": cfg_ddc.as_posix()}}}),
                encoding="utf-8",
            )
            with (
                mock.patch.dict(os.environ, base_env, clear=True),
                mock.patch.object(dcc, "ROOT", root),
                mock.patch.object(dcc, "LOCK", root / "Saved" / "dcc.lock"),
                mock.patch.object(dcc, "QUEUE", root / "Saved" / "dcc.queue"),
                mock.patch.object(dcc, "env_local", return_value={"UE_EDITOR_CMD": "UnrealEditor-Cmd.exe"}),
                mock.patch.object(dcc, "host_slots_dir", return_value=slots_root),
                mock.patch.object(dcc, "live_tool_count", return_value=0),
                mock.patch.object(dcc, "run_child", return_value=0) as runner,
            ):
                self.assertEqual(dcc.main(["ue", "-nullrhi"]), 0)
                self.assertTrue(cfg_ddc.is_dir())
                ue_env = runner.call_args.args[2]
                expected = str(cfg_ddc).replace("/", "\\") if os.name == "nt" else str(cfg_ddc)
                self.assertEqual(ue_env["UE-LocalDataCachePath"], expected)

            with (
                mock.patch.dict(os.environ, {**base_env, "UE-LocalDataCachePath": str(preset_ddc)}, clear=True),
                mock.patch.object(dcc, "ROOT", root),
                mock.patch.object(dcc, "LOCK", root / "Saved" / "dcc.lock"),
                mock.patch.object(dcc, "QUEUE", root / "Saved" / "dcc.queue"),
                mock.patch.object(dcc, "env_local", return_value={"UE_EDITOR_CMD": "UnrealEditor-Cmd.exe"}),
                mock.patch.object(dcc, "host_slots_dir", return_value=slots_root),
                mock.patch.object(dcc, "live_tool_count", return_value=0),
                mock.patch.object(dcc, "run_child", return_value=0) as runner,
            ):
                self.assertEqual(dcc.main(["ue", "-nullrhi"]), 0)
                ue_env = runner.call_args.args[2]
                ddc_keys = [k for k in ue_env if k.casefold() == "ue-localdatacachepath"]
                self.assertEqual(len(ddc_keys), 1)
                self.assertEqual(ue_env[ddc_keys[0]], str(preset_ddc))


class TestDccBackgroundCreationFlags(unittest.TestCase):
    def test_background_creationflags_and_tty_handling(self) -> None:
        if os.name == "nt":
            import subprocess

            self.assertEqual(
                dcc.background_creationflags(no_window=True),
                subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
            )
            self.assertEqual(
                dcc.background_creationflags(no_window=False),
                subprocess.BELOW_NORMAL_PRIORITY_CLASS,
            )
            with (
                mock.patch.object(dcc, "_output_is_tty", return_value=False),
                mock.patch.object(dcc.subprocess, "Popen") as popen,
            ):
                popen.return_value._handle = 0
                popen.return_value.wait.return_value = 0
                with mock.patch("ctypes.WinDLL") as windll:
                    windll.return_value.CreateJobObjectW.return_value = 0
                    self.assertEqual(dcc.run_child(["echo"], REPO_ROOT, {}), 0)
                self.assertEqual(
                    popen.call_args.kwargs["creationflags"],
                    subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
                )
                self.assertEqual(popen.call_args.kwargs["startupinfo"].wShowWindow, 0)
            with (
                mock.patch.object(dcc, "_output_is_tty", return_value=True),
                mock.patch.object(dcc.subprocess, "Popen") as popen,
            ):
                popen.return_value._handle = 0
                popen.return_value.wait.return_value = 0
                with mock.patch("ctypes.WinDLL") as windll:
                    windll.return_value.CreateJobObjectW.return_value = 0
                    self.assertEqual(dcc.run_child(["echo"], REPO_ROOT, {}), 0)
                self.assertEqual(
                    popen.call_args.kwargs["creationflags"],
                    subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                )
                self.assertNotIn("startupinfo", popen.call_args.kwargs)
        else:
            self.assertEqual(dcc.background_creationflags(no_window=True), 0)

    def test_uba_cache_endpoint_uses_non_conflicting_creationflags(self) -> None:
        if os.name != "nt":
            return
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service = root / "Engine/Binaries/Win64/UnrealBuildAccelerator/x64/UbaCacheService.exe"
            service.parent.mkdir(parents=True)
            service.write_bytes(b"MZ")
            ddc_dir = root / "ddc"
            connects = iter([OSError("not running"), contextlib.nullcontext()])

            def fake_connect(*args, **kwargs):
                nxt = next(connects)
                if isinstance(nxt, BaseException):
                    raise nxt
                return nxt

            with (
                mock.patch.dict(os.environ, {"TWOM_DISABLE_UBA_CACHE": "", "TWOM_UBA_CACHE_PORT": "1947"}),
                mock.patch.object(dcc.socket, "create_connection", side_effect=fake_connect),
                mock.patch.object(dcc.subprocess, "Popen") as popen,
            ):
                ep = dcc.uba_cache_endpoint(root, ddc_dir)
            self.assertEqual(ep, "127.0.0.1:1947")
            flags = popen.call_args.kwargs["creationflags"]
            self.assertTrue(flags & subprocess.CREATE_NO_WINDOW)
            self.assertTrue(flags & subprocess.CREATE_NEW_PROCESS_GROUP)
            self.assertFalse(flags & subprocess.DETACHED_PROCESS)


if __name__ == "__main__":
    unittest.main()
