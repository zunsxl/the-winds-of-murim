"""Additional coverage tests for release_pipeline_{state,release,flow}.py and trace_opens/sitecustomize.py."""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
import urllib.error
import zipfile
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
for entry in (SCRIPTS_DIR, REPO_ROOT / "tests"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import release_pipeline_flow as flow
import release_pipeline_release as rel_mod
import release_pipeline_state as state_mod
from pipeline_git_fixture import use_native_git_on_windows

SHA_1 = "1" * 40
SHA_2 = "2" * 40
SITECUSTOMIZE_PATH = SCRIPTS_DIR / "trace_opens" / "sitecustomize.py"


def _make_tar_bytes(entries: list[tuple[str, str, bytes | str]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for kind, name, payload in entries:
            info = tarfile.TarInfo(name=name)
            if kind == "dir":
                info.type = tarfile.DIRTYPE
                tf.addfile(info)
            elif kind == "sym":
                info.type = tarfile.SYMTYPE
                info.linkname = str(payload)
                tf.addfile(info)
            elif kind == "lnk":
                info.type = tarfile.LNKTYPE
                info.linkname = str(payload)
                tf.addfile(info)
            else:
                raw = payload if isinstance(payload, bytes) else payload.encode("utf-8")
                info.size = len(raw)
                tf.addfile(info, io.BytesIO(raw))
    return buf.getvalue()


def _make_release_config_file(root: Path, **release_overrides: Any) -> Path:
    rel_cfg: dict[str, Any] = {
        "enabled": True,
        "buildAndReleaseOnGameChanges": True,
        "buildPathPrefixes": ["Source/", "Content/", "Config/", "Build/"],
        "buildExactPaths": ["VERSION", "TheWindsOfMurim.uproject"],
        "platform": "Win64",
        "clientConfig": "Shipping",
        "artifactPrefix": "TheWindsOfMurim",
        "tagPrefix": "v",
        "draft": False,
        "prerelease": False,
        "autoBumpPatch": True,
        "useWinMirror": False,
        "buildLockFile": str(root / "build.lock"),
    }
    rel_cfg.update(release_overrides)
    cfg_path = root / "orchestrator.json"
    cfg_path.write_text(
        json.dumps(
            {
                "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                "releasePipeline": {"release": rel_cfg},
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    return cfg_path


def _make_flow_pipeline(root: Path, **dispatch_overrides: Any) -> tuple[Path, flow.Pipeline]:
    root.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((REPO_ROOT / ".agents" / "orchestrator.json").read_text(encoding="utf-8"))
    cfg["releasePipeline"]["dispatch"]["stateFile"] = str(root / "state.json")
    cfg["releasePipeline"]["dispatch"].update(dispatch_overrides)
    cfg_path = root / "flow-orchestrator.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8", newline="\n")
    return cfg_path, flow.Pipeline(cfg_path)


def _capture_main(fn: Any, argv: list[str], *, stdin_text: str | None = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if stdin_text is not None:
            with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
                rc = fn(argv)
        else:
            rc = fn(argv)
    return int(rc), out.getvalue(), err.getvalue()


def _init_repo_with_coveragerc(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True, capture_output=True)
    cfg = repo / ".git" / "config"
    cfg.write_text(
        cfg.read_text(encoding="utf-8")
        + "\n[user]\n\tname = Tester\n\temail = tester@example.invalid\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )
    (repo / ".agents").mkdir(parents=True)
    (repo / "quality-gates").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
    (repo / "quality-gates" / "run_gates.py").write_text("# gates\n", encoding="utf-8", newline="\n")
    (repo / "docs" / "decisions.md").write_text("# Decisions\n", encoding="utf-8", newline="\n")
    (repo / ".coveragerc").write_text("[run]\nparallel = True\n", encoding="utf-8", newline="\n")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)


class TestTraceOpensSitecustomize(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_record_opens_in_process_dedup_and_filtering(self) -> None:
        hooks: list[Any] = []
        opened_fds: list[int] = []
        real_open = os.open

        def tracking_open(path: str, flags: int, mode: int = 0o777) -> int:
            fd = real_open(path, flags, mode)
            opened_fds.append(fd)
            return fd

        file_a = self.tmp / "alpha.txt"
        file_b = self.tmp / "beta.txt"
        file_a.write_text("a", encoding="utf-8")
        file_b.write_text("b", encoding="utf-8")

        try:
            with (
                mock.patch.dict(os.environ, {"MURIM_OPENED_FILES_DIR": str(self.tmp)}),
                mock.patch.object(sys, "addaudithook", side_effect=hooks.append),
                mock.patch.object(os, "open", side_effect=tracking_open),
            ):
                runpy.run_path(str(SITECUSTOMIZE_PATH))

            self.assertEqual(len(hooks), 1)
            hook = hooks[0]
            hook("open", (str(file_a), "r", 0))
            hook("open", (str(file_a), "r", 0))
            hook("open", (42, "r", 0))
            hook("open", ())
            hook("import", (str(file_b),))
            hook("open", (str(file_b), "rb", 0))
        finally:
            for fd in opened_fds:
                os.close(fd)

        log_file = self.tmp / f"{os.getpid()}.txt"
        lines = log_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines, [os.path.abspath(str(file_a)), os.path.abspath(str(file_b))])

    def test_sitecustomize_skips_when_env_unset(self) -> None:
        clean_env = {k: v for k, v in os.environ.items() if k != "MURIM_OPENED_FILES_DIR"}
        with (
            mock.patch.dict(os.environ, clean_env, clear=True),
            mock.patch.object(sys, "addaudithook") as add_hook,
        ):
            runpy.run_path(str(SITECUSTOMIZE_PATH))
        add_hook.assert_not_called()

    def test_sitecustomize_real_subprocess_records_opened_files(self) -> None:
        target = self.tmp / "opened-by-child.txt"
        target.write_text("hello", encoding="utf-8")
        env = {
            **os.environ,
            "PYTHONPATH": str(SITECUSTOMIZE_PATH.parent),
            "MURIM_OPENED_FILES_DIR": str(self.tmp),
        }
        code = (
            f"p = {str(target)!r}\n"
            "open(p, 'r', encoding='utf-8').close()\n"
            "open(p, 'r', encoding='utf-8').close()\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        logs = list(self.tmp.glob("*.txt"))
        trace_logs = [p for p in logs if p.name != target.name]
        self.assertEqual(len(trace_logs), 1)
        recorded = trace_logs[0].read_text(encoding="utf-8", errors="replace").splitlines()
        abs_target = os.path.abspath(str(target))
        self.assertEqual(recorded.count(abs_target), 1)


class TestReleasePipelineStateCoverage(unittest.TestCase):
    _cls_tmp: tempfile.TemporaryDirectory[str]
    _repo: Path

    @classmethod
    def setUpClass(cls) -> None:
        use_native_git_on_windows(cls)
        cls._cls_tmp = tempfile.TemporaryDirectory()
        cls._repo = Path(cls._cls_tmp.name) / "trusted_repo"
        _init_repo_with_coveragerc(cls._repo)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cls_tmp.cleanup()

    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_time_ref_json_and_config_helpers(self) -> None:
        iso_now = state_mod.utc_now_iso()
        self.assertTrue(iso_now.endswith("Z"))
        self.assertIsNone(state_mod.parse_iso_utc(None))
        self.assertIsNone(state_mod.parse_iso_utc("   "))
        self.assertIsNone(state_mod.parse_iso_utc("not-a-timestamp"))
        naive = state_mod.parse_iso_utc("2026-12-26T12:00:00")
        self.assertEqual(naive, dt.datetime(2026, 12, 26, 12, 0, 0, tzinfo=dt.timezone.utc))
        offset = state_mod.parse_iso_utc("2026-12-26T14:00:00+02:00")
        self.assertEqual(offset, naive)

        for bad_ref in (None, "", "a" * 201, "bad ref", "/lead", ".dot", "end/", "end.", "a.lock", "a//b", "a@{0}"):
            self.assertFalse(state_mod.is_safe_ref_name(bad_ref))
        self.assertTrue(state_mod.is_safe_ref_name("feat/valid-1.0"))

        arr_file = self.tmp / "array.json"
        arr_file.write_text("[1, 2]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Expected JSON object"):
            state_mod.load_json(arr_file)

        self.assertEqual(state_mod._get_pipeline_cfg({"releasePipeline": "bad"}), {})
        self.assertEqual(state_mod._get_dispatch_cfg({"releasePipeline": {"dispatch": 5}}), {})
        custom = self.tmp / "custom-state.json"
        self.assertEqual(state_mod.resolve_state_path({}, str(custom)), custom)
        self.assertEqual(
            state_mod.resolve_state_path({"releasePipeline": {"dispatch": {"stateFile": str(custom)}}}, None),
            custom,
        )

    def test_atomic_write_retry_locks_and_run_cmd_errors(self) -> None:
        target = self.tmp / "out.txt"
        with mock.patch.object(state_mod, "replace_with_retry", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                state_mod.atomic_write_text(target, "hello")
        self.assertEqual(list(self.tmp.glob("*.tmp")), [])

        src = self.tmp / "src.txt"
        src.write_text("x", encoding="utf-8")
        with (
            mock.patch.object(state_mod.os, "replace", side_effect=PermissionError("locked")),
            mock.patch.object(state_mod.time, "sleep"),
        ):
            with self.assertRaises(PermissionError):
                state_mod.replace_with_retry(src, target)

        d_src = self.tmp / "d_src"
        d_dst = self.tmp / "d_dst"
        d_src.mkdir()
        attempts = {"n": 0}
        real_rename = Path.rename

        def flaky_dir_rename(self_path: Path, dst: Path) -> Path:
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise PermissionError("busy")
            return real_rename(self_path, dst)

        with mock.patch.object(Path, "rename", flaky_dir_rename), mock.patch.object(state_mod.time, "sleep"):
            state_mod._rename_dir_with_retry(d_src, d_dst)
        self.assertTrue(d_dst.is_dir())

        with (
            mock.patch.object(Path, "rename", side_effect=PermissionError("stuck")),
            mock.patch.object(state_mod.time, "sleep"),
        ):
            with self.assertRaises(PermissionError):
                state_mod._rename_dir_with_retry(d_dst, self.tmp / "d_dst2")

        fake_fcntl = types.SimpleNamespace(LOCK_EX=2, LOCK_NB=4, LOCK_UN=8, flock=mock.Mock())
        with (
            mock.patch.object(state_mod.os, "name", "posix"),
            mock.patch.dict(sys.modules, {"fcntl": fake_fcntl}),
        ):
            state_mod._lock_fd(9)
            state_mod._unlock_fd(9)
        self.assertEqual(fake_fcntl.flock.call_args_list, [mock.call(9, 6), mock.call(9, 8)])

        lock_target = self.tmp / "state.json"
        ticks = iter([0.0, 0.0, 100.0])
        with (
            mock.patch.object(state_mod, "_lock_fd", side_effect=OSError("locked")),
            mock.patch.object(state_mod.time, "monotonic", side_effect=lambda: next(ticks)),
            mock.patch.object(state_mod.time, "sleep"),
        ):
            with self.assertRaises(TimeoutError):
                with state_mod.state_lock(lock_target):
                    pass

        for binary, stderr_val in ((False, "boom"), (True, b"boom")):
            with (
                self.subTest(binary=binary),
                mock.patch.object(
                    state_mod.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(["cmd"], 3, stdout="" if not binary else b"", stderr=stderr_val),
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "failed"):
                    state_mod.run_cmd(["cmd"], binary=binary)

    def test_trailer_and_pr_eligibility_edge_cases(self) -> None:
        self.assertFalse(state_mod.has_exact_trailer("", "Trailer: ok"))
        self.assertFalse(state_mod.has_exact_trailer("   \n  ", "Trailer: ok"))
        self.assertFalse(state_mod.has_exact_trailer("msg", ""))
        self.assertTrue(state_mod.has_exact_trailer("subject\n\nPlainMarker\n", "PlainMarker"))
        self.assertFalse(state_mod.has_exact_trailer("PlainMarker\n\nBody only", "PlainMarker"))

        pr = {
            "headRefName": "feat/x",
            "headRefOid": SHA_1,
            "baseRefName": "main",
            "isDraft": True,
            "isCrossRepository": True,
            "author": {"login": "zunsxl"},
        }
        bad_cfg = {"project": {"defaultBase": "main"}, "releasePipeline": {"dispatch": {"targetBase": "bad..base"}}}
        self.assertEqual(state_mod.check_pr_eligibility(pr, bad_cfg), "invalid_target_base")

        open_cfg = {
            "project": {"defaultBase": "main"},
            "releasePipeline": {
                "dispatch": {"targetBase": "main", "allowedAuthors": ["zunsxl"], "skipDrafts": False, "skipForks": False}
            },
        }
        self.assertIsNone(state_mod.check_pr_eligibility(pr, open_cfg))
        self.assertEqual(state_mod.check_pr_eligibility({**pr, "author": "bad"}, open_cfg), "author_not_allowed")

    def test_safe_extract_tar_links_traversal_and_options(self) -> None:
        dest = self.tmp / "extract"
        dest.mkdir()
        for kind, target in (("sym", "elsewhere"), ("lnk", "elsewhere")):
            archive = _make_tar_bytes([(kind, "bad_link", target)])
            with self.assertRaisesRegex(ValueError, "Refusing link member"):
                state_mod.safe_extract_tar(archive, dest)

        escape = _make_tar_bytes([("file", "../escape.txt", "boom")])
        with self.assertRaisesRegex(ValueError, "escapes destination"):
            state_mod.safe_extract_tar(escape, dest)

        good = _make_tar_bytes(
            [
                ("dir", "sub", ""),
                ("file", "sub/ok.txt", "data"),
                ("file", state_mod.TRUSTED_MANIFEST_NAME, "{}"),
            ]
        )
        hashes: dict[str, str] = {}
        state_mod.safe_extract_tar(good, dest, hashes_out=hashes)
        self.assertEqual(list(hashes), ["sub/ok.txt"])
        dest2 = self.tmp / "extract_no_hash"
        dest2.mkdir()
        state_mod.safe_extract_tar(good, dest2, hashes_out=None)
        self.assertEqual((dest2 / "sub" / "ok.txt").read_text(encoding="utf-8"), "data")

    def test_junction_blob_sha_and_expected_blobs_validation(self) -> None:
        sample = self.tmp / "blob.txt"
        sample.write_bytes(b"abc")
        expected_blob = hashlib.sha1(b"blob 3\0abc").hexdigest()
        self.assertEqual(state_mod._git_blob_sha1(sample), expected_blob)

        with mock.patch.object(os.path, "isjunction", side_effect=OSError("bad"), create=True):
            self.assertTrue(state_mod._is_junction_path(sample))
        with mock.patch.object(os.path, "isjunction", None, create=True):
            self.assertFalse(state_mod._is_junction_path(sample))
        with mock.patch.object(Path, "is_symlink", return_value=True):
            self.assertTrue(state_mod._is_link_or_junction(sample))

        self.assertIsNone(state_mod._get_expected_trusted_blobs(self._repo, "short"))
        with mock.patch.object(state_mod, "run_cmd", side_effect=RuntimeError("git err")):
            self.assertIsNone(state_mod._get_expected_trusted_blobs(self._repo, SHA_1))

        bad_trees = [
            "",
            "no-tab-line\x00",
            "100644 blob\tfile.py\x00",
            f"120000 blob {SHA_1}\tlink.py\x00",
            f"100644 tree {SHA_1}\tdir\x00",
            f"100644 blob {SHA_1}\t/abs.py\x00",
            f"100644 blob {SHA_1}\ta/../b.py\x00",
        ]
        for raw in bad_trees:
            with self.subTest(raw=raw), mock.patch.object(state_mod, "run_cmd", return_value=raw):
                self.assertIsNone(state_mod._get_expected_trusted_blobs(self._repo, SHA_1))

    def test_manifest_scan_and_verify_cache_edge_cases(self) -> None:
        stage = self.tmp / "stage"
        stage.mkdir()
        (stage / "a.txt").write_text("hello", encoding="utf-8")
        (stage / state_mod.TRUSTED_MANIFEST_NAME).write_text("old", encoding="utf-8")

        with mock.patch.object(state_mod, "_is_link_or_junction", return_value=True):
            with self.assertRaisesRegex(ValueError, "Unexpected symlink or junction"):
                state_mod._write_trusted_manifest(stage, SHA_1)

        state_mod._write_trusted_manifest(stage, SHA_1, precomputed_hashes=None)
        manifest = state_mod.load_json(stage / state_mod.TRUSTED_MANIFEST_NAME)
        self.assertEqual(list(manifest["files"]), ["a.txt"])

        with mock.patch.object(state_mod, "_is_link_or_junction", side_effect=[False, True]):
            with self.assertRaisesRegex(ValueError, "Unexpected symlink or junction"):
                state_mod._write_trusted_manifest(stage, SHA_1, precomputed_hashes=None)

        with mock.patch.object(state_mod, "_is_junction_path", return_value=True):
            self.assertIsNone(state_mod._scan_trusted_dir_and_hash(stage, manifest["files"]))
        with mock.patch.object(state_mod, "_is_junction_path", side_effect=[False, True]):
            self.assertIsNone(state_mod._scan_trusted_dir_and_hash(stage, manifest["files"]))

        fake_entry = mock.Mock(path=str(stage / "fifo"), name="fifo")
        fake_entry.is_symlink.return_value = False
        fake_entry.is_dir.return_value = False
        fake_entry.is_file.return_value = False
        cm = mock.MagicMock()
        cm.__enter__.return_value = iter([fake_entry])
        with mock.patch.object(os, "scandir", return_value=cm):
            self.assertIsNone(state_mod._scan_trusted_dir_and_hash(stage, manifest["files"]))
        with mock.patch.object(os, "scandir", side_effect=OSError("denied")):
            self.assertIsNone(state_mod._scan_trusted_dir_and_hash(stage, manifest["files"]))

        self.assertFalse(state_mod.verify_trusted_cache(self.tmp / "missing", SHA_1, self._repo))
        bad_dir = self.tmp / "bad_cache"
        bad_dir.mkdir()
        self.assertFalse(state_mod.verify_trusted_cache(bad_dir, SHA_1, self._repo))
        mpath = bad_dir / state_mod.TRUSTED_MANIFEST_NAME
        for body in (
            "{corrupt",
            json.dumps({"schemaVersion": 9, "trustedSha": SHA_1, "files": {"a": "0" * 64}}),
            json.dumps({"schemaVersion": 1, "trustedSha": SHA_1, "files": {}}),
            json.dumps({"schemaVersion": 1, "trustedSha": SHA_1, "files": {"a": "not-sha256"}}),
            json.dumps({"schemaVersion": 1, "trustedSha": SHA_1, "files": {"../a": "0" * 64}}),
        ):
            mpath.write_text(body, encoding="utf-8")
            self.assertFalse(state_mod.verify_trusted_cache(bad_dir, SHA_1, self._repo))

        with mock.patch.object(state_mod, "_get_expected_trusted_blobs", return_value=None):
            self.assertFalse(state_mod.verify_trusted_cache(stage, SHA_1, self._repo))

    def test_publish_staged_trusted_dir_junction_and_rollback(self) -> None:
        stage1 = self.tmp / "stage1"
        stage1.mkdir()
        (stage1 / "f.txt").write_text("1", encoding="utf-8")
        dest1 = self.tmp / "junc1"
        dest1.write_text("placeholder", encoding="utf-8")
        with mock.patch.object(state_mod, "_is_link_or_junction", return_value=True):
            self.assertEqual(state_mod._publish_staged_trusted_dir(stage1, dest1), dest1)
        self.assertTrue((dest1 / "f.txt").is_file())

        stage2 = self.tmp / "stage2"
        stage2.mkdir()
        dest2 = self.tmp / "junc2"
        dest2.mkdir()
        with (
            mock.patch.object(state_mod, "_is_link_or_junction", return_value=True),
            mock.patch.object(Path, "unlink", side_effect=OSError("is dir")),
        ):
            self.assertEqual(state_mod._publish_staged_trusted_dir(stage2, dest2), dest2)

        stage3 = self.tmp / "stage3"
        stage3.mkdir()
        dest3 = self.tmp / "live3"
        dest3.mkdir()
        (dest3 / "orig.txt").write_text("keep", encoding="utf-8")
        real_rename = state_mod._rename_dir_with_retry

        def fail_promote(src: Path, dst: Path) -> None:
            if src == stage3:
                raise OSError("promote failed")
            real_rename(src, dst)

        with mock.patch.object(state_mod, "_rename_dir_with_retry", side_effect=fail_promote):
            with self.assertRaises(OSError):
                state_mod._publish_staged_trusted_dir(stage3, dest3)
        self.assertTrue((dest3 / "orig.txt").is_file())

        def fail_promote_and_restore(src: Path, dst: Path) -> None:
            if src == stage3 or ".retired-" in src.name:
                raise OSError("both failed")
            real_rename(src, dst)

        with mock.patch.object(state_mod, "_rename_dir_with_retry", side_effect=fail_promote_and_restore):
            with self.assertRaises(OSError):
                state_mod._publish_staged_trusted_dir(stage3, dest3)

    def test_export_trusted_coveragerc_cache_hit_default_dest_and_cleanup(self) -> None:
        default_root = self.tmp / "default_trusted_root"
        with mock.patch.object(state_mod, "DEFAULT_TRUSTED_ROOT_DIR", str(default_root)):
            rc, out1_raw, _ = _capture_main(
                state_mod.main, ["export-trusted", "--repo", str(self._repo), "--ref", "HEAD"]
            )
            self.assertEqual(rc, 0)
            out1 = json.loads(out1_raw)
            dest = Path(out1["trustedRoot"])
            self.assertEqual(dest, default_root / out1["trustedSha"][:12])
            self.assertFalse(out1["cacheHit"])
            self.assertTrue((dest / ".coveragerc").is_file())
            manifest = state_mod.load_json(dest / state_mod.TRUSTED_MANIFEST_NAME)
            self.assertIn(".coveragerc", manifest["files"])

            _, out2_raw, _ = _capture_main(
                state_mod.main, ["export-trusted", "--repo", str(self._repo), "--ref", "HEAD", "--dest", str(dest)]
            )
            self.assertTrue(json.loads(out2_raw)["cacheHit"])

            (dest / ".coveragerc").write_text("[run]\ntampered = True\n", encoding="utf-8")
            _, out3_raw, _ = _capture_main(
                state_mod.main, ["export-trusted", "--repo", str(self._repo), "--ref", "HEAD", "--dest", str(dest)]
            )
            self.assertFalse(json.loads(out3_raw)["cacheHit"])
            self.assertIn("parallel = True", (dest / ".coveragerc").read_text(encoding="utf-8"))

        with mock.patch.object(state_mod, "run_cmd", return_value="not-a-sha"):
            with self.assertRaisesRegex(ValueError, "Could not resolve commit"):
                state_mod.main(["export-trusted", "--repo", str(self._repo), "--ref", "HEAD", "--dest", str(dest)])

        bad_dest = self.tmp / "cleanup_dest"
        with (
            mock.patch.object(state_mod, "run_cmd", side_effect=[SHA_1, "", "", b""]),
            mock.patch.object(state_mod, "safe_extract_tar", side_effect=RuntimeError("extract boom")),
        ):
            with self.assertRaisesRegex(RuntimeError, "extract boom"):
                state_mod.main(["export-trusted", "--repo", str(self._repo), "--ref", "HEAD", "--dest", str(bad_dest)])
        self.assertEqual(list(self.tmp.glob(".cleanup_dest-*.tmp")), [])

    def test_tech_debt_formatting_headings_and_cli_file_input(self) -> None:
        self.assertEqual(state_mod.slugify("!!!"), "item")
        marker, line = state_mod.format_tech_debt_line(
            5, SHA_1, {"path": "a.py", "title": "Fix", "slug": "Custom Slug", "details": ""}
        )
        self.assertIn("custom-slug", marker)
        self.assertNotIn(" —  ", line)

        self.assertEqual(state_mod.insert_under_heading("abc\n", "## Missing", []), "abc\n")
        added_missing = state_mod.insert_under_heading("# Title", "## Advisory & Tech Debt", ["- [ ] one"])
        self.assertIn("## Advisory & Tech Debt\n\n- [ ] one\n", added_missing)

        multiline_doc = (
            "# Debt\n\n## Unresolved Blockers\n<!--\nmulti-line\ncomment\n-->\n\n## Advisory & Tech Debt\n"
        )
        inserted = state_mod.insert_under_heading(multiline_doc, "## Unresolved Blockers", ["- [ ] item"])
        self.assertIn("-->\n\n- [ ] item\n\n## Advisory & Tech Debt\n", inserted)

        adjacent_headings = "## Unresolved Blockers\n\n## Advisory & Tech Debt\n"
        inserted_adj = state_mod.insert_under_heading(adjacent_headings, "## Unresolved Blockers", ["- [ ] adj"])
        self.assertIn("## Unresolved Blockers\n\n- [ ] adj\n\n## Advisory & Tech Debt\n", inserted_adj)

        inside = self.tmp / "docs" / "debt.md"
        self.assertEqual(state_mod.resolve_contained_file(self.tmp, str(inside)), inside.resolve())
        with self.assertRaises(ValueError):
            state_mod.resolve_contained_file(self.tmp, str(self.tmp.parent / "outside.md"))

        empty_res = state_mod.append_tech_debt(self.tmp, "docs/empty.md", 5, SHA_1, [])
        self.assertEqual(empty_res["added"], 0)
        self.assertFalse((self.tmp / "docs" / "empty.md").exists())

        dup_items = [
            {"path": "a.py", "rule": "PY-1", "title": "Dup"},
            {"path": "a.py", "rule": "PY-1", "title": "Dup"},
        ]
        items_file = self.tmp / "items.json"
        items_file.write_text(json.dumps(dup_items), encoding="utf-8")
        rc, out_raw, _ = _capture_main(
            state_mod.main,
            [
                "append-tech-debt",
                "--repo",
                str(self.tmp),
                "--file",
                "docs/debt.md",
                "--pr",
                "9",
                "--sha",
                SHA_1,
                "--items-json",
                str(items_file),
            ],
        )
        self.assertEqual(rc, 0)
        parsed = json.loads(out_raw)
        self.assertEqual((parsed["added"], parsed["skipped_duplicates"]), (1, 1))

        bad_items = self.tmp / "bad.json"
        bad_items.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Expected JSON list"):
            state_mod.main(
                ["append-tech-debt", "--repo", str(self.tmp), "--pr", "9", "--sha", SHA_1, "--items-json", str(bad_items)]
            )


class TestReleasePipelineReleaseCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def _write_repo_files(self, repo: Path, version: str = "0.2.16") -> None:
        repo.mkdir(parents=True, exist_ok=True)
        (repo / "VERSION").write_text(f"{version}\n", encoding="utf-8", newline="\n")
        (repo / "Config").mkdir(exist_ok=True)
        (repo / "Config" / "DefaultGame.ini").write_text(
            "[/Script/Other.Section]\nKey=1\n"
            "[/Script/EngineSettings.GeneralProjectSettings]\n"
            f"ProjectVersion={version} ; keep\n",
            encoding="utf-8",
            newline="\n",
        )
        notices = repo / "Build" / "Notices" / "ThirdPartyNotices"
        notices.mkdir(parents=True, exist_ok=True)
        ofl = "\n".join(rel_mod.OFL_REQUIRED_CLAUSES)
        (repo / "Build" / "Notices" / "NOTICES.txt").write_text(
            f"FreeType Source Sans 3 2023 Adobe Kaisei Tokumin\n{ofl}\n", encoding="utf-8"
        )
        (notices / "MurimBody-OFL-1.1.txt").write_text(f"Source Sans 3 2023 Adobe\n{ofl}\n", encoding="utf-8")
        (notices / "MurimDisplay-OFL-1.1.txt").write_text(
            f"Kaisei Tokumin 2020 The Kaisei Project Authors\n{ofl}\n", encoding="utf-8"
        )

    def test_semver_config_paths_and_version_errors(self) -> None:
        with self.assertRaises(ValueError):
            rel_mod.parse_semver("1.2")

        with mock.patch.object(
            rel_mod.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(["tool"], 4, stdout="out\n", stderr="err\n"),
        ):
            with self.assertRaises(rel_mod.CommandError) as err:
                rel_mod.run_cmd(["tool"])
        self.assertEqual(err.exception.returncode, 4)
        self.assertIn("out", err.exception.full_output)

        cfg = rel_mod.get_release_config({"releasePipeline": {"release": "bad"}})
        self.assertEqual(cfg["platform"], "Win64")
        self.assertEqual(rel_mod.normalize_repo_rel_path("././Source\\A.cpp"), "Source/A.cpp")
        matched = rel_mod.match_build_paths(["", "  ", "Source/A.cpp"], {**cfg, "buildPathPrefixes": ["Source"]})
        self.assertEqual(matched, ["Source/A.cpp"])

        empty_repo = self.tmp / "empty_repo"
        empty_repo.mkdir()
        with self.assertRaises(FileNotFoundError):
            rel_mod.read_version_file(empty_repo)
        with self.assertRaises(FileNotFoundError):
            rel_mod.read_default_game_ini_version(empty_repo)
        with self.assertRaises(FileNotFoundError):
            rel_mod.write_version_files(empty_repo, "0.2.17")

        (empty_repo / "Config").mkdir()
        (empty_repo / "Config" / "DefaultGame.ini").write_text("[Other]\nFoo=1\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            rel_mod.read_default_game_ini_version(empty_repo)
        with self.assertRaises(ValueError):
            rel_mod.write_version_files(empty_repo, "0.2.17")

        repo = self.tmp / "ver_repo"
        self._write_repo_files(repo, "0.2.16")
        (repo / "VERSION").unlink()
        modified = rel_mod.write_version_files(repo, "0.2.17")
        self.assertEqual(modified, ["VERSION", "Config/DefaultGame.ini"])
        self.assertIn("; keep", (repo / "Config" / "DefaultGame.ini").read_text(encoding="utf-8"))

    def test_tags_selection_env_and_worktree_branches(self) -> None:
        self.assertIsNone(rel_mod._extract_semver_tag("release-1.0.0", "v"))
        self.assertIsNone(rel_mod._extract_semver_tag("vnot-semver", "v"))

        remote_out = "badline\nabc\trefs/heads/main\nabc\trefs/tags/v0.2.19\n"
        with mock.patch.object(
            rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["git"], 0, stdout=remote_out, stderr="")
        ):
            self.assertEqual(rel_mod._collect_remote_tag_versions(self.tmp, "v"), {(0, 2, 19)})

        with mock.patch.object(
            rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["gh"], 0, stdout="{}", stderr="")
        ):
            with self.assertRaisesRegex(ValueError, "Expected JSON list"):
                rel_mod._collect_gh_release_versions("org/repo", "v")

        self.assertEqual(
            rel_mod.select_target_version("0.2.16", "0.2.16", {(0, 2, 16)}, auto_bump_patch=False),
            (False, "0.2.16", False, "tag_already_exists"),
        )

        with self.assertRaisesRegex(ValueError, "Unsafe base ref"):
            rel_mod.get_changed_files(self.tmp, "bad..ref", "HEAD")
        with self.assertRaisesRegex(ValueError, "Unsafe head ref"):
            rel_mod.get_changed_files(self.tmp, "main", "bad..ref")

        self.assertEqual(rel_mod.parse_env_file(self.tmp / "missing.env"), {})
        env_file = self.tmp / ".env.local"
        env_file.write_text("# c\nnot-valid-line\nexport FOO='bar'\nPLAIN=baz\n", encoding="utf-8")
        self.assertEqual(rel_mod.parse_env_file(env_file), {"FOO": "bar", "PLAIN": "baz"})

        with mock.patch.object(rel_mod, "run_cmd", side_effect=RuntimeError("not a repo")):
            self.assertIsNone(rel_mod.find_main_worktree_root(self.tmp))
        with mock.patch.object(
            rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["git"], 0, stdout="/bare/repo.git\n", stderr="")
        ):
            self.assertIsNone(rel_mod.find_main_worktree_root(self.tmp))

    def test_build_lock_mirror_uat_and_ue_build_branches(self) -> None:
        lock_file = self.tmp / "build.lock"
        ticks = iter([0.0, 0.0, 20.0])
        with (
            mock.patch.object(state_mod, "_lock_fd", side_effect=OSError("busy")),
            mock.patch.object(rel_mod.time, "monotonic", side_effect=lambda: next(ticks)),
            mock.patch.object(rel_mod.time, "sleep"),
        ):
            with self.assertRaises(TimeoutError):
                with rel_mod.acquire_build_lock(lock_file, timeout_sec=5.0):
                    pass

        mirror_dir = self.tmp / "mirror"
        ddc_dir = self.tmp / "ddc"
        with mock.patch.object(rel_mod.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "robocopy.exe not found"):
                rel_mod.sync_windows_mirror(self.tmp, mirror_dir, ddc_dir)

        with (
            mock.patch.object(rel_mod.shutil, "which", return_value="robocopy.exe"),
            mock.patch.object(rel_mod, "run_cmd") as run_mock,
        ):
            rel_mod.sync_windows_mirror(self.tmp, mirror_dir, ddc_dir)
        self.assertTrue(mirror_dir.is_dir())
        self.assertTrue(ddc_dir.is_dir())
        self.assertEqual(run_mock.call_args.kwargs["allowed_codes"], frozenset(range(8)))

        ue_root = self.tmp / "UE"
        uat_file = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        uat_file.parent.mkdir(parents=True)
        uat_file.write_text("@echo off\n", encoding="utf-8")
        self.assertEqual(rel_mod.resolve_ue_uat({"UE_UAT": str(self.tmp / "missing"), "UE_ROOT": str(ue_root)}), uat_file)
        with self.assertRaises(FileNotFoundError):
            rel_mod.resolve_ue_uat({})

        stage_dir = self.tmp / "stage"
        (stage_dir / "old").mkdir(parents=True)
        seen_cmds: list[tuple[list[str], dict[str, str]]] = []

        def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen_cmds.append((cmd, dict(kwargs.get("env") or {})))
            return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

        with mock.patch.object(rel_mod, "run_cmd", side_effect=fake_run), mock.patch.object(rel_mod.os, "name", "posix"):
            rel_mod.run_ue_build_cook_run(uat_file, self.tmp / "P.uproject", stage_dir, "Win64", "Development", ddc_dir)
        self.assertEqual(seen_cmds[0][0][0], str(uat_file))
        self.assertNotIn("-nodebuginfo", seen_cmds[0][0])
        self.assertEqual(seen_cmds[0][1]["UE-LocalDataCachePath"], str(ddc_dir))

    def test_staging_and_verify_packaged_zip_error_branches(self) -> None:
        s1 = self.tmp / "s1"
        (s1 / "WindowsNoEditor" / "Engine").mkdir(parents=True)
        self.assertEqual(rel_mod.locate_staged_windows_root(s1), s1 / "WindowsNoEditor")
        s2 = self.tmp / "s2"
        s2.mkdir()
        (s2 / "Game.exe").write_bytes(b"MZ")
        self.assertEqual(rel_mod.locate_staged_windows_root(s2), s2)
        with self.assertRaises(FileNotFoundError):
            rel_mod.locate_staged_windows_root(self.tmp / "s3")

        empty_repo = self.tmp / "no_notices"
        empty_repo.mkdir()
        with self.assertRaises(FileNotFoundError):
            rel_mod.stage_release_notices(empty_repo, s2)

        good_repo = self.tmp / "with_notices"
        self._write_repo_files(good_repo)
        (s2 / "ThirdPartyNotices").mkdir()
        (s2 / "ThirdPartyNotices" / "stale.txt").write_text("stale", encoding="utf-8")
        rel_mod.stage_release_notices(good_repo, s2)
        self.assertFalse((s2 / "ThirdPartyNotices" / "stale.txt").exists())

        self.assertIn("Release ZIP not found", rel_mod.verify_packaged_zip(self.tmp / "nope.zip", "P", "App", "Shipping")[0])

        bad_zip = self.tmp / "bad_notices.zip"
        with zipfile.ZipFile(bad_zip, "w") as zf:
            zf.writestr("P/NOTICES.txt", b"   ")
            zf.writestr("P/ThirdPartyNotices/MurimBody-OFL-1.1.txt", b"\xff\xfe")
        errs = rel_mod.verify_packaged_zip(bad_zip, "P", "App", "Shipping")
        self.assertTrue(any("Missing executable" in e for e in errs))
        self.assertTrue(any("Archive entry is empty" in e for e in errs))
        self.assertTrue(any("Invalid UTF-8" in e for e in errs))
        self.assertTrue(any("Missing required archive entry" in e for e in errs))

        weak_zip = self.tmp / "weak_notices.zip"
        with zipfile.ZipFile(weak_zip, "w") as zf:
            zf.writestr("P/App.exe", b"MZ")
            zf.writestr("P/NOTICES.txt", "incomplete notice")
            zf.writestr("P/ThirdPartyNotices/MurimBody-OFL-1.1.txt", "incomplete body")
            zf.writestr("P/ThirdPartyNotices/MurimDisplay-OFL-1.1.txt", "incomplete display")
        weak_errs = rel_mod.verify_packaged_zip(weak_zip, "P", "App", "Shipping")
        self.assertTrue(any("missing SIL OFL 1.1 clause" in e for e in weak_errs))
        self.assertTrue(any("NOTICES.txt missing token" in e for e in weak_errs))
        self.assertTrue(any("MurimBody-OFL-1.1.txt missing token" in e for e in weak_errs))
        self.assertTrue(any("MurimDisplay-OFL-1.1.txt missing token" in e for e in weak_errs))

    def test_merge_checkout_and_publish_release_branches(self) -> None:
        self.assertEqual(rel_mod.resolve_pr_title("", 1, ""), "")

        with self.assertRaisesRegex(ValueError, "Invalid --commit SHA"):
            rel_mod.resolve_merge_commit(self.tmp, "org/repo", "main", 5, "bad")

        with mock.patch.object(
            rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["gh"], 0, stdout=f"{SHA_1}\n", stderr="")
        ):
            self.assertEqual(rel_mod.resolve_merge_commit(self.tmp, "org/repo", "main", 5, None), SHA_1)

        with mock.patch.object(
            rel_mod,
            "run_cmd",
            side_effect=[
                subprocess.CompletedProcess(["gh"], 0, stdout="\n", stderr=""),
                subprocess.CompletedProcess(["git"], 0, stdout=f"{SHA_2}\n", stderr=""),
            ],
        ):
            self.assertEqual(rel_mod.resolve_merge_commit(self.tmp, "org/repo", "main", 5, None), SHA_2)

        with mock.patch.object(
            rel_mod,
            "run_cmd",
            side_effect=[
                subprocess.CompletedProcess(["gh"], 0, stdout="", stderr=""),
                subprocess.CompletedProcess(["git"], 0, stdout="invalid", stderr=""),
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "Could not resolve merge commit"):
                rel_mod.resolve_merge_commit(self.tmp, "org/repo", "main", 5, None)

        with self.assertRaisesRegex(ValueError, "Unsafe base branch"):
            rel_mod.prepare_merge_checkout(self.tmp, "bad..branch", SHA_1, "0.2.16")

        with mock.patch.object(
            rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["git"], 0, stdout=" M a.txt\n", stderr="")
        ):
            with self.assertRaisesRegex(RuntimeError, "not clean"):
                rel_mod.prepare_merge_checkout(self.tmp, "main", SHA_1, "0.2.16")

        repo = self.tmp / "chk_repo"
        self._write_repo_files(repo, "0.2.16")
        with (
            mock.patch.object(rel_mod, "run_cmd", return_value=subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")) as rc_mock,
            mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(["git"], 0, stdout="git-lfs/3", stderr="")),
        ):
            with self.assertRaisesRegex(RuntimeError, "version mismatch"):
                rel_mod.prepare_merge_checkout(repo, "main", SHA_1, "0.2.99")
        self.assertTrue(any("lfs" in call.args[0] for call in rc_mock.call_args_list))

        zip_p = self.tmp / "a.zip"
        sha_p = self.tmp / "a.zip.sha256"
        zip_p.write_bytes(b"zip")
        sha_p.write_text("00", encoding="utf-8")

        with (
            mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="")),
            mock.patch.object(
                rel_mod,
                "run_cmd",
                return_value=subprocess.CompletedProcess(["gh"], 0, stdout="https://github.com/o/r/releases/v1\n", stderr=""),
            ) as pub_mock,
        ):
            url = rel_mod.publish_github_release("o/r", "v1", SHA_1, "Title", "Notes", zip_p, sha_p, True, True)
        self.assertEqual(url, "https://github.com/o/r/releases/v1")
        self.assertIn("--draft", pub_mock.call_args.args[0])
        self.assertIn("--prerelease", pub_mock.call_args.args[0])

        with (
            mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="")),
            mock.patch.object(
                rel_mod,
                "run_cmd",
                side_effect=[
                    subprocess.CompletedProcess(["gh"], 0, stdout="created\n", stderr=""),
                    subprocess.CompletedProcess(["gh"], 0, stdout="https://github.com/o/r/releases/v2\n", stderr=""),
                ],
            ),
        ):
            self.assertEqual(
                rel_mod.publish_github_release("o/r", "v2", SHA_1, "Title", "Notes", zip_p, sha_p, False, False),
                "https://github.com/o/r/releases/v2",
            )

    def test_plan_output_dir_and_build_and_release_cli_branches(self) -> None:
        repo = self.tmp / "plan_repo"
        self._write_repo_files(repo, "0.2.16")
        cfg_path = _make_release_config_file(self.tmp)

        with self.assertRaisesRegex(ValueError, "Unsafe base ref"):
            rel_mod.main(["plan", "--config", str(cfg_path), "--repo", str(repo), "--base", "a..b"])
        with self.assertRaisesRegex(ValueError, "Unsafe head ref"):
            rel_mod.main(["plan", "--config", str(cfg_path), "--repo", str(repo), "--head", "a..b"])

        with (
            mock.patch.object(rel_mod, "get_changed_files", return_value=["docs/readme.md"]),
            mock.patch.object(rel_mod, "collect_existing_versions", side_effect=RuntimeError("ignored")),
        ):
            _, skip_local, _ = _capture_main(
                rel_mod.main, ["plan", "--config", str(cfg_path), "--repo", str(repo), "--skip-remote-check"]
            )
            self.assertFalse(json.loads(skip_local)["shouldBuildRelease"])

        with mock.patch.object(rel_mod, "get_changed_files", return_value=["docs/readme.md"]):
            _, skip_remote, _ = _capture_main(rel_mod.main, ["plan", "--config", str(cfg_path), "--repo", str(repo)])
            self.assertFalse(json.loads(skip_remote)["shouldBuildRelease"])

        with (
            mock.patch.object(rel_mod, "get_changed_files", return_value=["Source/A.cpp"]),
            mock.patch.object(rel_mod, "collect_existing_versions", return_value={(0, 2, 16)}),
        ):
            _, build_remote, _ = _capture_main(rel_mod.main, ["plan", "--config", str(cfg_path), "--repo", str(repo)])
            self.assertEqual(json.loads(build_remote)["targetVersion"], "0.2.17")

        cfg_always = _make_release_config_file(self.tmp, buildAndReleaseOnGameChanges=False)
        with (
            mock.patch.object(rel_mod, "get_changed_files", return_value=["docs/readme.md"]),
            mock.patch.object(rel_mod, "collect_existing_versions", return_value=set()),
        ):
            _, always_out, _ = _capture_main(rel_mod.main, ["plan", "--config", str(cfg_always), "--repo", str(repo)])
            self.assertTrue(json.loads(always_out)["shouldBuildRelease"])

        mirror = self.tmp / "parent" / "mirror"
        self.assertEqual(rel_mod.resolve_output_dir({"TWOM_RELEASE_OUT_DIR": str(self.tmp / "env_out")}, None, None), (self.tmp / "env_out").resolve())
        self.assertEqual(rel_mod.resolve_output_dir({}, mirror, None), mirror.parent.resolve())
        self.assertEqual(rel_mod.resolve_output_dir({}, None, None), Path("~/.t3/murim-releases").expanduser().resolve())

        cfg_mirror = _make_release_config_file(self.tmp, useWinMirror=True)
        uat = self.tmp / "RunUAT.bat"
        uat.write_text("@echo off\n", encoding="utf-8")
        notes = self.tmp / "notes.md"
        notes.write_text("Custom release notes\n", encoding="utf-8")

        def fake_build(uat_p: Path, proj_p: Path, stage_d: Path, plat: str, ccfg: str, ddc: Path | None) -> float:
            win = stage_d / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ")
            return 0.4

        env_map = {
            "UE_UAT": str(uat),
            "TWOM_WIN_MIRROR_DIR": str(mirror),
            "TWOM_UE_DDC_DIR": str(self.tmp / "ddc"),
        }
        with (
            mock.patch.object(rel_mod, "load_machine_env", return_value=env_map),
            mock.patch.object(rel_mod, "prepare_merge_checkout"),
            mock.patch.object(rel_mod, "sync_windows_mirror") as sync_mock,
            mock.patch.object(rel_mod, "run_ue_build_cook_run", side_effect=fake_build),
        ):
            rc, rel_out, _ = _capture_main(
                rel_mod.main,
                [
                    "build-and-release",
                    "--config",
                    str(cfg_mirror),
                    "--repo",
                    str(repo),
                    "--pr",
                    "88",
                    "--commit",
                    SHA_1,
                    "--version",
                    "0.2.16",
                    "--title",
                    "Test Release",
                    "--notes-file",
                    str(notes),
                    "--skip-release",
                ],
            )
        self.assertEqual(rc, 0)
        sync_mock.assert_called_once()
        self.assertEqual(json.loads(rel_out)["releaseUrl"], "")


class TestReleasePipelineFlowCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.trusted = self.tmp / "trusted"
        (self.trusted / "quality-gates").mkdir(parents=True)
        (self.trusted / "quality-gates" / "requirements-ci.txt").write_text("fakepkg==1.0\n", encoding="utf-8")
        (self.trusted / state_mod.TRUSTED_MANIFEST_NAME).write_text(
            json.dumps({"trustedSha": SHA_1}), encoding="utf-8"
        )
        self.cfg_path, self.pipe = _make_flow_pipeline(self.tmp)

    def test_git_gh_and_gate_python_error_branches(self) -> None:
        with mock.patch.object(
            flow.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(["git"], 128, stdout="", stderr="not a git repo"),
        ):
            with self.assertRaisesRegex(RuntimeError, "git rev-parse failed"):
                flow.git(self.tmp, "rev-parse", "HEAD")

        blocked = flow.collect_findings({"gates": [{"gate": "GateX", "blocked_reasons": ["missing tool"], "findings": []}]})
        self.assertEqual(blocked[0]["check"], "BLOCKED")

        with mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 0, stdout="bad\n", stderr="")):
            with self.assertRaisesRegex(RuntimeError, "Could not resolve"):
                flow.rev_parse(self.tmp, "HEAD")

        with mock.patch.object(state_mod, "run_cmd", return_value="gh ok") as rc_mock:
            self.assertEqual(flow.gh("--version"), "gh ok")
            rc_mock.assert_called_once_with(["gh", "--version"], timeout=60)

        with mock.patch.object(flow.subprocess, "run", return_value=subprocess.CompletedProcess(["py"], 0)) as sp_mock:
            self.assertTrue(flow.has_packages(sys.executable, {"pkg": "1.0"}))
            sp_mock.assert_called_once()

        self.assertEqual(flow._gate_python_exe_mtime_ns(str(self.tmp / "no-such-exe")), 0)

        stamp = self.tmp / "resolved.json"
        stamp.write_text("{corrupt", encoding="utf-8")
        self.assertEqual(flow._load_gate_python_stamp(stamp), {})

        flow.write_json(stamp, {f"k{i}": f"/py/{i}" for i in range(flow._GATE_PYTHON_STAMP_LIMIT + 1)})
        flow._save_gate_python_stamp(stamp, "k-new", "/py/new")
        self.assertEqual(len(flow._load_gate_python_stamp(stamp)), flow._GATE_PYTHON_STAMP_LIMIT)

        with mock.patch.object(flow, "write_json", side_effect=OSError("ro")):
            flow._save_gate_python_stamp(stamp, "k-err", "/py/err")

        flow._GATE_PYTHON_CACHE.clear()
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(state_mod, "DEFAULT_STATE_FILE", str(self.tmp / "s.json")),
            mock.patch.object(flow, "has_packages", return_value=False),
            mock.patch.object(
                flow.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(["py"], 1, stdout="", stderr="venv failed"),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "Could not prepare Python"):
                flow.gate_python()

        with (
            mock.patch.object(flow, "gate_python", return_value=sys.executable),
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(
                flow.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(["py"], 1, stdout="not-json", stderr="boom"),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "Gate runner crashed"):
                flow.run_gate_runner(self.tmp, ["repo-hygiene"])

        with (
            mock.patch.object(flow, "author_env", return_value={}),
            mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 128, stdout="", stderr="bad ref")),
            mock.patch.object(flow, "git_paths", return_value=[]),
        ):
            with self.assertRaisesRegex(RuntimeError, "git merge failed"):
                flow.merge_commit(self.tmp, "origin/missing")

    def test_summarize_report_gate_sha_and_webhook_errors(self) -> None:
        many = [flow.make_finding("G", "PY-5", "LOW", f"a{i}.py:1", "msg", "fix") for i in range(55)]
        report = {
            "pr": 7,
            "result": "findings",
            "headSha": SHA_1,
            "baseSha": SHA_2,
            "parked": 2,
            "artOwed": ["art/a.png"],
            "findings": many,
            "gates": [{"gate": "G", "decision": "WARN", "counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 55}}],
        }
        summary = flow.summarize_report(report)
        self.assertIn("2 medium or low finding(s)", summary)
        self.assertIn("needs its real art files", summary)
        self.assertIn("and 5 more", summary)

        rc, _, err = _capture_main(
            flow.main,
            ["--config", str(self.cfg_path), "gate", "--repo", str(self.tmp), "--pr", "1", "--head-sha", "short"],
        )
        self.assertEqual(rc, 2)
        self.assertIn("Expected a full head SHA", err)

        resp_302 = mock.MagicMock()
        resp_302.__enter__.return_value.status = 302
        with (
            mock.patch.object(flow.urllib.request, "urlopen", return_value=resp_302),
            mock.patch.object(flow.time, "sleep"),
        ):
            with self.assertRaisesRegex(flow.PipelineStop, "HTTP 302"):
                flow.post_signed_webhook("https://hook.invalid", "sec", {"ok": 1}, ())

        with (
            mock.patch.object(flow.urllib.request, "urlopen", side_effect=urllib.error.URLError("down")),
            mock.patch.object(flow.time, "sleep"),
        ):
            with self.assertRaisesRegex(flow.PipelineStop, "URLError"):
                flow.post_signed_webhook("https://hook.invalid", "sec", {"ok": 1}, (1,))

        resp_202 = mock.MagicMock()
        resp_202.__enter__.return_value.status = 202
        err_429 = urllib.error.HTTPError("https://hook.invalid", 429, "limit", {}, None)
        with (
            mock.patch.object(flow.urllib.request, "urlopen", side_effect=[err_429, resp_202]),
            mock.patch.object(flow.time, "sleep"),
        ):
            flow.post_signed_webhook("https://hook.invalid", "sec", {"ok": 1}, (1,))

    def test_settle_collect_outcomes_and_take_step_branches(self) -> None:
        now = state_mod.utc_now()
        state = state_mod.load_state(self.pipe.state_path)
        lease1 = state_mod.take_lease(state, 10, SHA_1, "remediate", now, 60)
        outcome = flow.settle(self.pipe, state, 10, SHA_1, "exhausted", "no provider field")
        self.assertEqual(outcome, "failed")

        lease2 = state_mod.take_lease(state, 11, SHA_1, "remediate", now, 60)
        state["prs"]["11"]["shas"][SHA_1]["attempts"] = self.pipe.max_attempts
        lease3 = state_mod.take_lease(state, 12, SHA_2, "remediate", now, 60)
        state_mod.save_state(self.pipe.state_path, state)

        def fake_status(_pipe: flow.Pipeline, sha: str) -> tuple[str, str, str]:
            if sha == SHA_1:
                return ("failed", "crashed", lease2["token"][:8])
            return ("working", "still going", lease3["token"][:8])

        with (
            mock.patch.object(flow, "read_status", side_effect=fake_status),
            mock.patch.object(flow, "comment") as comment_mock,
        ):
            flow.collect_outcomes(self.pipe)
        comment_mock.assert_called_once()
        self.assertIn("not merged", comment_mock.call_args.args[2])

        # Owned lease lost between read and lock
        lease4 = state_mod.take_lease(state, 13, SHA_1, "remediate", now, 60)
        state_mod.save_state(self.pipe.state_path, state)
        with (
            mock.patch.object(flow, "read_status", return_value=("failed", "err", lease4["token"][:8])),
            mock.patch.object(state_mod, "owned_lease", return_value=None),
        ):
            flow.collect_outcomes(self.pipe)

        # take_step skip_reason and concurrency limit
        _, tight_pipe = _make_flow_pipeline(self.tmp / "tight", maxConcurrentRemediations=1)
        st = state_mod.load_state(tight_pipe.state_path)
        state_mod.take_lease(st, 20, SHA_1, "remediate", now, 60)
        state_mod.save_state(tight_pipe.state_path, st)
        self.assertIsNone(flow.take_step(tight_pipe, {"number": 20, "headRefOid": SHA_1}, "remediate"))
        self.assertIsNone(flow.take_step(tight_pipe, {"number": 21, "headRefOid": SHA_2}, "remediate"))

        # cmd_next hits "another run holds the slot" when take_step returns None
        pr = {"number": 21, "headRefOid": SHA_2, "url": "https://example.invalid/21", "headRefName": "feat/21"}
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(flow, "collect_outcomes"),
            mock.patch.object(flow, "gh", return_value=f"{SHA_1}\n"),
            mock.patch.object(flow, "fetch_open_prs", return_value=[pr]),
            mock.patch.object(flow, "free_prs", return_value=([pr], [])),
            mock.patch.object(flow, "assess", return_value={"step": "merge", "report": {"findings": []}}),
            mock.patch.object(flow, "take_step", return_value=None),
        ):
            rc, out_raw, _ = _capture_main(flow.main, ["--config", str(self.cfg_path), "next", "--repo", str(self.tmp)])
        self.assertEqual(rc, 0)
        self.assertIn("another run holds the slot", json.loads(out_raw)["waiting"][0]["reason"])
        self.assertIsNotNone(lease1["token"])

    def test_finish_on_host_spawn_detached_and_assess_branches(self) -> None:
        pr = {"number": 5, "headRefOid": SHA_1, "headRefName": "feat/x"}
        report = {"baseSha": SHA_2, "artOwed": ["art/a.png"]}
        saved = flow.host_report_path(self.pipe, pr, report)
        flow.write_json(saved, {"cached": True})
        self.assertEqual(flow.finish_on_host(self.pipe, self.tmp, pr, report), {"cached": True})

        saved.unlink()
        with mock.patch.object(flow, "fetch_remote_head", return_value=SHA_2):
            with self.assertRaisesRegex(RuntimeError, "PR moved"):
                flow.finish_on_host(self.pipe, self.tmp, pr, report)

        log_path = self.tmp / "detached.log"
        with mock.patch.object(flow.os, "name", "posix"), mock.patch.object(flow.subprocess, "Popen") as popen_mock:
            flow.spawn_detached(["echo", "hi"], log_path, self.tmp)
        self.assertTrue(popen_mock.call_args.kwargs["start_new_session"])

        with (
            mock.patch.object(flow.os, "name", "nt"),
            mock.patch.object(flow.subprocess, "DETACHED_PROCESS", 8, create=True),
            mock.patch.object(flow.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, create=True),
            mock.patch.object(flow.subprocess, "CREATE_BREAKAWAY_FROM_JOB", 16777216, create=True),
            mock.patch.object(flow.subprocess, "Popen", side_effect=[PermissionError("no breakaway"), mock.Mock()]) as popen_nt,
        ):
            flow.spawn_detached(["echo", "hi"], log_path, self.tmp)
        self.assertEqual(popen_nt.call_count, 2)

        spent_report = {
            "result": "findings",
            "baseSha": SHA_2,
            "artOwed": [],
            "findings": [flow.make_finding("G", "PY-5", "LOW", "a.py:1", "m", "f")],
        }
        with (
            mock.patch.object(flow, "newest_report_artifact", return_value={"id": 1}),
            mock.patch.object(flow, "download_report", return_value=spent_report),
            mock.patch.object(flow, "gh", return_value=f"fix\n\n{self.pipe.trailer}\n"),
        ):
            step = flow.assess(self.pipe, pr, SHA_1)
        self.assertEqual(step["step"], "regate")

    def test_prepare_verify_push_comment_and_finish_error_branches(self) -> None:
        with self.assertRaisesRegex(flow.PipelineStop, "Unsafe branch name"):
            flow.fetch_remote_head(self.pipe, self.tmp, "bad..branch")

        with (
            mock.patch.object(flow, "gh_json", return_value={"number": 5, "url": "u", "headRefName": "b", "headRefOid": SHA_2}),
            mock.patch.object(flow, "newest_report_artifact", return_value=None),
        ):
            with self.assertRaisesRegex(flow.PipelineStop, "gate report for this PR head is gone"):
                flow.load_report(self.pipe, self.tmp, 5, SHA_1)

        with (
            mock.patch.object(flow, "gh_json", return_value={"number": 5, "url": "u", "headRefName": "b", "headRefOid": SHA_1}),
            mock.patch.object(flow, "newest_report_artifact", return_value={"id": 1}),
            mock.patch.object(flow, "download_report", return_value={"artOwed": ["a.png"], "findings": []}),
            mock.patch.object(flow, "finish_on_host", return_value={"artOwed": [], "findings": [], "done": True}) as foh,
        ):
            loaded = flow.load_report(self.pipe, self.tmp, 5, SHA_1)
        self.assertTrue(loaded["done"])
        foh.assert_called_once()

        folder = self.pipe.session_dir(5, SHA_1)
        flow.write_json(folder / "session.json", {"already": True})
        prep_args = ["--config", str(self.cfg_path), "prepare", "--pr", "5", "--lease-token", "tok", "--head-sha", SHA_1, "--repo", str(self.tmp)]
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(flow, "adopt_lease"),
            mock.patch.object(flow, "load_report", return_value={"headBranch": "b", "url": "u", "findings": []}),
        ):
            rc, _, err = _capture_main(flow.main, prep_args)
            self.assertEqual(rc, 2)
            self.assertIn("already had its one remediation pass", err)

            (folder / "session.json").unlink()
            with mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 0, stdout=" M dirty\n", stderr="")):
                rc2, _, err2 = _capture_main(flow.main, prep_args)
            self.assertEqual(rc2, 2)
            self.assertIn("clean checkout", err2)

            with (
                mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")),
                mock.patch.object(flow, "rev_parse", return_value=SHA_1),
                mock.patch.object(flow, "fetch_remote_head", return_value=SHA_2),
            ):
                rc3, out3, _ = _capture_main(flow.main, prep_args)
            self.assertEqual(rc3, 0)
            self.assertEqual(json.loads(out3)["status"], "moved")

        self.assertEqual(flow.new_security_findings(self.tmp, ["missing.py"], {"findings": []}), [])

        session = {"headBranch": "feat/x", "remoteSha": SHA_1}
        with mock.patch.object(flow, "rev_parse", return_value=SHA_1):
            self.assertTrue(flow.push_branch(self.tmp, self.pipe, session))
        with (
            mock.patch.object(flow, "rev_parse", return_value=SHA_2),
            mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 1, stdout="", stderr="rejected")),
            mock.patch.object(flow, "fetch_remote_head", return_value="3" * 40),
        ):
            self.assertFalse(flow.push_branch(self.tmp, self.pipe, session))
        with (
            mock.patch.object(flow, "rev_parse", return_value=SHA_2),
            mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 1, stdout="", stderr="net err")),
            mock.patch.object(flow, "fetch_remote_head", return_value=SHA_1),
        ):
            with self.assertRaisesRegex(RuntimeError, "Push failed: net err"):
                flow.push_branch(self.tmp, self.pipe, session)

        # cmd_verify emits moved when push_branch returns False
        flow.write_json(folder / "session.json", {"pr": 5, "headBranch": "feat/x", "remoteSha": SHA_1, "findings": [], "conflicts": {}, "rescues": 0, "resolved": [], "undone": []})
        ver_args = ["--config", str(self.cfg_path), "verify", "--pr", "5", "--lease-token", "tok", "--head-sha", SHA_1, "--repo", str(self.tmp)]
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(flow, "hold_lease"),
            mock.patch.object(flow, "require_current"),
            mock.patch.object(flow, "fetch_remote_head", return_value=SHA_1),
            mock.patch.object(flow, "commit_worker_fixes", return_value=None),
            mock.patch.object(flow, "merge_latest_main", return_value=[]),
            mock.patch.object(flow, "rerun_gates", return_value=[]),
            mock.patch.object(flow, "log_leftovers"),
            mock.patch.object(flow, "push_branch", return_value=False),
        ):
            rc_v, out_v, _ = _capture_main(flow.main, ver_args)
        self.assertEqual(rc_v, 0)
        self.assertEqual(json.loads(out_v)["status"], "moved")

        # outcome_comment >15 leftovers + comment exception logging + cmd_finish unowned lease
        left = [flow.make_finding("G", "PY-5", "LOW", f"f{i}.py:1", "m", "f") for i in range(18)]
        body = flow.outcome_comment("merged", "", {"findings": left, "leftovers": left, "resolved": []})
        self.assertIn("and 3 more", body)

        err_buf = io.StringIO()
        with mock.patch.object(flow, "gh", side_effect=RuntimeError("api down")), contextlib.redirect_stderr(err_buf):
            flow.comment(self.pipe, 5, "hello")
        self.assertIn("Could not comment on PR #5", err_buf.getvalue())

        fin_args = ["--config", str(self.cfg_path), "finish", "--pr", "99", "--lease-token", "wrong", "--head-sha", SHA_1, "--outcome", "failed"]
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", self.trusted),
            mock.patch.object(flow, "gh_json", return_value={"state": "OPEN", "headRefOid": SHA_1, "mergeCommit": None}),
        ):
            rc_f, _, err_f = _capture_main(flow.main, fin_args)
        self.assertEqual(rc_f, 2)
        self.assertIn("no longer owns PR #99", err_f)


if __name__ == "__main__":
    unittest.main()
