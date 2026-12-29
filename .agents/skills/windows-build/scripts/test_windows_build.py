"""Comprehensive unit and CLI tests for the windows-build skill script."""

from __future__ import annotations

import contextlib
import ctypes
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(REPO_ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tests"))

import windows_build as mod
import release_pipeline_release as rel
from pipeline_git_fixture import use_native_git_on_windows


class _OsNameProxy:
    """Proxy for the os module inside windows_build without mutating stdlib pathlib's global os.name."""

    def __init__(self, fake_name: str) -> None:
        self._fake_name = fake_name

    @property
    def name(self) -> str:
        return self._fake_name

    def __getattr__(self, item: str) -> object:
        return getattr(os, item)


class _WinFn:
    """Callable wrapper accepting .argtypes and .restype attributes like ctypes foreign functions."""

    def __init__(self, fn) -> None:
        self._fn = fn
        self.argtypes: list[object] = []
        self.restype: object = None

    def __call__(self, *args: object) -> object:
        return self._fn(*args)


def _canonical_ofl(header: str) -> str:
    return (
        f"{header}\n\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "PREAMBLE\nPERMISSION & CONDITIONS\n"
        "Neither the Font Software nor any of its individual components\n"
        "TERMINATION\n"
        'THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.\n'
    )


def _configure_fast_git(repo: Path) -> None:
    cfg = repo / ".git" / "config"
    existing = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
    cfg.write_text(
        existing
        + "\n[user]\n\tname = Tester\n\temail = test@example.com\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )


def _write_notice_fixtures(repo: Path) -> None:
    root = repo / "Build" / "Notices"
    tp_dir = root / "ThirdPartyNotices"
    tp_dir.mkdir(parents=True, exist_ok=True)
    ofl_body = _canonical_ofl("Source Sans 3 Copyright (c) 2023 Adobe")
    ofl_display = _canonical_ofl("Kaisei Tokumin Medium Copyright 2020 The Kaisei Project Authors")
    for rel_path, content in (
        (root / "NOTICES.txt", f"FreeType\n{ofl_body}\n{ofl_display}\n"),
        (tp_dir / "MurimBody-OFL-1.1.txt", ofl_body),
        (tp_dir / "MurimDisplay-OFL-1.1.txt", ofl_display),
    ):
        rel_path.write_text(content, encoding="utf-8", newline="\n")


def _write_repo_files(repo: Path, version: str = "0.3.0", engine_assoc: str = "5.8") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text("Binaries/\nIntermediate/\nSaved/\n.env.local\n", encoding="utf-8", newline="\n")
    (repo / "VERSION").write_text(f"{version}\n", encoding="utf-8", newline="\n")
    (repo / "TheWindsOfMurim.uproject").write_text(
        json.dumps({"FileVersion": 3, "EngineAssociation": engine_assoc}) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (repo / "Config").mkdir(exist_ok=True)
    (repo / "Config" / "DefaultGame.ini").write_text(
        f"[/Script/EngineSettings.GeneralProjectSettings]\nProjectName=The Winds of Murim\nProjectVersion={version}\n",
        encoding="utf-8",
        newline="\n",
    )
    _write_notice_fixtures(repo)
    (repo / "Build" / "Windows" / "PipelineCaches").mkdir(parents=True, exist_ok=True)
    (repo / "Build" / "Windows" / "PipelineCaches" / "cached.spc").write_bytes(b"SPC1")
    (repo / "Build" / "Windows" / "FileOpenOrder").mkdir(parents=True, exist_ok=True)
    (repo / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log").write_text("order\n", encoding="utf-8", newline="\n")

    crossings = repo / "Content" / "Data" / "Crossings"
    crossings.mkdir(parents=True, exist_ok=True)
    (crossings / "Atmosphere.json").write_text('{"schemaVersion": 1, "preset": "rain"}\n', encoding="utf-8", newline="\n")
    (crossings / "Districts.json").write_text('{"schemaVersion": 1, "count": 6}\n', encoding="utf-8", newline="\n")
    (repo / "Content" / "Maps").mkdir(parents=True, exist_ok=True)
    (repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"UMAP-DATA")
    (repo / "Source").mkdir(exist_ok=True)
    (repo / "Source" / "Game.cpp").write_text("// murim\n", encoding="utf-8", newline="\n")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "notes.md").write_text("# Notes\n", encoding="utf-8", newline="\n")


def _init_git_repo(repo: Path, version: str = "0.3.0", engine_assoc: str = "5.8") -> str:
    _write_repo_files(repo, version=version, engine_assoc=engine_assoc)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True, capture_output=True)
    _configure_fast_git(repo)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)
    return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()


def _make_fake_ue(root: Path, version: str = "5.8") -> dict[str, Path]:
    ue_root = root / f"UE_{version}"
    uat = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
    uat.parent.mkdir(parents=True, exist_ok=True)
    uat.write_text("@echo off\r\n", encoding="utf-8")
    major, minor = (int(x) for x in version.split(".")[:2])
    (ue_root / "Engine" / "Build" / "Build.version").write_text(
        json.dumps({"MajorVersion": major, "MinorVersion": minor}) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    pak = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealPak.exe"
    pak.parent.mkdir(parents=True, exist_ok=True)
    pak.write_bytes(b"MZ-PAK")
    return {"ueRoot": ue_root, "uat": uat, "unrealPak": pak}


def _populate_valid_package(
    pkg_root: Path,
    repo: Path,
    client_config: str = "Shipping",
) -> Path:
    (pkg_root / "Engine").mkdir(parents=True, exist_ok=True)
    (pkg_root / "TheWindsOfMurim.exe").write_bytes(b"MZ-LAUNCHER")
    game_bin = pkg_root / mod.expected_game_binary_rel(client_config)
    game_bin.parent.mkdir(parents=True, exist_ok=True)
    game_bin.write_bytes(b"MZ-GAME-BIN")
    paks = pkg_root / "TheWindsOfMurim" / "Content" / "Paks"
    paks.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        ("TheWindsOfMurim-Windows.pak", b"PAK"),
        ("TheWindsOfMurim-Windows.ucas", b"UCAS" * 8),
        ("TheWindsOfMurim-Windows.utoc", b"UTOC"),
        ("global.ucas", b"GUCAS"),
        ("global.utoc", b"GUTOC"),
    ):
        (paks / name).write_bytes(payload)
    crossings_dst = pkg_root / "TheWindsOfMurim" / "Content" / "Data" / "Crossings"
    if crossings_dst.exists():
        shutil.rmtree(crossings_dst)
    shutil.copytree(repo / "Content" / "Data" / "Crossings", crossings_dst)
    notices_dst = pkg_root / "TheWindsOfMurim" / "Build" / "Notices"
    if notices_dst.exists():
        shutil.rmtree(notices_dst)
    shutil.copytree(repo / "Build" / "Notices", notices_dst)
    rel.stage_release_notices(repo, pkg_root)
    return pkg_root


def _write_fake_built_binaries(project_root: Path, client_config: str = "Shipping") -> None:
    bin_dir = project_root / "Binaries" / "Win64"
    bin_dir.mkdir(parents=True, exist_ok=True)
    (bin_dir / "UnrealEditor-MurimCore.dll").write_bytes(b"CORE-DLL")
    (bin_dir / "UnrealEditor-MurimGame.dll").write_bytes(b"GAME-DLL")
    (bin_dir / "UnrealEditor.modules").write_text(
        json.dumps({"Modules": {"MurimCore": "UnrealEditor-MurimCore.dll", "MurimGame": "UnrealEditor-MurimGame.dll"}}),
        encoding="utf-8",
        newline="\n",
    )
    exe_name = (
        "TheWindsOfMurim.exe" if client_config == "Development" else f"TheWindsOfMurim-Win64-{client_config}.exe"
    )
    (bin_dir / exe_name).write_bytes(b"BUILT-EXE")


def _fake_unrealpak_csv_lines(
    *,
    omit: set[str] | None = None,
    extra: list[str] | None = None,
) -> str:
    omit_set = omit or set()
    lines = ["Filename,Offset,Size"]
    for asset in mod.REQUIRED_PACKED_ASSETS:
        if asset not in omit_set:
            ext = "umap" if asset.startswith("Maps/") else "uasset"
            lines.append(f"../../../TheWindsOfMurim/Content/{asset}.{ext},0,1024")
    for item in extra or []:
        lines.append(f"../../../TheWindsOfMurim/Content/{item}.umap,0,2048")
    return "\n".join(lines) + "\n"


def _make_fake_unrealpak_runner(csv_text: str | None = None, *, fail: bool = False, write_csv: bool = True):
    payload = csv_text if csv_text is not None else _fake_unrealpak_csv_lines()
    real_run_cmd = rel.run_cmd

    def _runner(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if not any(arg.startswith("-ListContainer=") for arg in cmd):
            return real_run_cmd(cmd, **kwargs)
        if fail:
            raise RuntimeError("UnrealPak exited with code 1")
        if write_csv:
            for arg in cmd:
                if arg.startswith("-csv="):
                    Path(arg.split("=", 1)[1]).write_text(payload, encoding="utf-8", newline="\n")
        return subprocess.CompletedProcess(cmd, 0, stdout="OK", stderr="")

    return _runner


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


_SHARED_TMP: tempfile.TemporaryDirectory[str] | None = None
_SHARED_PLAIN_REPO: Path | None = None
_SHARED_GIT_REPO: Path | None = None
_SHARED_GIT_SHA: str = ""
_SHARED_GIT_ENV_CLEANUP: list[object] = []


def setUpModule() -> None:
    global _SHARED_TMP, _SHARED_PLAIN_REPO, _SHARED_GIT_REPO, _SHARED_GIT_SHA
    class _Shim:
        @classmethod
        def addClassCleanup(cls, fn, *args, **kwargs):
            _SHARED_GIT_ENV_CLEANUP.append((fn, args, kwargs))

    use_native_git_on_windows(_Shim)
    _SHARED_TMP = tempfile.TemporaryDirectory()
    base = Path(_SHARED_TMP.name)
    _SHARED_PLAIN_REPO = base / "plain_repo"
    _write_repo_files(_SHARED_PLAIN_REPO)
    _SHARED_GIT_REPO = base / "git_repo"
    _SHARED_GIT_SHA = _init_git_repo(_SHARED_GIT_REPO)


def tearDownModule() -> None:
    global _SHARED_TMP
    if _SHARED_TMP is not None:
        _SHARED_TMP.cleanup()
        _SHARED_TMP = None
    while _SHARED_GIT_ENV_CLEANUP:
        fn, args, kwargs = _SHARED_GIT_ENV_CLEANUP.pop()
        fn(*args, **kwargs)


class _PlainFixtureBase(unittest.TestCase):
    COPY_REPO = False

    def setUp(self) -> None:
        assert _SHARED_PLAIN_REPO is not None
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        if self.COPY_REPO:
            self.repo = self.root / "repo"
            shutil.copytree(_SHARED_PLAIN_REPO, self.repo)
        else:
            self.repo = _SHARED_PLAIN_REPO

    def _writable_repo(self) -> Path:
        assert _SHARED_PLAIN_REPO is not None
        dst = self.root / "repo_rw"
        shutil.copytree(_SHARED_PLAIN_REPO, dst)
        return dst

    def tearDown(self) -> None:
        self._tmp.cleanup()


class _GitFixtureBase(unittest.TestCase):
    @property
    def _tpl_sha(self) -> str:
        return _SHARED_GIT_SHA

    def setUp(self) -> None:
        assert _SHARED_GIT_REPO is not None
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        shutil.copytree(_SHARED_GIT_REPO, self.repo)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TestHostNamingAndVersion(_PlainFixtureBase):
    def test_hostname_and_windows_host_guard(self) -> None:
        with mock.patch.dict(os.environ, {"COMPUTERNAME": "TEST-HOST-01"}, clear=False):
            self.assertEqual(mod.get_device_hostname(), "TEST-HOST-01")
        with mock.patch.dict(os.environ, {"COMPUTERNAME": ""}, clear=False):
            with mock.patch.object(mod.socket, "gethostname", return_value="fallback-host"):
                self.assertEqual(mod.get_device_hostname(), "fallback-host")
            with mock.patch.object(mod.socket, "gethostname", return_value=""):
                self.assertEqual(mod.get_device_hostname(), "unknown")

        with mock.patch.object(mod, "os", _OsNameProxy("nt")):
            mod.ensure_windows_host()
        with mock.patch.object(mod, "os", _OsNameProxy("posix")):
            with self.assertRaisesRegex(RuntimeError, "require a Windows host"):
                mod.ensure_windows_host()

    def test_default_folder_name_binary_rel_and_log_path(self) -> None:
        self.assertEqual(mod.default_folder_name("0.3.0", "Shipping"), "TheWindsOfMurim-v0.3.0-win64")
        self.assertEqual(mod.default_folder_name("0.3.0", "Development"), "TheWindsOfMurim-v0.3.0-win64-dev")
        with self.assertRaisesRegex(ValueError, "Unsupported client config"):
            mod.default_folder_name("0.3.0", "Debug")
        self.assertEqual(
            mod.expected_game_binary_rel("Shipping"),
            "TheWindsOfMurim/Binaries/Win64/TheWindsOfMurim-Win64-Shipping.exe",
        )
        self.assertEqual(
            mod.expected_game_binary_rel("Development"),
            "TheWindsOfMurim/Binaries/Win64/TheWindsOfMurim.exe",
        )
        log_p = mod.default_log_path(self.root / "stage")
        self.assertEqual(log_p.parent, self.root / "logs")
        self.assertTrue(log_p.name.startswith("windows-build-"))

    def test_validate_folder_name_accepts_valid_and_rejects_unsafe(self) -> None:
        for valid in ("TheWindsOfMurim-v0.3.0-win64", "Murim_Build_1.0", "my build 01"):
            self.assertEqual(mod.validate_folder_name(valid), valid)
        invalid_names = (
            "",
            "   ",
            " leading",
            "trailing ",
            "trailing.",
            ".",
            "..",
            "foo..bar",
            "a/b",
            "a\\b",
            "C:bad",
            "bad:name",
            "bad*name",
            "bad?name",
            "bad<name>",
            "bad|name",
            "CON",
            "con.txt",
            "NUL",
            "PRN",
            "AUX",
            "COM1",
            "LPT9",
        )
        for bad in invalid_names:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    mod.validate_folder_name(bad)

    def test_version_parity_and_engine_association(self) -> None:
        repo = self._writable_repo()
        self.assertEqual(mod.validate_version_parity(repo), ("0.3.0", "0.3.0"))
        (repo / "VERSION").write_text("0.3.1\n", encoding="utf-8", newline="\n")
        with self.assertRaisesRegex(ValueError, "Version mismatch"):
            mod.validate_version_parity(repo)

        self.assertEqual(mod.read_engine_association(repo), "5.8")
        uproject = repo / "TheWindsOfMurim.uproject"
        uproject.write_text('{"EngineAssociation": "5.9"}\n', encoding="utf-8", newline="\n")
        self.assertEqual(mod.read_engine_association(repo), "5.9")
        uproject.write_text("{broken json", encoding="utf-8", newline="\n")
        self.assertEqual(mod.read_engine_association(repo), "5.8")
        uproject.unlink()
        self.assertEqual(mod.read_engine_association(repo), "5.8")


class TestDesktopResolution(_PlainFixtureBase):
    def test_cli_override_and_env_override_take_precedence(self) -> None:
        cli_desk = self.root / "cli_desktop"
        env_desk = self.root / "env_desktop"
        with mock.patch.dict(os.environ, {"TWOM_DESKTOP_DIR": str(env_desk)}, clear=False):
            self.assertEqual(mod.resolve_desktop_dir(cli_desk), cli_desk.resolve())
            self.assertEqual(mod.resolve_desktop_dir(), env_desk.resolve())

    def test_win32_known_folder_handles_onedrive_and_frees_memory(self) -> None:
        onedrive_desk = self.root / "OneDrive" / "Desktop"
        wchar_buf = ctypes.create_unicode_buffer(str(onedrive_desk))
        expected_addr = ctypes.addressof(wchar_buf)
        freed_addrs: list[int] = []

        def _sh_get(_guid, _flags, _token, out_ptr) -> int:
            out_ptr._obj.value = expected_addr
            return 0

        fake_shell = SimpleNamespace(SHGetKnownFolderPath=_WinFn(_sh_get))
        fake_ole = SimpleNamespace(CoTaskMemFree=_WinFn(lambda addr: freed_addrs.append(addr.value)))

        def _fake_windll(name: str, **_kwargs: object) -> object:
            return fake_shell if name == "shell32" else fake_ole

        clean_env = {k: v for k, v in os.environ.items() if k != "TWOM_DESKTOP_DIR"}
        with mock.patch.dict(os.environ, clean_env, clear=True):
            with mock.patch.object(mod, "os", _OsNameProxy("nt")):
                with mock.patch.object(mod.ctypes, "WinDLL", side_effect=_fake_windll, create=True):
                    resolved = mod.resolve_desktop_dir()

        self.assertEqual(resolved, onedrive_desk)
        self.assertEqual(freed_addrs, [expected_addr])

        # Non-zero HRESULT or OSError returns None safely
        fail_shell = SimpleNamespace(SHGetKnownFolderPath=_WinFn(lambda *_a: -2147024894))
        with mock.patch.object(mod, "os", _OsNameProxy("nt")):
            with mock.patch.object(mod.ctypes, "WinDLL", return_value=fail_shell, create=True):
                self.assertIsNone(mod._query_windows_known_folder_desktop())
            with mock.patch.object(mod.ctypes, "WinDLL", side_effect=OSError("no dll"), create=True):
                self.assertIsNone(mod._query_windows_known_folder_desktop())

    def test_registry_and_home_fallbacks(self) -> None:
        reg_desk = self.root / "RegUser" / "Desktop"
        clean_env = {k: v for k, v in os.environ.items() if k != "TWOM_DESKTOP_DIR"}
        clean_env["TWOM_FAKE_PROFILE"] = str(self.root / "RegUser")

        class _FakeKey:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        fake_winreg = SimpleNamespace(
            HKEY_CURRENT_USER=object(),
            OpenKey=lambda _root, _subkey: _FakeKey(),
            QueryValueEx=lambda _key, _name: ("%TWOM_FAKE_PROFILE%\\Desktop", 2),
        )
        with mock.patch.dict(os.environ, clean_env, clear=True):
            with mock.patch.object(mod, "os", _OsNameProxy("nt")):
                with mock.patch.object(mod, "_query_windows_known_folder_desktop", return_value=None):
                    with mock.patch.dict(sys.modules, {"winreg": fake_winreg}):
                        self.assertEqual(mod.resolve_desktop_dir(), reg_desk)

        # Registry OSError returns None and falls back to Path.home() / Desktop
        err_winreg = SimpleNamespace(
            HKEY_CURRENT_USER=object(),
            OpenKey=mock.Mock(side_effect=OSError("missing key")),
        )
        with mock.patch.dict(os.environ, clean_env, clear=True):
            with mock.patch.object(mod, "os", _OsNameProxy("nt")):
                with mock.patch.object(mod, "_query_windows_known_folder_desktop", return_value=None):
                    with mock.patch.dict(sys.modules, {"winreg": err_winreg}):
                        self.assertEqual(mod.resolve_desktop_dir(), Path.home() / "Desktop")

        # Non-Windows returns None from Win32 helpers and falls back to Path.home() / Desktop
        with mock.patch.dict(os.environ, clean_env, clear=True):
            with mock.patch.object(mod, "os", _OsNameProxy("posix")):
                self.assertIsNone(mod._query_windows_known_folder_desktop())
                self.assertIsNone(mod._query_windows_registry_desktop())
                self.assertEqual(mod.resolve_desktop_dir(), Path.home() / "Desktop")

    @unittest.skipUnless(os.name == "nt", "Windows Desktop smoke test runs on Windows")
    def test_real_windows_resolve_desktop_dir_exists(self) -> None:
        clean_env = {k: v for k, v in os.environ.items() if k != "TWOM_DESKTOP_DIR"}
        with mock.patch.dict(os.environ, clean_env, clear=True):
            desktop = mod.resolve_desktop_dir()
        self.assertTrue(desktop.is_dir(), f"Resolved Windows Desktop does not exist: {desktop}")


class TestUEDiscoveryAndBuildDirs(_PlainFixtureBase):
    def _clean_env(self, **extra: str) -> dict[str, str]:
        strip = {
            "UE_ROOT",
            "UE_UAT",
            "TWOM_WIN_MIRROR_DIR",
            "TWOM_UE_DDC_DIR",
            "ProgramData",
            "PROGRAMDATA",
            "ProgramFiles",
            "ProgramW6432",
            "ProgramFiles(x86)",
        }
        base = {
            k: v
            for k, v in os.environ.items()
            if k not in strip and k.casefold() != "ue-localdatacachepath"
        }
        base.update(extra)
        return base

    def test_cli_and_env_ue_resolution(self) -> None:
        ue = _make_fake_ue(self.root, "5.8")
        res_root = mod.resolve_ue_installation(self.repo, ue_root_override=ue["ueRoot"])
        self.assertEqual(res_root["source"], "cli")
        self.assertEqual(res_root["uatPath"], ue["uat"].resolve())
        self.assertEqual(res_root["unrealPakPath"], ue["unrealPak"].resolve())

        res_uat = mod.resolve_ue_installation(self.repo, uat_override=ue["uat"])
        self.assertEqual(res_uat["ueRoot"], ue["ueRoot"].resolve())

        custom_uat = self.root / "flat_uat" / "RunUAT.bat"
        custom_uat.parent.mkdir(parents=True)
        custom_uat.write_text("@echo off\r\n", encoding="utf-8")
        res_flat = mod.resolve_ue_installation(self.repo, uat_override=custom_uat)
        self.assertEqual(res_flat["ueRoot"], custom_uat.parent.resolve())

        with self.assertRaisesRegex(FileNotFoundError, "--uat path does not exist"):
            mod.resolve_ue_installation(self.repo, uat_override=self.root / "missing.bat")
        with self.assertRaisesRegex(FileNotFoundError, "RunUAT.bat not found"):
            mod.resolve_ue_installation(self.repo, ue_root_override=self.root / "empty_ue")

        with mock.patch.dict(os.environ, self._clean_env(UE_UAT=str(ue["uat"])), clear=True):
            self.assertEqual(mod.resolve_ue_installation(self.repo)["source"], "env")
        with mock.patch.dict(os.environ, self._clean_env(UE_ROOT=str(ue["ueRoot"])), clear=True):
            self.assertEqual(mod.resolve_ue_installation(self.repo)["source"], "env")

    def test_env_local_chain_repo_main_and_sibling_worktrees(self) -> None:
        assert _SHARED_GIT_REPO is not None
        git_repo = self.root / "git_repo"
        shutil.copytree(_SHARED_GIT_REPO, git_repo)
        ue_cur = _make_fake_ue(self.root / "cur_engine", "5.8")
        ue_main = _make_fake_ue(self.root / "main_engine", "5.8")
        ue_sib = _make_fake_ue(self.root / "sib_engine", "5.8")
        wt_a = self.root / "wt-alpha"
        wt_b = self.root / "wt-beta"
        subprocess.run(["git", "-C", str(git_repo), "worktree", "add", "-q", "-b", "br-a", str(wt_a)], check=True)
        wt_b.mkdir()
        (wt_b / ".env.local").write_text(
            f'UE_ROOT="{ue_sib["ueRoot"].as_posix()}"\nTWOM_UE_DDC_DIR="{(self.root / "sib-ddc").as_posix()}"\n',
            encoding="utf-8",
            newline="\n",
        )

        # Real git worktree list includes git_repo and wt_a
        real_roots = mod.list_git_worktree_roots(wt_a)
        self.assertIn(git_repo.resolve(), [p.resolve() for p in real_roots])
        self.assertIn(wt_a.resolve(), [p.resolve() for p in real_roots])

        # Sibling worktree wt-beta holds .env.local when current (wt-alpha) and main lack it
        with mock.patch.object(mod, "list_git_worktree_roots", return_value=[git_repo, wt_a, wt_b]):
            with mock.patch.dict(os.environ, self._clean_env(), clear=True):
                chain = mod.load_env_local_chain(wt_a)
                self.assertEqual(chain["UE_ROOT"], ue_sib["ueRoot"].as_posix())
                ue_res = mod.resolve_ue_installation(wt_a)
                self.assertEqual(ue_res["source"], "env-local")
                self.assertEqual(ue_res["ueRoot"], ue_sib["ueRoot"])

            # Main worktree beats sibling worktree
            (git_repo / ".env.local").write_text(
                f'UE_ROOT="{ue_main["ueRoot"].as_posix()}"\n', encoding="utf-8", newline="\n"
            )
            with mock.patch.dict(os.environ, self._clean_env(), clear=True):
                self.assertEqual(mod.resolve_ue_installation(wt_a)["ueRoot"], ue_main["ueRoot"])

            # Current repo beats main worktree
            (wt_a / ".env.local").write_text(
                f'UE_ROOT="{ue_cur["ueRoot"].as_posix()}"\n', encoding="utf-8", newline="\n"
            )
            with mock.patch.dict(os.environ, self._clean_env(), clear=True):
                self.assertEqual(mod.resolve_ue_installation(wt_a)["ueRoot"], ue_cur["ueRoot"])
                # Explicit env_local dict path also works
                self.assertEqual(
                    mod.resolve_ue_installation(wt_a, env_local={"UE_ROOT": str(ue_sib["ueRoot"])})["ueRoot"],
                    ue_sib["ueRoot"],
                )

        # git worktree error returns empty list safely
        with mock.patch.object(rel, "run_cmd", side_effect=RuntimeError("git failed")):
            self.assertEqual(mod.list_git_worktree_roots(git_repo), [])

    def test_launcher_manifest_registry_drive_probe_and_not_found(self) -> None:
        ue = _make_fake_ue(self.root / "manifest_ue", "5.8")
        prog_data = self.root / "ProgramData"
        manifest = prog_data / "Epic" / "UnrealEngineLauncher" / "LauncherInstalled.dat"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(
            json.dumps(
                {
                    "InstallationList": [
                        {"AppName": "UE_5.6", "AppVersion": "5.6.0", "InstallLocation": str(self.root / "none")},
                        {"AppName": "UE_5.8", "AppVersion": "5.8.1", "InstallLocation": str(ue["ueRoot"])},
                    ]
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        with mock.patch.dict(os.environ, self._clean_env(ProgramData=str(prog_data)), clear=True):
            res = mod.resolve_ue_installation(self.repo, env_local={})
        self.assertEqual(res["source"], "launcher-manifest")
        self.assertEqual(res["ueRoot"], ue["ueRoot"])

        # Malformed LauncherInstalled.dat returns None safely
        manifest.write_text("{corrupt", encoding="utf-8")
        with mock.patch.dict(os.environ, self._clean_env(ProgramData=str(prog_data)), clear=True):
            self.assertIsNone(mod._probe_ue_from_launcher_manifest("5.8"))

        # Registry HKLM fallback
        ue_reg = _make_fake_ue(self.root / "reg_ue", "5.8")

        class _RegKey:
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

        def _fake_open_hklm(_root: object, subkey: str) -> _RegKey:
            if subkey.endswith(r"Unreal Engine\5.8"):
                return _RegKey()
            raise OSError("missing")

        fake_winreg = SimpleNamespace(
            HKEY_LOCAL_MACHINE="HKLM",
            HKEY_CURRENT_USER="HKCU",
            OpenKey=_fake_open_hklm,
            QueryValueEx=lambda _k, _name: (str(ue_reg["ueRoot"]), 1),
            EnumValue=mock.Mock(side_effect=OSError("end")),
        )
        with mock.patch.dict(os.environ, self._clean_env(), clear=True):
            with mock.patch.object(mod, "os", _OsNameProxy("nt")):
                with mock.patch.dict(sys.modules, {"winreg": fake_winreg}):
                    with mock.patch.object(mod, "_probe_ue_from_launcher_manifest", return_value=None):
                        res_reg = mod.resolve_ue_installation(self.repo, env_local={})
        self.assertEqual(res_reg["source"], "registry")
        self.assertEqual(res_reg["ueRoot"], ue_reg["ueRoot"])

        # Registry HKCU Builds fallback matching by Build.version
        ue_src = _make_fake_ue(self.root / "custom_source_build", "5.8")

        def _fake_open_hkcu(root: object, subkey: str) -> _RegKey:
            if root == "HKCU" and subkey.endswith("Builds"):
                return _RegKey()
            raise OSError("missing")

        def _fake_enum(_k: object, idx: int) -> tuple[str, str, int]:
            if idx == 0:
                return ("{GUID-1234}", str(ue_src["ueRoot"]), 1)
            raise OSError("end")

        fake_winreg_hkcu = SimpleNamespace(
            HKEY_LOCAL_MACHINE="HKLM",
            HKEY_CURRENT_USER="HKCU",
            OpenKey=_fake_open_hkcu,
            QueryValueEx=lambda _k, _n: ("", 1),
            EnumValue=_fake_enum,
        )
        with mock.patch.object(mod, "os", _OsNameProxy("nt")):
            with mock.patch.dict(sys.modules, {"winreg": fake_winreg_hkcu}):
                res_hkcu = mod._probe_ue_from_registry("5.8")
        self.assertIsNotNone(res_hkcu)
        assert res_hkcu is not None
        self.assertEqual(res_hkcu["ueRoot"], ue_src["ueRoot"])

        # Drive probe fallback via ProgramFiles (isolated from real user home)
        fake_home = self.root / "fake_home"
        fake_home.mkdir()
        pf_dir = self.root / "ProgramFilesMock"
        ue_pf = _make_fake_ue(pf_dir / "Epic Games", "5.8")
        with mock.patch.dict(os.environ, self._clean_env(ProgramFiles=str(pf_dir)), clear=True):
            with mock.patch.object(Path, "home", return_value=fake_home):
                with mock.patch.object(mod, "_probe_ue_from_launcher_manifest", return_value=None):
                    with mock.patch.object(mod, "_probe_ue_from_registry", return_value=None):
                        with mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=[]):
                            res_probe = mod.resolve_ue_installation(self.repo, env_local={})
        self.assertEqual(res_probe["source"], "drive-probe")
        self.assertEqual(res_probe["ueRoot"], ue_pf["ueRoot"])

        # _iter_fixed_windows_drives parses bitmask and filters DRIVE_FIXED == 3
        fake_kernel32 = SimpleNamespace(
            GetLogicalDrives=_WinFn(lambda: (1 << 2) | (1 << 3)),
            GetDriveTypeW=_WinFn(lambda root: 3 if root == "C:\\" else 2),
        )
        with mock.patch.object(mod, "os", _OsNameProxy("nt")):
            with mock.patch.object(mod.ctypes, "WinDLL", return_value=fake_kernel32, create=True):
                self.assertEqual(mod._iter_fixed_windows_drives(), ["C:\\"])

        # Not found error when all probes fail
        with mock.patch.dict(os.environ, self._clean_env(), clear=True):
            with mock.patch.object(mod, "_probe_ue_from_launcher_manifest", return_value=None):
                with mock.patch.object(mod, "_probe_ue_from_registry", return_value=None):
                    with mock.patch.object(mod, "_probe_ue_from_standard_dirs", return_value=None):
                        with self.assertRaisesRegex(FileNotFoundError, "Unreal Engine 5.8 .* was not found"):
                            mod.resolve_ue_installation(self.repo, env_local={})

    def test_resolve_build_dirs_and_orchestrator_defaults(self) -> None:
        repo = self._writable_repo()
        mirror_ov = self.root / "custom_mirror"
        ddc_ov = self.root / "custom_ddc"
        stage_ov = self.root / "custom_stage"

        d1 = mod.resolve_build_dirs(
            repo,
            "0.3.0",
            "Shipping",
            env_local={},
            mirror_dir_override=mirror_ov,
            ddc_dir_override=ddc_ov,
            stage_dir_override=stage_ov,
        )
        self.assertEqual(d1["mirrorDir"], mirror_ov.resolve())
        self.assertEqual(d1["ddcDir"], ddc_ov.resolve())
        self.assertEqual(d1["stageDir"], stage_ov.resolve())

        d2 = mod.resolve_build_dirs(repo, "0.3.0", "Development", env_local={}, no_mirror=True)
        self.assertIsNone(d2["mirrorDir"])
        self.assertTrue(str(d2["stageDir"]).endswith("stage-v0.3.0-development"))

        env_ddc = self.root / "env_ddc"
        local_mirror = self.root / "local_mirror"
        with mock.patch.dict(os.environ, self._clean_env(**{"ue-localdatacachepath": str(env_ddc)}), clear=True):
            d3 = mod.resolve_build_dirs(
                repo,
                "0.3.0",
                "Shipping",
                env_local={"TWOM_WIN_MIRROR_DIR": str(local_mirror)},
            )
        self.assertEqual(d3["mirrorDir"], local_mirror.resolve())
        self.assertEqual(d3["ddcDir"], env_ddc.resolve())
        self.assertEqual(d3["stageDir"], (local_mirror.parent / "stage-v0.3.0-shipping").resolve())

        cfg_dir = repo / ".agents"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        cfg_ddc = self.root / "cfg_ddc"
        cfg_lock = self.root / "custom.lock"
        (cfg_dir / "orchestrator.json").write_text(
            json.dumps(
                {
                    "releasePipeline": {"release": {"buildLockFile": str(cfg_lock)}},
                    "verificationPipeline": {"cache": {"ddcDir": str(cfg_ddc)}},
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        fake_home = self.root / "cold_home"
        fake_home.mkdir()
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=[]),
        ):
            d4 = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(d4["ddcDir"], cfg_ddc.resolve())
        self.assertEqual(d4["lockPath"], cfg_lock)

    def test_warm_mirror_and_ddc_auto_discovery_fallbacks(self) -> None:
        repo = self._writable_repo()
        fake_home = self.root / "probe_home"
        fake_home.mkdir()
        drv_a = self.root / "drv_a"
        drv_b = self.root / "drv_b"
        drives = [f"{drv_a}{os.sep}", f"{drv_b}{os.sep}"]

        # 1. Cold fallback when no warm markers exist anywhere -> ~/.t3 defaults
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            cold = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(cold["mirrorDir"], (fake_home / ".t3" / "murim-win64-build" / "mirror").resolve())
        self.assertEqual(cold["ddcDir"], (fake_home / ".t3" / "murim-ue-ddc").resolve())

        # 2. Fixed-drive mirror with .uproject (drv_a) vs receipt (drv_b) + warm sibling DDC
        mirror_a = drv_a / "twom-build" / "mirror"
        mirror_a.mkdir(parents=True)
        (mirror_a / "TheWindsOfMurim.uproject").write_text("{}\n", encoding="utf-8")
        ddc_a = drv_a / "twom-build" / "DDC"
        (ddc_a / "UbaCache").mkdir(parents=True)
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            warm_a = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(warm_a["mirrorDir"], mirror_a.resolve())
        self.assertEqual(warm_a["ddcDir"], ddc_a.resolve())

        # Receipt mirror on drv_b beats .uproject-only mirror on drv_a; warm sibling DDC on drv_b wins
        mirror_b = drv_b / "twom-build" / "mirror"
        receipt_b = mirror_b / rel.RELEASE_RECEIPT_REL
        receipt_b.parent.mkdir(parents=True)
        receipt_b.write_text("{}\n", encoding="utf-8")
        ddc_b = drv_b / "twom-build" / "DDC"
        (ddc_b / "Zen").mkdir(parents=True)
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            warm_b = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(warm_b["mirrorDir"], mirror_b.resolve())
        self.assertEqual(warm_b["ddcDir"], ddc_b.resolve())

        # 3. Warm orchestrator.json DDC beats drive DDC when mirror sibling DDC is absent
        shutil.rmtree(ddc_b)
        cfg_ddc = self.root / "warm_cfg_ddc"
        (cfg_ddc / "Buckets").mkdir(parents=True)
        (repo / ".agents").mkdir(parents=True, exist_ok=True)
        (repo / ".agents" / "orchestrator.json").write_text(
            json.dumps({"verificationPipeline": {"cache": {"ddcDir": str(cfg_ddc)}}}),
            encoding="utf-8",
            newline="\n",
        )
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            warm_cfg = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(warm_cfg["ddcDir"], cfg_ddc.resolve())

        # 4. Cold orchestrator.json DDC falls through to warm fixed-drive DDC (drv_a)
        shutil.rmtree(cfg_ddc)
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            warm_drv_ddc = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(warm_drv_ddc["ddcDir"], ddc_a.resolve())

        # 5. Warm default ~/.t3/murim-win64-build/mirror wins over fixed-drive mirrors
        def_mirror = fake_home / ".t3" / "murim-win64-build" / "mirror"
        def_mirror.mkdir(parents=True)
        (def_mirror / "TheWindsOfMurim.uproject").write_text("{}\n", encoding="utf-8")
        with (
            mock.patch.dict(os.environ, self._clean_env(), clear=True),
            mock.patch.object(Path, "home", return_value=fake_home),
            mock.patch.object(mod, "_iter_fixed_windows_drives", return_value=drives),
        ):
            warm_def = mod.resolve_build_dirs(repo, "0.3.0", "Shipping", env_local={})
        self.assertEqual(warm_def["mirrorDir"], def_mirror.resolve())


class TestDirtyScopeIncrementalAndLfs(_GitFixtureBase):
    def test_game_path_scoped_dirty_check_and_digests(self) -> None:
        sha = mod.get_git_head_sha(self.repo)
        self.assertEqual(sha, self._tpl_sha)
        cook0, stage0 = mod.compute_game_cook_and_stage_digests(self.repo, sha)
        self.assertTrue(cook0)
        self.assertTrue(stage0)

        # Dirty doc/skill/untracked non-game files MUST NOT invalidate cook/stage digests
        (self.repo / "docs" / "notes.md").write_text("# Edited doc\n", encoding="utf-8", newline="\n")
        (self.repo / ".agents" / "skills" / "windows-build").mkdir(parents=True, exist_ok=True)
        (self.repo / ".agents" / "skills" / "windows-build" / "SKILL.md").write_text("# skill\n", encoding="utf-8")
        self.assertEqual(mod.get_dirty_game_paths(self.repo), [])
        cook1, stage1 = mod.compute_game_cook_and_stage_digests(self.repo, sha)
        self.assertEqual((cook1, stage1), (cook0, stage0))

        # Dirty Content/ file invalidates cook/stage digests
        dirty_map = self.repo / "Content" / "Maps" / "NewMap.umap"
        dirty_map.write_bytes(b"DIRTY")
        self.assertEqual(mod.get_dirty_game_paths(self.repo), ["Content/Maps/NewMap.umap"])
        self.assertEqual(mod.compute_game_cook_and_stage_digests(self.repo, sha), ("", ""))
        dirty_map.unlink()

        # Dirty Source/ file invalidates cook/stage digests
        (self.repo / "Source" / "Game.cpp").write_text("// dirty\n", encoding="utf-8", newline="\n")
        self.assertEqual(mod.get_dirty_game_paths(self.repo), ["Source/Game.cpp"])
        self.assertEqual(mod.compute_game_cook_and_stage_digests(self.repo, sha), ("", ""))

        # Staged rename inside Source/ is captured cleanly
        subprocess.run(["git", "-C", str(self.repo), "mv", "Source/Game.cpp", "Source/GameRenamed.cpp"], check=True)
        renamed = mod.get_dirty_game_paths(self.repo)
        self.assertIn("Source/GameRenamed.cpp", renamed)
        self.assertIn("Source/Game.cpp", renamed)

        # Invalid or mismatched SHA returns empty digests
        self.assertEqual(mod.compute_game_cook_and_stage_digests(self.repo, "not-a-sha"), ("", ""))
        self.assertEqual(mod.compute_game_cook_and_stage_digests(self.repo, "0" * 40), ("", ""))

    def test_incremental_plan_warm_reuse_and_invalidation(self) -> None:
        ue = _make_fake_ue(self.root, "5.8")
        sha = mod.get_git_head_sha(self.repo)
        stage_dir = self.root / "stage-v0.3.0-shipping"
        _write_fake_built_binaries(self.repo, "Shipping")
        oplog = self.repo / rel.COOK_STORE_REL
        oplog.parent.mkdir(parents=True, exist_ok=True)
        oplog.write_text("{}\n", encoding="utf-8", newline="\n")
        _populate_valid_package(stage_dir / "Windows", self.repo, "Shipping")

        with mock.patch.object(mod, "compute_game_cook_and_stage_digests", return_value=("cook-d", "stage-d")):
            cold = mod.plan_incremental_windows_build(
                self.repo, self.repo, ue["uat"], sha, "Shipping", dirty_game_paths=[]
            )
            self.assertFalse(cold["hasWarmReceipt"])
            self.assertFalse(cold["skipBuild"])
            self.assertFalse(cold["skipCook"])
            self.assertFalse(cold["fastNonUfsRefresh"])

            mod._persist_clean_build_cache(
                self.repo,
                stage_dir,
                sha,
                "Shipping",
                cold,
                build_mode="uat",
                cook_nonce="nonce-abc",
                dirty_game_paths=[],
            )

            forced = mod.plan_incremental_windows_build(
                self.repo, self.repo, ue["uat"], sha, "Shipping", force_build=True, dirty_game_paths=[]
            )
            self.assertFalse(forced["skipBuild"])
            self.assertFalse(forced["skipCook"])
            self.assertFalse(forced["fastNonUfsRefresh"])

            cleaned = mod.plan_incremental_windows_build(
                self.repo, self.repo, ue["uat"], sha, "Shipping", clean_cook=True, dirty_game_paths=[]
            )
            self.assertTrue(cleaned["skipBuild"])
            self.assertFalse(cleaned["skipCook"])
            self.assertFalse(cleaned["fastNonUfsRefresh"])

            # Warm plan when non-game doc is dirty still keeps fastNonUfsRefresh
            (self.repo / "docs" / "notes.md").write_text("# Dirty doc\n", encoding="utf-8", newline="\n")
            warm = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
            self.assertTrue(warm["hasWarmReceipt"])
            self.assertTrue(warm["noCompileEditor"])
            self.assertTrue(warm["skipBuild"])
            self.assertTrue(warm["skipCook"])
            self.assertTrue(warm["fastNonUfsRefresh"])

        # Real git dirty game path disables skipCook & fastNonUfsRefresh
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MODIFIED")
        dirty_plan = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertFalse(dirty_plan["skipCook"])
        self.assertFalse(dirty_plan["fastNonUfsRefresh"])

        # Stage cache stat mismatch returns False
        cache_root = self.repo / rel.STAGE_CACHE_REL
        self.assertFalse(mod._stage_cache_stat_matches(cache_root, {}))
        self.assertFalse(mod._stage_cache_stat_matches(cache_root, {"manifest": {"a": [1, 1]}, "fileDigests": {"b": "x"}}))
        self.assertFalse(
            mod._stage_cache_stat_matches(
                cache_root,
                {"manifest": {"TheWindsOfMurim/Content/Paks/global.utoc": [999999, 1]}, "fileDigests": {"TheWindsOfMurim/Content/Paks/global.utoc": "x"}},
            )
        )

    def test_git_lfs_preflight_skip_unavailable_clean_and_pull(self) -> None:
        self.assertEqual(
            mod.ensure_git_lfs_pulled(self.repo, skip=True),
            {"skipped": True, "lfsAvailable": None, "pointerCount": 0, "pulled": False},
        )

        # Clean repo with materialized assets: zero git-lfs subprocesses executed
        with (
            mock.patch.object(subprocess, "run", side_effect=AssertionError("unexpected git lfs version")),
            mock.patch.object(rel, "run_cmd", side_effect=AssertionError("unexpected git lfs pull")),
        ):
            res_clean = mod.ensure_git_lfs_pulled(self.repo)
        self.assertEqual(
            res_clean,
            {"skipped": False, "lfsAvailable": True, "pointerCount": 0, "pulled": False, "scanMode": "fast-stat"},
        )

        # Write two unmaterialized Git LFS pointer files under Content/ and Build/
        ptr_body = (
            "version https://git-lfs.github.com/spec/v1\n"
            "oid sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n"
            "size 204800\n"
        )
        (self.repo / "Content" / "Maps" / "Ptr.uasset").write_text(ptr_body, encoding="utf-8", newline="\n")
        (self.repo / "Build" / "Ptr.spc").write_text(ptr_body, encoding="utf-8", newline="\n")

        # When git-lfs is unavailable and pointers exist, fails closed with RuntimeError
        with mock.patch.object(
            subprocess, "run", return_value=subprocess.CompletedProcess(["git"], 1, stdout="", stderr="not a git command")
        ):
            with self.assertRaisesRegex(RuntimeError, "unmaterialized Git LFS pointer"):
                mod.ensure_git_lfs_pulled(self.repo)

        # When git-lfs pull runs but pointers remain unmaterialized, fails closed with RuntimeError
        with (
            mock.patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess(["git"], 0, stdout="git-lfs/3.8.0\n", stderr="")
            ),
            mock.patch.object(
                rel, "run_cmd", return_value=subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "still remain"):
                mod.ensure_git_lfs_pulled(self.repo)

        # When git-lfs pull materializes the pointers, succeeds and reports pulled=True
        cmds_pull: list[list[str]] = []

        def _run_pull(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
            cmds_pull.append(list(cmd))
            (self.repo / "Content" / "Maps" / "Ptr.uasset").write_bytes(b"MATERIALIZED_UASSET_BYTES" * 100)
            (self.repo / "Build" / "Ptr.spc").write_bytes(b"MATERIALIZED_SPC_BYTES" * 100)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with (
            mock.patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess(["git"], 0, stdout="git-lfs/3.8.0\n", stderr="")
            ),
            mock.patch.object(rel, "run_cmd", side_effect=_run_pull),
        ):
            res_pull = mod.ensure_git_lfs_pulled(self.repo)
        self.assertEqual(
            res_pull,
            {"skipped": False, "lfsAvailable": True, "pointerCount": 2, "pulled": True, "scanMode": "fast-stat"},
        )
        self.assertEqual(len(cmds_pull), 1)
        self.assertIn("pull", cmds_pull[0])

    def test_dirty_nonufs_bug_a_cook_safe_cpp_bug_a2_and_receipt_bug_b(self) -> None:
        ue = _make_fake_ue(self.root, "5.8")
        # Add realistic MurimGame/Tests/Core files and commit them
        ui_cpp = self.repo / "Source" / "MurimGame" / "Private" / "UI" / "MurimSettingsModalWidget.cpp"
        ui_cpp.parent.mkdir(parents=True, exist_ok=True)
        ui_cpp.write_text("void ApplySettings() {}\n", encoding="utf-8", newline="\n")
        test_cpp = self.repo / "Source" / "MurimGame" / "Private" / "Tests" / "UI" / "MurimUITests.cpp"
        test_cpp.parent.mkdir(parents=True, exist_ok=True)
        test_cpp.write_text("// ui test\n", encoding="utf-8", newline="\n")
        actor_cpp = self.repo / "Source" / "MurimGame" / "Private" / "World" / "MurimDoorActor.cpp"
        actor_cpp.parent.mkdir(parents=True, exist_ok=True)
        actor_cpp.write_text("void OpenDoor() {}\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "Source"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "add murim sources"], check=True, capture_output=True)
        sha = mod.get_git_head_sha(self.repo)

        stage_dir = self.root / "stage-bugs"
        _write_fake_built_binaries(self.repo, "Shipping")
        oplog = self.repo / rel.COOK_STORE_REL
        oplog.parent.mkdir(parents=True, exist_ok=True)
        oplog.write_text("{}\n", encoding="utf-8", newline="\n")
        _populate_valid_package(stage_dir / "Windows", self.repo, "Shipping")

        cold = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping", dirty_game_paths=[])
        mod._persist_clean_build_cache(
            self.repo, stage_dir, sha, "Shipping", cold, build_mode="uat", cook_nonce="nonce-clean", dirty_game_paths=[]
        )

        # Bug A: Uncommitted NonUFS JSON edit keeps skipBuild, skipCook, and fastNonUfsRefresh=True
        atmo = self.repo / "Content" / "Data" / "Crossings" / "Atmosphere.json"
        orig_atmo = atmo.read_text(encoding="utf-8")
        atmo.write_text('{"schemaVersion": 1, "preset": "dusk"}\n', encoding="utf-8", newline="\n")
        plan_a = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertTrue(plan_a["skipBuild"])
        self.assertTrue(plan_a["skipCook"])
        self.assertTrue(plan_a["fastNonUfsRefresh"])
        atmo.write_text(orig_atmo, encoding="utf-8", newline="\n")

        # Shipping test-only edit skips BOTH Shipping build and cook
        orig_test = test_cpp.read_text(encoding="utf-8")
        test_cpp.write_text("// updated ui test\n", encoding="utf-8", newline="\n")
        plan_test_ship = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertTrue(plan_test_ship["skipBuild"])
        self.assertTrue(plan_test_ship["skipCook"])
        self.assertTrue(plan_test_ship["fastNonUfsRefresh"])
        test_cpp.write_text(orig_test, encoding="utf-8", newline="\n")

        # Bug A2: Uncommitted pure runtime cook-safe .cpp edit skips Cook + Editor and enables fastBinaryStageRefresh
        orig_ui = ui_cpp.read_text(encoding="utf-8")
        ui_cpp.write_text("void ApplySettings() { int x = 2; (void)x; }\n", encoding="utf-8", newline="\n")
        plan_a2 = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertFalse(plan_a2["skipBuild"])
        self.assertTrue(plan_a2["noCompileEditor"])
        self.assertTrue(plan_a2["skipCook"])
        self.assertTrue(plan_a2["fastBinaryStageRefresh"])

        # Adding a cook-sensitive token (UPROPERTY / CreateDefaultSubobject / WITH_EDITOR) fails closed to Cook
        ui_cpp.write_text("void ApplySettings() { CreateDefaultSubobject<UObject>(TEXT(\"A\")); }\n", encoding="utf-8", newline="\n")
        plan_fail_closed = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertFalse(plan_fail_closed["skipCook"])
        ui_cpp.write_text(orig_ui, encoding="utf-8", newline="\n")

        # Map-instantiated actor .cpp always fails closed to Cook
        orig_actor = actor_cpp.read_text(encoding="utf-8")
        actor_cpp.write_text("void OpenDoor() { int y = 1; (void)y; }\n", encoding="utf-8", newline="\n")
        plan_actor = mod.plan_incremental_windows_build(self.repo, self.repo, ue["uat"], sha, "Shipping")
        self.assertFalse(plan_actor["skipCook"])
        actor_cpp.write_text(orig_actor, encoding="utf-8", newline="\n")

        # Bug B: Selective receipt invalidation preserves binary + stageCacheMeta across dirty Content/ cook
        receipt_before = rel._load_build_receipt(self.repo)
        rel.invalidate_receipt_fields(self.repo, receipt_before, clear_cook=True, clear_binary=False, clear_editor=False)
        plan_after_dirty = mod.plan_incremental_windows_build(
            self.repo, self.repo, ue["uat"], sha, "Shipping", dirty_game_paths=[]
        )
        self.assertTrue(plan_after_dirty["skipBuild"])
        self.assertTrue(plan_after_dirty["noCompileEditor"])
        self.assertFalse(plan_after_dirty["skipCook"])
        reloaded = rel._load_build_receipt(self.repo)
        self.assertTrue(bool(reloaded.get("stageCacheMeta")))


class TestRunUatLoggedAndHelpers(_PlainFixtureBase):
    def test_run_uat_logged_retries_ubt_lock_and_raises_on_compile_error(self) -> None:
        ue = _make_fake_ue(self.root, "5.8")
        project = self.repo / "TheWindsOfMurim.uproject"
        stage_dir = self.root / "stage-logged"
        log_path = self.root / "logs" / "build.log"
        ddc_dir = self.root / "ddc"

        attempts = {"n": 0}
        sleeps: list[float] = []

        def _flaky_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            attempts["n"] += 1
            handle = kwargs["stdout"]
            assert isinstance(handle, io.TextIOBase)
            if attempts["n"] == 1:
                handle.write("A conflicting instance of UnrealBuildTool is already running.\n")
                return subprocess.CompletedProcess(cmd, 6)
            handle.write("BUILD SUCCESSFUL\n")
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(rel, "ensure_uba_cache_service", return_value=""):
            with mock.patch.object(subprocess, "run", side_effect=_flaky_run):
                with mock.patch.object(mod.time, "sleep", side_effect=lambda s: sleeps.append(s)):
                    dur = mod.run_uat_logged(
                        ue["uat"],
                        project,
                        stage_dir,
                        "Win64",
                        "Shipping",
                        ddc_dir,
                        log_path,
                        max_retries=2,
                        retry_delay_sec=3.0,
                    )
        self.assertGreaterEqual(dur, 0.0)
        self.assertEqual(attempts["n"], 2)
        self.assertEqual(sleeps, [3.0])
        self.assertIn("BUILD SUCCESSFUL", log_path.read_text(encoding="utf-8"))

        def _fail_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            handle = kwargs["stdout"]
            assert isinstance(handle, io.TextIOBase)
            handle.write("Source/Game.cpp(12): error C2065: undeclared\n")
            return subprocess.CompletedProcess(cmd, 6)

        with mock.patch.object(rel, "ensure_uba_cache_service", return_value=""):
            with mock.patch.object(subprocess, "run", side_effect=_fail_run):
                with self.assertRaisesRegex(rel.CommandError, "error C2065"):
                    mod.run_uat_logged(
                        ue["uat"],
                        project,
                        stage_dir,
                        "Win64",
                        "Shipping",
                        ddc_dir,
                        log_path,
                        max_retries=2,
                        retry_delay_sec=1.0,
                    )

    def test_safe_rmtree_clears_readonly_files(self) -> None:
        ro_dir = self.root / "ro_tree"
        ro_dir.mkdir()
        ro_file = ro_dir / "locked.txt"
        ro_file.write_text("ro", encoding="utf-8")
        os.chmod(ro_file, stat.S_IREAD)
        mod._safe_rmtree(ro_dir)
        self.assertFalse(ro_dir.exists())

    @unittest.skipUnless(os.name == "nt", "Windows .bat quoting check runs on Windows")
    def test_run_uat_logged_windows_bat_with_spaces(self) -> None:
        fake_uat = self.root / "Epic Games" / "UE_5.8" / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\r\necho ARGS=%*\r\necho DDC=%UE-LocalDataCachePath%\r\nexit /b 0\r\n", encoding="utf-8")
        project = self.repo / "TheWindsOfMurim.uproject"
        stage_dir = self.root / "stage space"
        ddc_dir = self.root / "ddc space"
        log_path = self.root / "logs" / "win-space.log"

        with mock.patch.dict(os.environ, {"ue-localdatacachepath": "stale"}, clear=False):
            with mock.patch.object(rel, "ensure_uba_cache_service", return_value=""):
                dur = mod.run_uat_logged(
                    fake_uat, project, stage_dir, "Win64", "Shipping", ddc_dir, log_path, max_retries=0, cook_process_count=1
                )
        self.assertGreaterEqual(dur, 0.0)
        log_txt = log_path.read_text(encoding="utf-8")
        self.assertIn("-ubtargs=-AllCores -EnableUHTInputCache", log_txt)
        self.assertIn("-NoDebugInfo -NoLinkerDebugInfo", log_txt)
        self.assertIn(f"DDC={str(ddc_dir).replace('/', chr(92))}", log_txt)


class TestVerifyPackagedBuild(_PlainFixtureBase):
    def setUp(self) -> None:
        super().setUp()
        self.ue = _make_fake_ue(self.root, "5.8")
        self.pkg = _populate_valid_package(self.root / "pkg_valid", self.repo, "Shipping")

    def test_verify_happy_path_and_missing_root(self) -> None:
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(rep["passed"], rep["errors"])
        self.assertTrue(rep["noticesPassed"])
        self.assertEqual(rep["pdbCount"], 0)
        self.assertEqual(rep["crossingsJsonCount"], 2)
        self.assertTrue(rep["containerCheck"]["checked"])
        self.assertEqual(rep["containerCheck"]["missingAssets"], [])
        self.assertEqual(rep["containerCheck"]["forbiddenAssets"], [])

        missing_rep = mod.verify_packaged_build(self.root / "nonexistent", self.repo, "Shipping")
        self.assertFalse(missing_rep["passed"])
        self.assertTrue(any("not found" in e for e in missing_rep["errors"]))

    def test_verify_missing_and_empty_required_files(self) -> None:
        (self.pkg / "TheWindsOfMurim.exe").unlink()
        (self.pkg / "TheWindsOfMurim" / "Content" / "Paks" / "TheWindsOfMurim-Windows.ucas").write_bytes(b"")
        (self.pkg / "TheWindsOfMurim" / "Content" / "Paks" / "global.utoc").unlink()
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertFalse(rep["passed"])
        joined = "\n".join(rep["errors"])
        self.assertIn("Missing required packaged file: TheWindsOfMurim.exe", joined)
        self.assertIn("Required packaged file is empty: TheWindsOfMurim/Content/Paks/TheWindsOfMurim-Windows.ucas", joined)
        self.assertIn("Missing required packaged file: TheWindsOfMurim/Content/Paks/global.utoc", joined)

    def test_verify_pdb_fails_in_shipping_and_allowed_in_development(self) -> None:
        (self.pkg / "Engine" / "stray.pdb").write_bytes(b"PDB")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep_ship = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertFalse(rep_ship["passed"])
        self.assertEqual(rep_ship["pdbCount"], 1)
        self.assertTrue(any(".pdb" in e for e in rep_ship["errors"]))

        dev_pkg = _populate_valid_package(self.root / "pkg_dev", self.repo, "Development")
        (dev_pkg / "Engine" / "symbols.pdb").write_bytes(b"PDB")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep_dev = mod.verify_packaged_build(dev_pkg, self.repo, "Development", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(rep_dev["passed"], rep_dev["errors"])
        self.assertEqual(rep_dev["pdbCount"], 1)

    def test_verify_notices_missing_empty_corrupt_and_missing_tokens(self) -> None:
        (self.pkg / "NOTICES.txt").write_bytes(b"\xff\xfe\x00bad-utf8")
        (self.pkg / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt").write_text("", encoding="utf-8")
        (self.pkg / "ThirdPartyNotices" / "MurimDisplay-OFL-1.1.txt").unlink()
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertFalse(rep["passed"])
        self.assertFalse(rep["noticesPassed"])
        joined = "\n".join(rep["errors"])
        self.assertIn("Invalid UTF-8", joined)
        self.assertIn("Notice file is empty", joined)
        self.assertIn("Missing required notice file", joined)

        (self.pkg / "NOTICES.txt").write_text(_canonical_ofl("Missing font credits"), encoding="utf-8", newline="\n")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep2 = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(any("missing required token 'FreeType'" in e for e in rep2["errors"]))

    def test_verify_crossings_data_mismatches(self) -> None:
        repo = self._writable_repo()
        pkg_cross = self.pkg / "TheWindsOfMurim" / "Content" / "Data" / "Crossings"
        (pkg_cross / "Atmosphere.json").write_text('{"tampered": true}\n', encoding="utf-8", newline="\n")
        (pkg_cross / "Districts.json").unlink()
        (pkg_cross / "Extra.json").write_text("{}\n", encoding="utf-8", newline="\n")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep = mod.verify_packaged_build(self.pkg, repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertFalse(rep["passed"])
        joined = "\n".join(rep["errors"])
        self.assertIn("SHA-256 mismatch", joined)
        self.assertIn("missing 1 file(s)", joined)
        self.assertIn("unexpected file(s)", joined)

        shutil.rmtree(pkg_cross)
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep_no_pkg = mod.verify_packaged_build(self.pkg, repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(any("Packaged Crossings data directory missing" in e for e in rep_no_pkg["errors"]))

        (repo / "Content" / "Data" / "Crossings" / "Atmosphere.json").unlink()
        (repo / "Content" / "Data" / "Crossings" / "Districts.json").write_text("", encoding="utf-8")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep_src = mod.verify_packaged_build(self.pkg, repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        joined_src = "\n".join(rep_src["errors"])
        self.assertIn("Atmosphere.json is missing", joined_src)
        self.assertIn("are empty", joined_src)

        shutil.rmtree(repo / "Content" / "Data" / "Crossings")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rep_nosrc = mod.verify_packaged_build(self.pkg, repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(any("Source Crossings data directory missing" in e for e in rep_nosrc["errors"]))

    def test_verify_unrealpak_missing_required_forbidden_legacy_and_tool_errors(self) -> None:
        bad_csv = _fake_unrealpak_csv_lines(
            omit={"Maps/L_ShuangjinCrossings"},
            extra=["Maps/L_Shuangjin"],
        )
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner(bad_csv)):
            rep = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["containerCheck"]["missingAssets"], ["Maps/L_ShuangjinCrossings"])
        self.assertEqual(rep["containerCheck"]["forbiddenAssets"], ["Maps/L_Shuangjin"])
        joined = "\n".join(rep["errors"])
        self.assertIn("missing required asset(s)", joined)
        self.assertIn("forbidden legacy asset(s)", joined)

        rep_nopak = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=None)
        self.assertFalse(rep_nopak["passed"])
        self.assertTrue(any("UnrealPak.exe not found" in e for e in rep_nopak["errors"]))

        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner(fail=True)):
            rep_fail = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(any("UnrealPak -ListContainer failed" in e for e in rep_fail["errors"]))

        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner(write_csv=False)):
            rep_nocsv = mod.verify_packaged_build(self.pkg, self.repo, "Shipping", unreal_pak=self.ue["unrealPak"])
        self.assertTrue(any("did not produce a container CSV" in e for e in rep_nocsv["errors"]))


class TestDeployToDesktop(_PlainFixtureBase):
    def setUp(self) -> None:
        super().setUp()
        self.desktop = self.root / "Desktop"
        self.staged = _populate_valid_package(self.root / "staged" / "Windows", self.repo, "Shipping")

    def test_fresh_copy_and_clean_replacement(self) -> None:
        # First call exercises real robocopy on Windows (or copytree elsewhere)
        res1 = mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        target = Path(res1["targetDir"])
        self.assertEqual(target, self.desktop / "TheWindsOfMurim-v0.3.0-win64")
        self.assertFalse(res1["replacedExisting"])
        self.assertTrue((target / "TheWindsOfMurim.exe").is_file())
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

        # Second call tests replacement + shutil.copytree fallback
        (target / "old_marker.txt").write_text("old", encoding="utf-8")
        (self.staged / "new_marker.txt").write_text("new", encoding="utf-8")
        with mock.patch.object(shutil, "which", return_value=None):
            res2 = mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertTrue(res2["replacedExisting"])
        self.assertTrue((target / "new_marker.txt").is_file())
        self.assertFalse((target / "old_marker.txt").exists())
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

    def test_empty_stage_integrity_mismatch_and_pdb_rejection_preserve_existing(self) -> None:
        empty_stage = self.root / "empty_stage"
        empty_stage.mkdir()
        with self.assertRaisesRegex(RuntimeError, "empty"):
            mod.deploy_to_desktop(empty_stage, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")

        existing = self.desktop / "TheWindsOfMurim-v0.3.0-win64"
        existing.mkdir(parents=True)
        (existing / "keep.txt").write_text("keep-me", encoding="utf-8")

        def _incomplete_copy(_src: Path, dst: Path) -> None:
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "only_one.txt").write_text("partial", encoding="utf-8")

        with mock.patch.object(mod, "_copy_tree_fast", side_effect=_incomplete_copy):
            with self.assertRaisesRegex(RuntimeError, "integrity mismatch"):
                mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertEqual((existing / "keep.txt").read_text(encoding="utf-8"), "keep-me")
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

        (self.staged / "Engine" / "bad.pdb").write_bytes(b"PDB")
        with mock.patch.object(shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, r"\.pdb"):
                mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertEqual((existing / "keep.txt").read_text(encoding="utf-8"), "keep-me")
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

    def test_permission_error_on_rename_rolls_back_and_surfaces_actionable_error(self) -> None:
        existing = self.desktop / "TheWindsOfMurim-v0.3.0-win64"
        existing.mkdir(parents=True)
        (existing / "sentinel.txt").write_text("live-build", encoding="utf-8")
        real_rename = Path.rename

        def _fail_first_rename(self_p: Path, dst: Path) -> Path:
            if self_p == existing:
                raise PermissionError("Access is denied: TheWindsOfMurim.exe running")
            return real_rename(self_p, dst)

        with mock.patch.object(shutil, "which", return_value=None):
            with mock.patch.object(Path, "rename", _fail_first_rename):
                with self.assertRaisesRegex(RuntimeError, "Close any running TheWindsOfMurim"):
                    mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertEqual((existing / "sentinel.txt").read_text(encoding="utf-8"), "live-build")
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

        def _fail_second_rename(self_p: Path, dst: Path) -> Path:
            if ".staging-" in self_p.name and dst == existing:
                raise PermissionError("Locked during swap")
            return real_rename(self_p, dst)

        with mock.patch.object(shutil, "which", return_value=None):
            with mock.patch.object(Path, "rename", _fail_second_rename):
                with self.assertRaisesRegex(RuntimeError, "Close any running TheWindsOfMurim"):
                    mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertEqual((existing / "sentinel.txt").read_text(encoding="utf-8"), "live-build")
        self.assertEqual([p.name for p in self.desktop.iterdir()], ["TheWindsOfMurim-v0.3.0-win64"])

        real_rmtree = mod._safe_rmtree

        def _fail_backup_rm(path: Path, retries: int = 3) -> None:
            if ".old-" in path.name:
                raise PermissionError("locked backup")
            real_rmtree(path, retries=retries)

        with mock.patch.object(shutil, "which", return_value=None):
            with mock.patch.object(mod, "_safe_rmtree", side_effect=_fail_backup_rm):
                res = mod.deploy_to_desktop(self.staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping")
        self.assertIn("staleBackupDir", res)
        self.assertTrue(Path(res["staleBackupDir"]).exists())


class TestWindowsBuildCli(_PlainFixtureBase):
    COPY_REPO = True
    def setUp(self) -> None:
        super().setUp()
        self.ue = _make_fake_ue(self.root, "5.8")
        self.desktop = self.root / "Desktop"
        self.mirror = self.root / "work" / "mirror"
        self.ddc = self.root / "work" / "ddc"
        self.stage = self.root / "work" / "stage-v0.3.0-shipping"
        cfg_dir = self.repo / ".agents"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "orchestrator.json").write_text(
            json.dumps({"releasePipeline": {"release": {"buildLockFile": str(self.root / "build.lock")}}}),
            encoding="utf-8",
            newline="\n",
        )

    def _fast_git_mocks(self) -> contextlib.ExitStack:
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(mod, "load_env_local_chain", return_value={}))
        stack.enter_context(mock.patch.object(mod, "get_git_head_sha", return_value=_SHARED_GIT_SHA))
        stack.enter_context(mock.patch.object(mod, "get_dirty_game_paths", return_value=[]))
        stack.enter_context(
            mock.patch.object(mod, "compute_game_cook_and_stage_digests", return_value=("cook-d1", "stage-d1"))
        )
        return stack

    def _common_cli_args(self, subcmd: str, *extra: str) -> list[str]:
        return [
            subcmd,
            "--repo", str(self.repo),
            "--desktop", str(self.desktop),
            "--ue-root", str(self.ue["ueRoot"]),
            "--mirror-dir", str(self.mirror),
            "--ddc-dir", str(self.ddc),
            "--stage-dir", str(self.stage),
            *extra,
        ]

    def test_plan_cli_json_text_and_not_ready_states(self) -> None:
        base_argv = self._common_cli_args("plan")
        with self._fast_git_mocks(), mock.patch.object(mod, "os", _OsNameProxy("nt")):
            rc, out, err = _run_cli(base_argv)
        self.assertEqual(rc, 0, msg=err)
        payload = json.loads(out)
        self.assertTrue(payload["ready"])
        self.assertEqual(payload["version"], "0.3.0")
        self.assertEqual(payload["commitSha"], _SHARED_GIT_SHA)
        self.assertFalse(payload["gamePathsDirty"])
        self.assertEqual(payload["folderName"], "TheWindsOfMurim-v0.3.0-win64")

        with self._fast_git_mocks(), mock.patch.object(mod, "os", _OsNameProxy("nt")):
            rc_t, out_t, _ = _run_cli([*base_argv, "--format", "text"])
        self.assertEqual(rc_t, 0)
        self.assertIn("Windows Build Plan (READY)", out_t)

        # Non-Windows + version mismatch + missing UnrealPak -> ready=False with missingPrerequisites
        (self.repo / "VERSION").write_text("0.3.9\n", encoding="utf-8", newline="\n")
        self.ue["unrealPak"].unlink()
        with self._fast_git_mocks(), mock.patch.object(mod, "os", _OsNameProxy("posix")):
            rc_bad, out_bad, err_bad = _run_cli([*base_argv, "--format", "text"])
        self.assertEqual(rc_bad, 0, msg=err_bad)
        self.assertIn("NOT READY", out_bad)
        self.assertIn("Missing prerequisites", out_bad)
        self.assertIn("require a Windows host", out_bad)
        self.assertIn("Version mismatch", out_bad)
        self.assertIn("UnrealPak.exe not found", out_bad)

        rc_miss, _, err_miss = _run_cli(["plan", "--repo", str(self.root / "no-such-repo")])
        self.assertEqual(rc_miss, 1)
        self.assertIn("Repository root not found", err_miss)

    def _run_mocked_build(
        self,
        argv: list[str],
        fake_sync: object,
        fake_uat: object,
        *,
        csv_text: str | None = None,
    ) -> tuple[int, str, str]:
        with (
            self._fast_git_mocks(),
            mock.patch.object(mod, "os", _OsNameProxy("nt")),
            mock.patch.object(shutil, "which", return_value=None),
            mock.patch.object(rel, "sync_windows_mirror", side_effect=fake_sync),
            mock.patch.object(mod, "run_uat_logged", side_effect=fake_uat),
            mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner(csv_text)),
        ):
            return _run_cli(argv)

    def test_build_cli_full_warm_zip_dev_and_failure_guards(self) -> None:
        uat_calls: list[dict[str, object]] = []

        def _fake_uat_logged(
            uat_path, project_file, stage_dir, platform, client_config, ddc_dir, log_path, **kwargs
        ) -> float:
            uat_calls.append({"config": client_config, **kwargs})
            proj_root = project_file.parent
            _write_fake_built_binaries(proj_root, client_config)
            oplog = proj_root / rel.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            oplog.write_text("{}\n", encoding="utf-8", newline="\n")
            win = _populate_valid_package(stage_dir / "Windows", self.repo, client_config)
            (win / "Manifest_NonUFSFiles_Win64.txt").write_text(
                "TheWindsOfMurim/Build/Notices/NOTICES.txt\t2026-01-01T00:00:00.000Z\n",
                encoding="utf-8",
                newline="\n",
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("BUILD SUCCESSFUL\n", encoding="utf-8", newline="\n")
            return 0.42

        def _fake_sync(src: Path, dst: Path, ddc: Path | None) -> None:
            if ddc is not None:
                ddc.mkdir(parents=True, exist_ok=True)
            dst.mkdir(parents=True, exist_ok=True)
            for rel_name in ("VERSION", "TheWindsOfMurim.uproject"):
                shutil.copy2(src / rel_name, dst / rel_name)
            for folder in ("Config", "Build", "Content", "Source"):
                dst_f = dst / folder
                if dst_f.exists():
                    shutil.rmtree(dst_f)
                shutil.copytree(src / folder, dst_f)

        log_file = self.root / "custom.log"
        build_argv = self._common_cli_args("build", "--skip-lfs-pull", "--zip", "--log-file", str(log_file))

        # 1. Cold Shipping build + --zip
        rc1, out1, err1 = self._run_mocked_build(build_argv, _fake_sync, _fake_uat_logged)
        self.assertEqual(rc1, 0, msg=err1)
        data1 = json.loads(out1)
        self.assertEqual(data1["buildMode"], "uat")
        self.assertTrue(data1["verification"]["passed"])
        self.assertTrue(Path(data1["launcherExe"]).is_file())
        self.assertTrue(Path(data1["zipPath"]).is_file())
        self.assertTrue(Path(data1["zipSha256Path"]).is_file())
        expected_sha = hashlib.sha256(Path(data1["zipPath"]).read_bytes()).hexdigest()
        self.assertEqual(data1["zipSha256"], expected_sha)
        with zipfile.ZipFile(data1["zipPath"], "r") as zf:
            self.assertIn("TheWindsOfMurim-v0.3.0-win64/TheWindsOfMurim.exe", zf.namelist())

        # 2. Warm second run with dirty doc -> triggers fast_nonufs_stage_refresh without calling UAT
        (self.repo / "docs" / "notes.md").write_text("# Doc edit only\n", encoding="utf-8", newline="\n")
        rc2, out2, err2 = self._run_mocked_build([*build_argv, "--format", "text"], _fake_sync, _fake_uat_logged)
        self.assertEqual(rc2, 0, msg=err2)
        self.assertEqual(len(uat_calls), 1)
        self.assertIn("fast_nonufs_stage_refresh", out2)
        self.assertIn("ZIP archive:", out2)

        # 3. Verification failure leaves existing Desktop folder untouched and exits 1
        existing_launcher = Path(data1["launcherExe"])
        existing_launcher.write_bytes(b"KEEP-GOOD-BUILD")
        bad_csv = _fake_unrealpak_csv_lines(extra=["Maps/L_Shuangjin"])
        rc_vfail, _, err_vfail = self._run_mocked_build(build_argv, _fake_sync, _fake_uat_logged, csv_text=bad_csv)
        self.assertEqual(rc_vfail, 1)
        self.assertIn("Staged build verification failed", err_vfail)
        self.assertEqual(existing_launcher.read_bytes(), b"KEEP-GOOD-BUILD")

        # 4. Development build with --no-mirror and --skip-verify
        dev_argv = [
            "build",
            "--repo",
            str(self.repo),
            "--config",
            "Development",
            "--desktop",
            str(self.desktop),
            "--ue-root",
            str(self.ue["ueRoot"]),
            "--ddc-dir",
            str(self.ddc),
            "--stage-dir",
            str(self.root / "work" / "stage-dev"),
            "--no-mirror",
            "--skip-lfs-pull",
            "--skip-verify",
        ]
        rc_dev, out_dev, err_dev = self._run_mocked_build(dev_argv, _fake_sync, _fake_uat_logged)
        self.assertEqual(rc_dev, 0, msg=err_dev)
        dev_data = json.loads(out_dev)
        self.assertIsNone(dev_data["mirrorDir"])
        self.assertEqual(dev_data["folderName"], "TheWindsOfMurim-v0.3.0-win64-dev")
        self.assertTrue(dev_data["verification"]["skipped"])

        # 5. Non-Windows host rejection
        with mock.patch.object(mod, "os", _OsNameProxy("posix")):
            rc_posix, _, err_posix = _run_cli(dev_argv)
        self.assertEqual(rc_posix, 1)
        self.assertIn("require a Windows host", err_posix)

    def test_verify_cli_explicit_default_and_text_format(self) -> None:
        target = _populate_valid_package(self.desktop / "TheWindsOfMurim-v0.3.0-win64", self.repo, "Shipping")
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rc, out, err = _run_cli(
                [
                    "verify",
                    "--repo",
                    str(self.repo),
                    "--target",
                    str(target),
                    "--ue-root",
                    str(self.ue["ueRoot"]),
                ]
            )
        self.assertEqual(rc, 0, msg=err)
        payload = json.loads(out)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["command"], "verify")

        with mock.patch.dict(os.environ, {"TWOM_DESKTOP_DIR": str(self.desktop)}, clear=False):
            with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
                rc_def, out_def, _ = _run_cli(
                    ["verify", "--repo", str(self.repo), "--ue-root", str(self.ue["ueRoot"]), "--format", "text"]
                )
        self.assertEqual(rc_def, 0)
        self.assertIn("Windows Build Verification (PASS)", out_def)

        (target / "TheWindsOfMurim.exe").unlink()
        with mock.patch.object(rel, "run_cmd", side_effect=_make_fake_unrealpak_runner()):
            rc_fail, out_fail, _ = _run_cli(
                [
                    "verify",
                    "--repo",
                    str(self.repo),
                    "--target",
                    str(target),
                    "--ue-root",
                    str(self.ue["ueRoot"]),
                    "--format",
                    "text",
                ]
            )
        self.assertEqual(rc_fail, 1)
        self.assertIn("Windows Build Verification (FAIL)", out_fail)
        self.assertIn("ERROR:", out_fail)

    @unittest.skipUnless(os.name == "nt", "PowerShell 5.1 invocation test runs on Windows")
    def test_real_powershell_plan_invocation(self) -> None:
        assert _SHARED_GIT_REPO is not None
        ps_cmd = (
            f"& '{sys.executable}' -B '{SCRIPTS_DIR / 'windows_build.py'}' plan "
            f"--repo '{_SHARED_GIT_REPO}' --desktop '{self.desktop}' --ue-root '{self.ue['ueRoot']}' "
            f"--mirror-dir '{self.mirror}' --ddc-dir '{self.ddc}' --format json"
        )
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        parsed = json.loads(res.stdout)
        self.assertEqual((parsed["command"], parsed["ready"], parsed["version"]), ("plan", True, "0.3.0"))

    def test_deploy_to_desktop_hardlink_reuse_and_atomic_swap(self) -> None:
        staged = _populate_valid_package(self.root / "staged_hl" / "Windows", self.repo, "Shipping")
        manifest_path = self.root / "deploy-manifests" / "desk.json"
        paks = staged / "TheWindsOfMurim" / "Content" / "Paks"
        ucas_rel = "TheWindsOfMurim/Content/Paks/TheWindsOfMurim-Windows.ucas"
        bin_rel = mod.expected_game_binary_rel("Shipping")
        digests1 = rel._hash_stage_files_parallel([(ucas_rel, paks / "TheWindsOfMurim-Windows.ucas"), (bin_rel, staged / bin_rel)])

        res1 = mod.deploy_to_desktop(
            staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping", manifest_path=manifest_path, staged_digests=digests1
        )
        self.assertEqual(res1["hardlinkedFiles"], 0)
        target = Path(res1["targetDir"])
        ucas_ino_before = (target / ucas_rel).stat().st_ino

        # Modify only the game binary; .ucas stays byte-identical and MUST be reused via hardlink!
        (staged / bin_rel).write_bytes(b"MZ-NEW-GAME-BIN-V2")
        digests2 = {
            ucas_rel: digests1[ucas_rel],
            bin_rel: rel._hash_stage_files_parallel([(bin_rel, staged / bin_rel)])[bin_rel],
        }
        res2 = mod.deploy_to_desktop(
            staged, self.desktop, "TheWindsOfMurim-v0.3.0-win64", "Shipping", manifest_path=manifest_path, staged_digests=digests2
        )
        self.assertGreaterEqual(res2["hardlinkedFiles"], 1)
        ucas_st_after = (target / ucas_rel).stat()
        self.assertEqual(ucas_st_after.st_ino, ucas_ino_before)
        self.assertEqual(ucas_st_after.st_nlink, 1)
        self.assertEqual((target / bin_rel).read_bytes(), b"MZ-NEW-GAME-BIN-V2")

    def test_direct_ubt_fast_stage_and_pipelined_build_cook_stage(self) -> None:
        # Add fake UE direct tools (dotnet.exe, UnrealBuildTool.dll, UnrealEditor-Cmd.exe)
        ue_root = self.ue["ueRoot"]
        dotnet_exe = ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64" / "dotnet.exe"
        dotnet_exe.parent.mkdir(parents=True, exist_ok=True)
        dotnet_exe.write_bytes(b"MZ-DOTNET")
        ubt_dll = ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll"
        ubt_dll.parent.mkdir(parents=True, exist_ok=True)
        ubt_dll.write_bytes(b"DLL")
        editor_cmd = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
        editor_cmd.parent.mkdir(parents=True, exist_ok=True)
        editor_cmd.write_bytes(b"MZ-ED")

        proj_root = self.repo
        _write_fake_built_binaries(proj_root, "Shipping")
        oplog = proj_root / rel.COOK_STORE_REL
        oplog.parent.mkdir(parents=True, exist_ok=True)
        oplog.write_text("{}\n", encoding="utf-8", newline="\n")
        win = _populate_valid_package(self.stage / "Windows", self.repo, "Shipping")
        (win / "Manifest_NonUFSFiles_Win64.txt").write_text(
            f"{mod.expected_game_binary_rel('Shipping')}\t2026-01-01T00:00:00.000Z\n"
            "TheWindsOfMurim/Build/Notices/NOTICES.txt\t2026-01-01T00:00:00.000Z\n",
            encoding="utf-8",
            newline="\n",
        )
        # Seed warm receipt for direct UBT fast stage refresh
        with self._fast_git_mocks():
            cold_plan = mod.plan_incremental_windows_build(
                self.repo, proj_root, self.ue["uat"], _SHARED_GIT_SHA, "Shipping", dirty_game_paths=[]
            )
            mod._persist_clean_build_cache(
                proj_root, self.stage, _SHARED_GIT_SHA, "Shipping", cold_plan, build_mode="uat", cook_nonce="n1", dirty_game_paths=[]
            )

        # 1. Direct UBT + Fast Binary Stage Refresh (skipCook=True, skipBuild=False)
        seen_subprocs: list[list[str]] = []

        def _fake_subproc_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            seen_subprocs.append(list(cmd))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("UBT OK\n")
            if any("UnrealBuildTool.dll" in c for c in cmd) and "TheWindsOfMurim" in cmd:
                (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"NEW-SHIP-EXE")
            return subprocess.CompletedProcess(cmd, 0)

        fast_bin_plan = {
            **cold_plan,
            "skipBuild": False,
            "noCompileEditor": True,
            "skipCook": True,
            "fastNonUfsRefresh": False,
            "fastBinaryStageRefresh": True,
            "cookStampNonce": "n1",
        }
        log_direct = self.root / "direct.log"
        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(subprocess, "run", side_effect=_fake_subproc_run),
        ):
            mode, dur, nonce = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                log_direct,
                fast_bin_plan,
                force_build=False,
                clean_cook=False,
            )
        self.assertEqual(mode, "direct_ubt_fast_stage_refresh")
        self.assertEqual(nonce, "n1")
        self.assertGreaterEqual(dur, 0.0)
        self.assertEqual(len(seen_subprocs), 1)
        self.assertIn("TheWindsOfMurim", seen_subprocs[0])
        self.assertNotIn("TheWindsOfMurimEditor", seen_subprocs[0])
        self.assertIn("-AllCores", seen_subprocs[0])
        self.assertFalse(any(a.startswith("-MaxParallelActions=") for a in seen_subprocs[0]))
        self.assertEqual(
            (self.stage / "Windows" / mod.expected_game_binary_rel("Shipping")).read_bytes(),
            b"NEW-SHIP-EXE",
        )
        log_txt = log_direct.read_text(encoding="utf-8")
        self.assertIn("Build command time:", log_txt)
        self.assertIn("Stage command time:", log_txt)

        # 2. Pipelined Full Build (Editor UBT -> Cook || Shipping UBT -> UAT Stage)
        pipe_cmds: list[list[str]] = []

        def _fake_pipe_subproc(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            pipe_cmds.append(list(cmd))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("STEP OK\n")
            return subprocess.CompletedProcess(cmd, 0)

        stage_uat_calls: list[dict[str, object]] = []

        def _fake_stage_uat(uat_p, proj_f, st_dir, plat, cfg, ddc, log_p, **kw) -> float:
            stage_uat_calls.append(dict(kw))
            return 0.3

        full_plan = {
            **cold_plan,
            "skipBuild": False,
            "noCompileEditor": False,
            "skipCook": False,
            "fastNonUfsRefresh": False,
            "fastBinaryStageRefresh": False,
            "cookStampNonce": "",
        }
        log_pipe = self.root / "pipe.log"
        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(rel, "ensure_zen_server_running", return_value="127.0.0.1:8558"),
            mock.patch.object(subprocess, "run", side_effect=_fake_pipe_subproc),
            mock.patch.object(mod, "run_uat_logged", side_effect=_fake_stage_uat),
        ):
            mode_p, _dur_p, _nonce_p = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                log_pipe,
                full_plan,
                force_build=False,
                clean_cook=False,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(mode_p, "pipelined_build_cook_stage")
        self.assertEqual(len(pipe_cmds), 3)
        self.assertIn("TheWindsOfMurimEditor", pipe_cmds[0])
        self.assertIn("-AllCores", pipe_cmds[0])
        self.assertFalse(any(a.startswith("-MaxParallelActions=") for a in pipe_cmds[0]))
        self.assertTrue(any("-run=Cook" in c and "-skipeditorcontent" in c for c in pipe_cmds[1:]))
        expected_max_actions = f"-MaxParallelActions={max(2, (os.cpu_count() or 8) * 3 // 4)}"
        target_ubt_cmds = [c for c in pipe_cmds[1:] if "TheWindsOfMurim" in c and "Shipping" in c]
        self.assertEqual(len(target_ubt_cmds), 1)
        self.assertIn(expected_max_actions, target_ubt_cmds[0])
        self.assertNotIn("-AllCores", target_ubt_cmds[0])
        self.assertEqual(len(stage_uat_calls), 1)
        self.assertTrue(stage_uat_calls[0]["skip_build"])
        self.assertTrue(stage_uat_calls[0]["skip_cook"])
        pipe_log_txt = log_pipe.read_text(encoding="utf-8")
        self.assertIn("Build command time:", pipe_log_txt)
        self.assertIn("Cook command time:", pipe_log_txt)

    def test_concurrent_cleanup_winerror32_deferred_cache_fallback_and_clean_cook_hardlink(self) -> None:
        # 1. Simulate WinError 32 PermissionError during twom-pipe- cleanup (UnrealTraceServer holding cook.log)
        merged_log = self.root / "merged_pipe.log"
        seen_close_fds: list[object] = []

        def _ok_subproc(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            seen_close_fds.append(kwargs.get("close_fds"))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write(f"RAN {cmd[0]}\n")
            return subprocess.CompletedProcess(cmd, 0)

        real_rmtree = shutil.rmtree
        blocked_paths: list[Path] = []

        def _locked_rmtree(path: object, *args: object, **kwargs: object) -> None:
            if "twom-pipe-" in str(path):
                blocked_paths.append(Path(str(path)))
                raise PermissionError(13, "The process cannot access the file because it is being used by another process")
            real_rmtree(path, *args, **kwargs)

        try:
            with (
                mock.patch.object(subprocess, "run", side_effect=_ok_subproc),
                mock.patch.object(shutil, "rmtree", side_effect=_locked_rmtree),
            ):
                mod._run_concurrent_target_and_cook(
                    ["ubt_target"],
                    ["editor_cook"],
                    dict(os.environ),
                    merged_log,
                    "Shipping",
                    ed_sec=1.5,
                    append_log=False,
                )
        finally:
            for locked_dir in blocked_paths:
                if locked_dir.exists():
                    real_rmtree(locked_dir, ignore_errors=True)
        self.assertGreaterEqual(len(blocked_paths), 1)
        self.assertEqual(seen_close_fds, [True, True])
        merged_text = merged_log.read_text(encoding="utf-8")
        self.assertIn("RAN ubt_target", merged_text)
        self.assertIn("RAN editor_cook", merged_text)
        self.assertIn("Build command time:", merged_text)
        self.assertIn("Cook command time:", merged_text)

        # 2. Direct UBT starts BEFORE preverified_cache_getter is resolved; if cache fails, falls back to UAT Stage-only
        proj_root = self.repo
        _populate_valid_package(self.stage / "Windows", self.repo, "Shipping")
        (proj_root / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"EXE-V1")
        (proj_root / rel.STAGE_CACHE_REL).mkdir(parents=True, exist_ok=True)
        ue_root = self.ue["ueRoot"]
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64").mkdir(
            parents=True, exist_ok=True
        )
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64" / "dotnet.exe").write_bytes(b"MZ")
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool").mkdir(parents=True, exist_ok=True)
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll").write_bytes(b"DLL")

        events: list[str] = []

        def _ubt_before_cache(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            events.append("direct_ubt")
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("UBT OK\n")
            return subprocess.CompletedProcess(cmd, 0)

        def _bad_cache_getter() -> dict[str, list[int]] | None:
            events.append("resolve_cache")
            return None

        uat_stage_calls: list[dict[str, object]] = []

        def _fallback_uat_stage(uat_p, proj_f, st_dir, plat, cfg, ddc, log_p, **kw) -> float:
            events.append("uat_stage_fallback")
            uat_stage_calls.append(dict(kw))
            return 0.2

        fake_receipt = {
            "stageUfsSignature": "ufs-sig-1",
            "compressionConfigDigest": "cmp-1",
            "engineBuildVersionSha256": "eng-1",
            "stageCacheMeta": {"manifest": {"x": [1, 1]}, "fileDigests": {"x": "sha256:1"}},
        }
        plan_fb = {
            "skipBuild": False,
            "noCompileEditor": True,
            "skipCook": True,
            "fastNonUfsRefresh": False,
            "fastBinaryStageRefresh": True,
            "expectedStageUfsSignature": "ufs-sig-1",
            "compressionConfigDigest": "cmp-1",
            "engineBuildVersionSha256": "eng-1",
            "cookStampNonce": "n-fb",
        }
        with (
            mock.patch.object(rel, "_load_build_receipt", return_value=fake_receipt),
            mock.patch.object(rel, "invalidate_receipt_fields"),
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(subprocess, "run", side_effect=_ubt_before_cache),
            mock.patch.object(mod, "run_uat_logged", side_effect=_fallback_uat_stage),
        ):
            fb_mode, _fb_dur, _fb_nonce = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                self.root / "fb.log",
                plan_fb,
                force_build=False,
                clean_cook=False,
                preverified_cache_getter=_bad_cache_getter,
            )
        self.assertEqual(events, ["direct_ubt", "resolve_cache", "uat_stage_fallback"])
        self.assertEqual(fb_mode, "uat")
        self.assertEqual(len(uat_stage_calls), 1)
        self.assertTrue(uat_stage_calls[0]["skip_build"])
        self.assertTrue(uat_stage_calls[0]["skip_cook"])

        # 3. Clean-cook (build_mode="uat") with matching-size large files hashes in parallel with verify & hardlinks
        stage_cc = self.root / "stage-cc"
        pkg_cc = _populate_valid_package(stage_cc / "Windows", self.repo, "Shipping")
        desktop_cc = self.root / "desktop-cc"
        folder = "TheWindsOfMurim-v0.3.0-win64"
        manifest_cc = mod._deploy_manifest_path(stage_cc, desktop_cc / folder)
        init_digests = mod._hash_dir_files_for_deploy(pkg_cc)
        mod.deploy_to_desktop(pkg_cc, desktop_cc, folder, "Shipping", manifest_path=manifest_cc, staged_digests=init_digests)

        cc_plan = {
            "sourceDigest": "s1",
            "shippingSourceDigest": "s1",
            "editorSourceDigest": "s1",
            "cookDigest": "c1",
            "stageDigest": "st1",
            "compressionConfigDigest": "cmp1",
            "rendererConfigDigest": "rnd1",
            "ufsConfigDigest": "ufs1",
            "engineBuildVersionSha256": "eng1",
            "skipBuild": True,
            "noCompileEditor": True,
            "skipCook": False,
            "cookStampNonce": "n-cc",
        }
        with (
            mock.patch.object(mod, "_DEPLOY_HASH_BEFORE_STAGE_MIN_BYTES", 1),
            mock.patch.object(mod, "_DEPLOY_LARGE_FILE_MIN_BYTES", 1),
            mock.patch.object(mod, "_copy_tree_fast", side_effect=AssertionError("should hardlink instead of robocopy")),
            mock.patch.object(mod, "_persist_clean_build_cache", return_value={}),
        ):
            _ver, dep_cc, _zp, _zs, _zh = mod._finalize_post_build_stage(
                self.repo,
                proj_root,
                stage_cc,
                pkg_cc,
                desktop_cc,
                folder,
                "Shipping",
                _SHARED_GIT_SHA,
                self.ue["unrealPak"],
                cc_plan,
                {},
                build_mode="uat",
                cook_nonce="n-cc",
                dirty_game_paths=["Content/Maps/A.umap"],
                skip_verify=True,
                want_zip=False,
            )
        self.assertGreater(dep_cc["hardlinkedFiles"], 0)
        self.assertTrue(dep_cc["replacedExisting"])

    def test_cook_editor_target_murimgametests_skip_and_direct_cook_parallel_stage(self) -> None:
        # 1. CookEditor target detection & UE_SKIP_UBT_SDK_SETUP=1 env
        self.assertEqual(mod.resolve_cook_editor_target(self.repo), "TheWindsOfMurimEditor")
        cook_tgt = self.repo / "Source" / "TheWindsOfMurimCookEditor.Target.cs"
        cook_tgt.write_text("// cook editor target\n", encoding="utf-8", newline="\n")
        self.assertEqual(mod.resolve_cook_editor_target(self.repo), "TheWindsOfMurimCookEditor")
        self.assertEqual(mod._prepare_ddc_env(self.ddc).get("UE_SKIP_UBT_SDK_SETUP"), "1")

        # 2. Editing Source/MurimGameTests/** skips Shipping build, CookEditor build, and Cook
        proj_root = self.repo
        _write_fake_built_binaries(proj_root, "Shipping")
        oplog = proj_root / rel.COOK_STORE_REL
        oplog.parent.mkdir(parents=True, exist_ok=True)
        oplog.write_text("{}\n", encoding="utf-8", newline="\n")
        _populate_valid_package(self.stage / "Windows", self.repo, "Shipping")
        with self._fast_git_mocks():
            base_plan = mod.plan_incremental_windows_build(
                self.repo, proj_root, self.ue["uat"], _SHARED_GIT_SHA, "Shipping", dirty_game_paths=[]
            )
            mod._persist_clean_build_cache(
                proj_root, self.stage, _SHARED_GIT_SHA, "Shipping", base_plan, build_mode="uat", cook_nonce="n-t", dirty_game_paths=[]
            )
        test_mod_file = self.repo / "Source" / "MurimGameTests" / "Private" / "Tests" / "NewTests.cpp"
        test_mod_file.parent.mkdir(parents=True, exist_ok=True)
        test_mod_file.write_text("// new test\n", encoding="utf-8", newline="\n")
        with self._fast_git_mocks():
            test_plan = mod.plan_incremental_windows_build(
                self.repo,
                proj_root,
                self.ue["uat"],
                _SHARED_GIT_SHA,
                "Shipping",
                dirty_game_paths=["Source/MurimGameTests/Private/Tests/NewTests.cpp"],
            )
        self.assertTrue(test_plan["skipBuild"])
        self.assertTrue(test_plan["noCompileEditor"])
        self.assertTrue(test_plan["skipCook"])
        self.assertTrue(test_plan["fastNonUfsRefresh"])

        # 3. Direct Cook + Direct Parallel Stage (with fail-closed fallback when template missing)
        ue_root = self.ue["ueRoot"]
        editor_cmd = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
        editor_cmd.parent.mkdir(parents=True, exist_ok=True)
        editor_cmd.write_bytes(b"MZ-ED")
        (proj_root / "Intermediate" / "Staging" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj_root / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"MZ-BOOT")
        (proj_root / "Intermediate" / "Staging" / "Win64" / "TheWindsOfMurim.upluginmanifest").write_text("{}", encoding="utf-8")
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.target").write_text("{}\n", encoding="utf-8")
        (proj_root / "Build" / "Windows" / "FileOpenOrder").mkdir(parents=True, exist_ok=True)
        (proj_root / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log").write_text("a.uasset 1\n", encoding="utf-8")
        cooked_proj = proj_root / "Saved" / "Cooked" / "Windows" / "TheWindsOfMurim"
        (cooked_proj / "Content").mkdir(parents=True, exist_ok=True)
        (cooked_proj / "AssetRegistry.bin").write_bytes(b"AR")
        (cooked_proj / "Content" / "ShaderArchive-Global-PCD3D_SM6-PCD3D_SM6.ushaderbytecode").write_bytes(b"SH")
        (cooked_proj / "Content" / "ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo").write_bytes(b"ST")
        eng_asset = ue_root / "Engine" / "Content" / "dummy.png"
        eng_asset.parent.mkdir(parents=True, exist_ok=True)
        eng_asset.write_bytes(b"PNG")
        eng_dll = ue_root / "Engine" / "Binaries" / "ThirdParty" / "dbghelp.dll"
        eng_dll.parent.mkdir(parents=True, exist_ok=True)
        eng_dll.write_bytes(b"DLL")

        # 3a. Missing template -> Direct Cook runs, Stage fails closed to UAT Stage-only
        seen_direct: list[list[str]] = []
        uat_fb_calls: list[dict[str, object]] = []

        def _fake_direct_subproc(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            seen_direct.append(list(cmd))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("DIRECT OK\n")
            if any("UnrealPak.exe" in c for c in cmd):
                paks = self.stage / "Windows" / "TheWindsOfMurim" / "Content" / "Paks"
                paks.mkdir(parents=True, exist_ok=True)
                if any(a.startswith("-CreateMultiple=") for a in cmd):
                    (paks / "TheWindsOfMurim-Windows.pak").write_bytes(b"PAK")
                if any(a.startswith("-CreateGlobalContainer=") for a in cmd):
                    (paks / "global.utoc").write_bytes(b"GUTOC")
                    (paks / "global.ucas").write_bytes(b"GUCAS")
                    (paks / "TheWindsOfMurim-Windows.utoc").write_bytes(b"UTOC")
                    (paks / "TheWindsOfMurim-Windows.ucas").write_bytes(b"UCAS")
            return subprocess.CompletedProcess(cmd, 0)

        cook_only_plan = {
            **base_plan,
            "skipBuild": True,
            "noCompileEditor": True,
            "skipCook": False,
            "fastNonUfsRefresh": False,
            "fastBinaryStageRefresh": False,
            "cookStampNonce": "",
        }
        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(subprocess, "run", side_effect=_fake_direct_subproc),
            mock.patch.object(mod, "run_uat_logged", side_effect=lambda *a, **kw: uat_fb_calls.append(kw) or 0.3),
        ):
            mode_fb, _d1, _n1 = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                self.root / "cook_fb.log",
                cook_only_plan,
                force_build=False,
                clean_cook=True,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(mode_fb, "direct_cook_and_stage")
        self.assertEqual(len(uat_fb_calls), 1)
        self.assertTrue(uat_fb_calls[0]["skip_build"])
        self.assertTrue(uat_fb_calls[0]["skip_cook"])
        self.assertTrue(any("-FastExit" in c and "-run=Cook" in c for c in seen_direct))

        # 3b. With valid cached v2 template + realistic Shipping packaging ini + Zen oplog -> Direct Parallel Stage (0 RunUAT calls!)
        seen_direct.clear()
        uat_fb_calls.clear()
        pkg_lines = [f"{k}={v}" for k, v in rel._DIRECT_STAGE_REQUIRED_GAME_INI.items()]
        (proj_root / "Config" / "DefaultGame.ini").write_text(
            "\n".join(["[/Script/EngineSettings.GeneralProjectSettings]", "ProjectVersion=0.3.0", "[/Script/UnrealEd.ProjectPackagingSettings]", *pkg_lines]) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        tpl_payload = {
            "schemaVersion": 2,
            "key": rel.direct_stage_template_key(proj_root, self.ue["uat"], "Shipping", "TheWindsOfMurim"),
            "clientConfig": "Shipping",
            "enginePakLines": [f'"{eng_asset}" "../../../Engine/Content/dummy.png" -compress'],
            "nonUfsPairs": [[str(eng_dll), "Engine/Binaries/ThirdParty/dbghelp.dll"]],
            "cookedLooseFiles": rel._collect_cooked_loose_files(proj_root, "TheWindsOfMurim"),
        }
        mod.state_mod.atomic_write_text(
            proj_root / rel.DIRECT_STAGE_TEMPLATE_REL,
            json.dumps(tpl_payload) + "\n",
        )
        fake_io = (
            [f'"{cooked_proj / "Content" / "A.uasset"}" "../../../TheWindsOfMurim/Content/A.uasset" -compress'],
            ["TheWindsOfMurim/Content/A.uasset"],
        )
        log_dp = self.root / "cook_dp.log"
        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(rel, "query_zen_oplog_iostore_entries", return_value=fake_io),
            mock.patch.object(subprocess, "run", side_effect=_fake_direct_subproc),
            mock.patch.object(mod, "run_uat_logged", side_effect=AssertionError("RunUAT should be bypassed")),
        ):
            mode_dp, _d2, _n2 = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                log_dp,
                cook_only_plan,
                force_build=False,
                clean_cook=True,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(mode_dp, "direct_cook_and_stage")
        self.assertEqual(len(seen_direct), 3)
        self.assertTrue(any("-CreateMultiple=" in a for c in seen_direct for a in c))
        self.assertTrue(any("-CreateGlobalContainer=" in a for c in seen_direct for a in c))
        self.assertTrue((self.stage / "Windows" / "TheWindsOfMurim.exe").is_file())
        self.assertTrue((self.stage / "Windows" / "Manifest_NonUFSFiles_Win64.txt").is_file())
        self.assertTrue((self.stage / "Windows" / "Manifest_UFSFiles_Win64.txt").is_file())
        self.assertIn("direct_parallel_stage", log_dp.read_text(encoding="utf-8"))

        # 4. Direct Stage & stage cache never hardlink-alias Binaries/Win64/<exe> or Intermediate/Staging/<exe>
        built_exe = proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe"
        staged_exe = self.stage / "Windows" / mod.expected_game_binary_rel("Shipping")
        boot_src = proj_root / "Intermediate" / "Staging" / "TheWindsOfMurim.exe"
        boot_staged = self.stage / "Windows" / "TheWindsOfMurim.exe"
        self.assertNotEqual(os.stat(built_exe).st_ino, os.stat(staged_exe).st_ino)
        self.assertNotEqual(os.stat(boot_src).st_ino, os.stat(boot_staged).st_ino)
        # Seed clean receipt & cache from the direct-staged package
        _populate_valid_package(self.stage / "Windows", self.repo, "Shipping")
        with self._fast_git_mocks():
            clean_plan = mod.plan_incremental_windows_build(
                self.repo, proj_root, self.ue["uat"], _SHARED_GIT_SHA, "Shipping", dirty_game_paths=[]
            )
            mod._persist_clean_build_cache(
                proj_root, self.stage, _SHARED_GIT_SHA, "Shipping", clean_plan, build_mode="uat", cook_nonce="n-clean", dirty_game_paths=[]
            )
        cached_exe = proj_root / rel.STAGE_CACHE_REL / mod.expected_game_binary_rel("Shipping")
        self.assertNotEqual(os.stat(built_exe).st_ino, os.stat(cached_exe).st_ino)
        # Simulate dirty C++ build overwriting Binaries/Win64/<exe> in-place + invalidating binary receipt fields
        receipt_before = rel._load_build_receipt(proj_root)
        rel.invalidate_receipt_fields(proj_root, receipt_before, clear_cook=False, clear_binary=True, clear_editor=False)
        built_exe.write_bytes(b"DIRTY-INPLACE-EXE-OVERWRITE")
        # Also simulate a legacy pre-fix aliased cache where cached_exe bytes/mtime drifted
        cached_exe.write_bytes(b"LEGACY-ALIASED-EXE-DRIFT")
        with self._fast_git_mocks():
            restore_plan = mod.plan_incremental_windows_build(
                self.repo, proj_root, self.ue["uat"], _SHARED_GIT_SHA, "Shipping", dirty_game_paths=[]
            )
        self.assertFalse(restore_plan["skipBuild"])
        self.assertTrue(restore_plan["skipCook"])
        self.assertTrue(restore_plan["noCompileEditor"])
        self.assertTrue(restore_plan["fastBinaryStageRefresh"])
        self.assertFalse(restore_plan["fastNonUfsRefresh"])
        # Confirm _execute_build_or_refresh takes direct_ubt_fast_stage_refresh with -WaitMutex and 0 RunUAT calls
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64").mkdir(
            parents=True, exist_ok=True
        )
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64" / "dotnet.exe").write_bytes(b"MZ")
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool").mkdir(parents=True, exist_ok=True)
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll").write_bytes(b"DLL")
        restore_cmds: list[list[str]] = []

        def _fake_restore_ubt(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            restore_cmds.append(list(cmd))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("RESTORE UBT OK\n")
            built_exe.write_bytes(b"RESTORED-CLEAN-EXE")
            return subprocess.CompletedProcess(cmd, 0)

        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(subprocess, "run", side_effect=_fake_restore_ubt),
            mock.patch.object(mod, "run_uat_logged", side_effect=AssertionError("RunUAT should not run on restore")),
        ):
            r_mode, _r_dur, _r_nonce = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                self.root / "restore.log",
                restore_plan,
                force_build=False,
                clean_cook=False,
            )
        self.assertEqual(r_mode, "direct_ubt_fast_stage_refresh")
        self.assertEqual(len(restore_cmds), 1)
        self.assertIn("-WaitMutex", restore_cmds[0])
        self.assertEqual(staged_exe.read_bytes(), b"RESTORED-CLEAN-EXE")
        # Tampering with global.utoc STILL fails closed (never ignored!)
        (proj_root / rel.STAGE_CACHE_REL / "TheWindsOfMurim" / "Content" / "Paks" / "global.utoc").write_bytes(b"TAMPER")
        with self._fast_git_mocks():
            tampered_plan = mod.plan_incremental_windows_build(
                self.repo, proj_root, self.ue["uat"], _SHARED_GIT_SHA, "Shipping", dirty_game_paths=[]
            )
        self.assertFalse(tampered_plan["fastBinaryStageRefresh"])

    def test_council_r1_decoupled_editor_stage_fallback_tamper_lock_and_speculative_cache(self) -> None:
        """Verify Council R1 fixes: editor-only compile, Direct Stage fallback+logs, Desktop tamper, mid-build HEAD, speculative cache."""
        proj_root = self.repo
        ue_root = self.ue["ueRoot"]
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64").mkdir(
            parents=True, exist_ok=True
        )
        (ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet" / "10.0" / "win-x64" / "dotnet.exe").write_bytes(b"DN")
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool").mkdir(parents=True, exist_ok=True)
        (ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll").write_bytes(b"UBT")
        (ue_root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe").write_bytes(b"ED")
        (proj_root / "Source" / "TheWindsOfMurimCookEditor.Target.cs").write_text("// cook editor\n", encoding="utf-8")

        # 1. skipBuild=True + noCompileEditor=False + skipCook=False MUST compile CookEditor UBT before Cook
        seen_cmds: list[list[str]] = []

        def _fake_ed_cook(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            seen_cmds.append(list(cmd))
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("STEP OK\n")
            return subprocess.CompletedProcess(cmd, 0)

        editor_only_plan = self._make_editor_only_plan()
        log_ed = self.root / "editor_only_compile.log"
        with (
            mock.patch.object(rel, "ensure_uba_cache_service", return_value="127.0.0.1:1347"),
            mock.patch.object(subprocess, "run", side_effect=_fake_ed_cook),
            mock.patch.object(mod, "run_uat_logged", return_value=0.4),
        ):
            mode_ed, _dur, _nonce = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                log_ed,
                editor_only_plan,
                force_build=False,
                clean_cook=False,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(mode_ed, "pipelined_build_cook_stage")
        self.assertTrue(any("TheWindsOfMurimCookEditor" in c for c in seen_cmds))
        self.assertTrue(any("-run=Cook" in c for c in seen_cmds))
        self.assertFalse(any("TheWindsOfMurim" in c and "Shipping" in c for c in seen_cmds))

        # 2. Direct Parallel Stage failure flushes sub-logs into persistent log_path and falls back to UAT Stage-only
        (proj_root / "Config" / "DefaultGame.ini").write_text(
            "[/Script/EngineSettings.GeneralProjectSettings]\nProjectVersion=0.3.0\n"
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            "bUseIoStore=True\nbCompressed=True\nbShareMaterialShaderCode=True\n"
            "PackageCompressionFormat=Oodle\nPackageCompressionMethod=Selkie\n"
            "PackageAdditionalCompressionOptions=-compressionblocksize=256KB\n"
            "bPackageCompressionEnableDDC=True\nPackageCompressionMinSizeToConsiderDDC=16384\n",
            encoding="utf-8",
            newline="\n",
        )
        (proj_root / "Intermediate" / "Staging" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj_root / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT")
        (proj_root / "Intermediate" / "Staging" / "Win64" / "TheWindsOfMurim.upluginmanifest").write_text("{}", encoding="utf-8")
        (proj_root / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"SHIP")
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.target").write_text("{}\n", encoding="utf-8")
        (proj_root / "Build" / "Windows" / "FileOpenOrder").mkdir(parents=True, exist_ok=True)
        (proj_root / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log").write_text("a\n", encoding="utf-8")
        cooked_proj = proj_root / "Saved" / "Cooked" / "Windows" / "TheWindsOfMurim"
        (cooked_proj / "Content").mkdir(parents=True, exist_ok=True)
        (cooked_proj / "AssetRegistry.bin").write_bytes(b"AR")
        (cooked_proj / "Content" / "ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo").write_bytes(b"ST")
        eng_asset = ue_root / "Engine" / "Content" / "dummy.png"
        eng_asset.parent.mkdir(parents=True, exist_ok=True)
        eng_asset.write_bytes(b"PNG")
        eng_dll = ue_root / "Engine" / "Binaries" / "ThirdParty" / "dbghelp.dll"
        eng_dll.parent.mkdir(parents=True, exist_ok=True)
        eng_dll.write_bytes(b"DLL")
        tpl_payload = {
            "schemaVersion": 2,
            "key": rel.direct_stage_template_key(proj_root, self.ue["uat"], "Shipping", "TheWindsOfMurim"),
            "clientConfig": "Shipping",
            "enginePakLines": [f'"{eng_asset}" "../../../Engine/Content/dummy.png" -compress'],
            "nonUfsPairs": [[str(eng_dll), "Engine/Binaries/ThirdParty/dbghelp.dll"]],
            "cookedLooseFiles": rel._collect_cooked_loose_files(proj_root, "TheWindsOfMurim"),
        }
        mod.state_mod.atomic_write_text(proj_root / rel.DIRECT_STAGE_TEMPLATE_REL, json.dumps(tpl_payload) + "\n")
        fail_log = self.root / "dstage_fail.log"
        fail_log.write_text("HEADER\n", encoding="utf-8")
        uat_fallback_called: list[bool] = []

        def _failing_pak(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            handle = kwargs.get("stdout")
            if isinstance(handle, io.TextIOBase):
                handle.write("UNREALPAK_BOOM_DIAGNOSTIC\n")
            return subprocess.CompletedProcess(cmd, 1)

        with (
            mock.patch.object(
                rel,
                "query_zen_oplog_iostore_entries",
                return_value=(
                    [f'"{cooked_proj / "Content" / "A.uasset"}" "../../../TheWindsOfMurim/Content/A.uasset" -compress'],
                    ["TheWindsOfMurim/Content/A.uasset"],
                ),
            ),
            mock.patch.object(subprocess, "run", side_effect=_failing_pak),
            mock.patch.object(mod, "run_uat_logged", side_effect=lambda *a, **kw: uat_fallback_called.append(True) or 0.5),
        ):
            mod._run_direct_stage_or_uat_fallback(
                self.ue["uat"],
                proj_root / "TheWindsOfMurim.uproject",
                self.stage,
                "Shipping",
                self.ddc,
                dict(os.environ),
                fail_log,
                {"unrealPak": self.ue["unrealPak"]},
                clean_cook=True,
                reference_container=None,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(len(uat_fallback_called), 1)
        fail_log_text = fail_log.read_text(encoding="utf-8")
        self.assertIn("UNREALPAK_BOOM_DIAGNOSTIC", fail_log_text)
        self.assertIn("falling back to UAT Stage-only", fail_log_text)

        # 3. _known_reusable_stage_digests excludes Manifest_NonUFSFiles_Win64.txt on fast_nonufs_stage_refresh
        known = mod._known_reusable_stage_digests(
            {"stageCacheMeta": {"fileDigests": {"Manifest_NonUFSFiles_Win64.txt": "old", "TheWindsOfMurim/Content/Paks/global.utoc": "ok"}}},
            "fast_nonufs_stage_refresh",
            "Shipping",
        )
        self.assertNotIn("Manifest_NonUFSFiles_Win64.txt", known)
        self.assertEqual(known.get("TheWindsOfMurim/Content/Paks/global.utoc"), "ok")

        # 4. Desktop hardlink reuse rejects same-size preserved-mtime tampered Desktop file (cryptographic check)
        staged_pkg = self.root / "tamper_stage" / "Windows"
        _populate_valid_package(staged_pkg, self.repo, "Shipping")
        desk_dir = self.root / "tamper_desk"
        man_path = self.root / "tamper_manifest.json"
        orig_digests = mod._hash_dir_files_for_deploy(staged_pkg)
        ctx1 = mod._stage_desktop_copy(staged_pkg, desk_dir, "TamperTest", "Shipping", manifest_path=man_path, staged_digests=orig_digests)
        mod._commit_desktop_swap(ctx1, final_digests=orig_digests)
        target_exe = desk_dir / "TamperTest" / mod.expected_game_binary_rel("Shipping")
        orig_bytes = target_exe.read_bytes()
        orig_st = os.stat(target_exe)
        tampered_bytes = bytes([orig_bytes[0] ^ 0xFF]) + orig_bytes[1:]
        target_exe.write_bytes(tampered_bytes)
        os.utime(target_exe, ns=(orig_st.st_atime_ns, orig_st.st_mtime_ns))
        ctx2 = mod._stage_desktop_copy(staged_pkg, desk_dir, "TamperTest", "Shipping", manifest_path=man_path, staged_digests=orig_digests)
        mod._commit_desktop_swap(ctx2, final_digests=orig_digests)
        self.assertEqual((desk_dir / "TamperTest" / mod.expected_game_binary_rel("Shipping")).read_bytes(), orig_bytes)

        # 5. Mid-build HEAD shift prevents clean receipt persistence & discards speculative staging cache
        spec_cache = proj_root / "Saved" / "Crossings" / "last_staged_windows.staging-test"
        spec_cache.mkdir(parents=True, exist_ok=True)
        (spec_cache / "marker.txt").write_text("new", encoding="utf-8")
        old_cache = proj_root / rel.STAGE_CACHE_REL
        old_cache.mkdir(parents=True, exist_ok=True)
        (old_cache / "keep.txt").write_text("old-verified", encoding="utf-8")
        with (
            mock.patch.object(mod, "get_git_head_sha", return_value="b" * 40),
            mock.patch.object(mod, "get_dirty_game_paths", return_value=[]),
        ):
            mod._persist_clean_build_cache(
                proj_root,
                self.stage,
                "a" * 40,
                "Shipping",
                editor_only_plan,
                build_mode="uat",
                cook_nonce="n-shift",
                dirty_game_paths=[],
                staging_cache_root=spec_cache,
                repo=self.repo,
            )
        self.assertFalse(spec_cache.exists())
        self.assertTrue((old_cache / "keep.txt").is_file())

    @staticmethod
    def _make_editor_only_plan() -> dict[str, object]:
        return {
            "skipBuild": True,
            "noCompileEditor": False,
            "skipCook": False,
            "fastNonUfsRefresh": False,
            "fastBinaryStageRefresh": False,
            "cookStampNonce": "",
            "expectedStageSignature": "",
            "expectedStageUfsSignature": "",
            "compressionConfigDigest": "cmp",
            "engineBuildVersionSha256": "eng",
            "cookDigest": "ck",
            "stageDigest": "st",
            "sourceDigest": "src",
            "editorSourceDigest": "ed2",
            "shippingSourceDigest": "sh1",
            "editorModulesDigest": "edm",
            "targetBinaryDigest": "bin",
            "cookOutputProvenance": "prov",
            "ufsConfigDigest": "ufs",
            "rendererConfigDigest": "ren",
            "rendererConfigChanged": False,
        }

    def test_council_r2_uat_fallback_manifest_digest_nested_dll_lfs_err_timeout_and_cleanup(self) -> None:
        """Verify R2 H1 (UAT fallback w/o direct tools), M1 (manifest digest), M2 (nested DLL copy), M3 (LFS error), L1 (timeout), CL2 (cleanup)."""
        proj_root = self.repo
        ue_root = self.ue["ueRoot"]

        # 1. H1: skipBuild=True + noCompileEditor=False + skipCook=False with NO direct UBT tools falls back to UAT WITHOUT skip_build=True
        uat_calls: list[dict[str, object]] = []
        ed_only_plan = self._make_editor_only_plan()
        with (
            mock.patch.object(rel, "resolve_ue_direct_tools", return_value={"dotnet": None, "ubtDll": None, "editorCmd": None, "unrealPak": None}),
            mock.patch.object(mod, "run_uat_logged", side_effect=lambda *a, **kw: uat_calls.append(dict(kw)) or 0.5),
        ):
            fb_mode, _d, _n = mod._execute_build_or_refresh(
                self.repo,
                proj_root / "TheWindsOfMurim.uproject",
                self.ue["uat"],
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                self.ddc,
                self.root / "r2_uat_fb.log",
                ed_only_plan,
                force_build=False,
                clean_cook=False,
            )
        self.assertEqual(fb_mode, "uat")
        self.assertEqual(len(uat_calls), 1)
        self.assertFalse(uat_calls[0].get("skip_build", False))
        self.assertFalse(uat_calls[0].get("no_compile_editor", False))
        # And _persist_clean_build_cache passes recompute_binary=True when UAT compiled because noCompileEditor=False
        seen_recompute: list[bool] = []
        with (
            mock.patch.object(rel, "_cache_staged_windows", return_value={"manifest": {}, "fileDigests": {}}),
            mock.patch.object(rel, "_save_build_receipt", side_effect=lambda *a, **kw: seen_recompute.append(bool(kw.get("recompute_binary")))),
        ):
            mod._persist_clean_build_cache(
                proj_root,
                self.stage,
                _SHARED_GIT_SHA,
                "Shipping",
                ed_only_plan,
                build_mode="uat",
                cook_nonce="n-r2",
                dirty_game_paths=[],
            )
        self.assertEqual(seen_recompute, [True])

        # 2. M1: _commit_finalized_build writes fresh SHA-256 of rewritten Manifest_NonUFSFiles_Win64.txt into deploy manifest
        stage_m1 = self.root / "stage_m1"
        pkg_m1 = _populate_valid_package(stage_m1 / "Windows", self.repo, "Shipping")
        man_file = pkg_m1 / "Manifest_NonUFSFiles_Win64.txt"
        man_file.write_text("TheWindsOfMurim.exe\t2026-12-29T00:00:00.000Z\n", encoding="utf-8")
        desk_m1 = self.root / "desk_m1"
        dep_man_m1 = self.root / "dep_manifest_m1.json"
        ctx_m1 = mod._FinalizeContext(
            repo=self.repo,
            project_root=proj_root,
            stage_dir=stage_m1,
            pkg_root=pkg_m1,
            desktop_dir=desk_m1,
            folder_name="TheWindsOfMurim-v0.3.0-win64",
            client_config="Shipping",
            commit_sha=_SHARED_GIT_SHA,
            unreal_pak=self.ue["unrealPak"],
            build_plan=ed_only_plan,
            prior_receipt={},
            manifest_path=dep_man_m1,
            known_digests={"TheWindsOfMurim.exe": "ok"},
            should_cache=False,
            build_mode="fast_nonufs_stage_refresh",
            cook_nonce="n1",
            dirty_game_paths=[],
            skip_verify=True,
        )
        staged_m1 = mod._stage_desktop_copy(pkg_m1, desk_m1, ctx_m1.folder_name, "Shipping", manifest_path=dep_man_m1)
        stale_stage_meta = {"fileDigests": {"Manifest_NonUFSFiles_Win64.txt": "0" * 64, "TheWindsOfMurim.exe": "ok"}}
        with mock.patch.object(mod, "_persist_clean_build_cache", return_value=stale_stage_meta):
            mod._commit_finalized_build(ctx_m1, staged_m1)
        saved_dep = json.loads(dep_man_m1.read_text(encoding="utf-8"))
        self.assertEqual(saved_dep["files"]["Manifest_NonUFSFiles_Win64.txt"][3], rel.compute_sha256(man_file))

        # 3. M2: _stage_nonufs_tree_direct copies (never hardlinks) nested Binaries/Win64/D3D12/x64/D3D12Core.dll
        nested_dll = proj_root / "Binaries" / "Win64" / "D3D12" / "x64" / "D3D12Core.dll"
        nested_dll.parent.mkdir(parents=True, exist_ok=True)
        nested_dll.write_bytes(b"D3D12-CORE")
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"SHIP-EXE")
        (proj_root / "Intermediate" / "Staging").mkdir(parents=True, exist_ok=True)
        (proj_root / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT-EXE")
        dst_m2 = self.root / "stage_m2" / "Windows"
        dst_m2.mkdir(parents=True, exist_ok=True)
        mod._stage_nonufs_tree_direct(
            proj_root,
            self.ue["uat"],
            dst_m2,
            "Shipping",
            [[str(nested_dll), "TheWindsOfMurim/Binaries/Win64/D3D12/x64/D3D12Core.dll"]],
        )
        staged_nested = dst_m2 / "TheWindsOfMurim" / "Binaries" / "Win64" / "D3D12" / "x64" / "D3D12Core.dll"
        self.assertTrue(staged_nested.is_file())
        self.assertNotEqual(os.stat(nested_dll).st_ino, os.stat(staged_nested).st_ino)

        # 4. M3: Unreadable LFS pointer-sized candidate propagates OSError (never silently passes)
        cand_file = self.repo / "Content" / "Maps" / "LockedPtr.uasset"
        cand_file.write_bytes(b"x" * 130)
        real_open = open

        def _deny_locked(path: object, *args: object, **kwargs: object) -> object:
            if Path(str(path)) == cand_file:
                raise PermissionError(13, "Access is denied")
            return real_open(path, *args, **kwargs)

        try:
            with mock.patch("builtins.open", side_effect=_deny_locked):
                with self.assertRaisesRegex(OSError, "LockedPtr.uasset"):
                    mod.ensure_git_lfs_pulled(self.repo)
        finally:
            cand_file.unlink(missing_ok=True)

        # 5. L1: Direct Parallel Stage catches subprocess.TimeoutExpired, flushes logs, and falls back to UAT Stage-only
        (proj_root / "Config" / "DefaultGame.ini").write_text(
            "[/Script/EngineSettings.GeneralProjectSettings]\nProjectVersion=0.3.0\n"
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            + "\n".join(f"{k}={v}" for k, v in rel._DIRECT_STAGE_REQUIRED_GAME_INI.items())
            + "\n",
            encoding="utf-8",
        )
        (proj_root / "Intermediate" / "Staging" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj_root / "Intermediate" / "Staging" / "Win64" / "TheWindsOfMurim.upluginmanifest").write_text("{}", encoding="utf-8")
        (proj_root / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.target").write_text("{}\n", encoding="utf-8")
        (proj_root / "Build" / "Windows" / "FileOpenOrder").mkdir(parents=True, exist_ok=True)
        (proj_root / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log").write_text("a\n", encoding="utf-8")
        cooked_p = proj_root / "Saved" / "Cooked" / "Windows" / "TheWindsOfMurim"
        (cooked_p / "Content").mkdir(parents=True, exist_ok=True)
        (cooked_p / "AssetRegistry.bin").write_bytes(b"AR")
        (cooked_p / "Content" / "ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo").write_bytes(b"ST")
        eng_a = ue_root / "Engine" / "Content" / "dummy.png"
        eng_a.parent.mkdir(parents=True, exist_ok=True)
        eng_a.write_bytes(b"PNG")
        eng_d = ue_root / "Engine" / "Binaries" / "ThirdParty" / "dbghelp.dll"
        eng_d.parent.mkdir(parents=True, exist_ok=True)
        eng_d.write_bytes(b"DLL")
        tpl_t = {
            "schemaVersion": 2,
            "key": rel.direct_stage_template_key(proj_root, self.ue["uat"], "Shipping", "TheWindsOfMurim"),
            "clientConfig": "Shipping",
            "enginePakLines": [f'"{eng_a}" "../../../Engine/Content/dummy.png" -compress'],
            "nonUfsPairs": [[str(eng_d), "Engine/Binaries/ThirdParty/dbghelp.dll"]],
            "cookedLooseFiles": rel._collect_cooked_loose_files(proj_root, "TheWindsOfMurim"),
        }
        mod.state_mod.atomic_write_text(proj_root / rel.DIRECT_STAGE_TEMPLATE_REL, json.dumps(tpl_t) + "\n")
        timeout_log = self.root / "dstage_timeout.log"
        timeout_log.write_text("HDR\n", encoding="utf-8")
        fb_hit: list[bool] = []
        with (
            mock.patch.object(
                rel,
                "query_zen_oplog_iostore_entries",
                return_value=([f'"{cooked_p / "Content" / "A.uasset"}" "../../../TheWindsOfMurim/Content/A.uasset" -compress'], ["TheWindsOfMurim/Content/A.uasset"]),
            ),
            mock.patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["UnrealPak.exe"], 1800)),
            mock.patch.object(mod, "run_uat_logged", side_effect=lambda *a, **kw: fb_hit.append(True) or 0.5),
        ):
            mod._run_direct_stage_or_uat_fallback(
                self.ue["uat"],
                proj_root / "TheWindsOfMurim.uproject",
                self.stage,
                "Shipping",
                self.ddc,
                dict(os.environ),
                timeout_log,
                {"unrealPak": self.ue["unrealPak"]},
                clean_cook=True,
                reference_container=None,
                zen_endpoint="127.0.0.1:8558",
            )
        self.assertEqual(fb_hit, [True])
        self.assertIn("falling back to UAT Stage-only", timeout_log.read_text(encoding="utf-8"))

        # 6. Claude L2: Non-verification exception in _finalize_without_zip & _finalize_without_zip_hash_first cleans BOTH .staging-* dirs
        for hash_first in (False, True):
            desk_cl = self.root / f"desk_cl2_{int(hash_first)}"
            ctx_cl = mod._FinalizeContext(
                repo=self.repo,
                project_root=proj_root,
                stage_dir=stage_m1,
                pkg_root=pkg_m1,
                desktop_dir=desk_cl,
                folder_name="TheWindsOfMurim-v0.3.0-win64",
                client_config="Shipping",
                commit_sha=_SHARED_GIT_SHA,
                unreal_pak=self.ue["unrealPak"],
                build_plan=ed_only_plan,
                prior_receipt={},
                manifest_path=self.root / f"dep_cl2_{int(hash_first)}.json",
                known_digests={},
                should_cache=True,
                build_mode="uat",
                cook_nonce="n1",
                dirty_game_paths=[],
                skip_verify=True,
            )
            with (
                mock.patch.object(mod, "_should_hash_before_desktop_stage", return_value=hash_first),
                mock.patch.object(mod, "_commit_finalized_build", side_effect=RuntimeError("simulated commit failure")),
            ):
                with self.assertRaisesRegex(RuntimeError, "simulated commit failure"):
                    mod._finalize_without_zip(ctx_cl)
            leftover_desk = [p.name for p in desk_cl.iterdir() if ".staging-" in p.name] if desk_cl.exists() else []
            leftover_cache = [p.name for p in (proj_root / "Saved" / "Crossings").glob("last_staged_windows.staging-*")]
            self.assertEqual(leftover_desk, [])
            self.assertEqual(leftover_cache, [])


if __name__ == "__main__":
    unittest.main()
