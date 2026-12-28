"""The editor modules must be the ones compiled from the source on disk. No compiler and no Unreal."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.shuangjin.engine import build_cpp, compiled


class EditorBuild(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.code = self.write("Source/MurimGame/Weather.cpp", b"int rain = 1;\r\n")
        self.project = self.write("TheWindsOfMurim.uproject", b"{}")
        self.receipt = self.root / compiled.RECEIPT
        self.output = "Result: Succeeded"

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def modules(self, content=b"dll"):
        for name in ("MurimCore", "MurimGame"):
            self.write(f"Binaries/Win64/UnrealEditor-{name}.dll", content + name.encode())
        listed = {name: f"UnrealEditor-{name}.dll" for name in ("MurimCore", "MurimGame")}
        self.write("Binaries/Win64/UnrealEditor.modules", json.dumps({"Modules": listed}).encode())

    def build(self, code=0, during=None, args=()):
        def compiler(*args, **kwargs):
            self.assertFalse(self.receipt.exists())  # nobody may rely on the old one while it runs
            (during or self.modules)()
            return SimpleNamespace(returncode=code, stdout=self.output)

        with patch.multiple(build_cpp, ROOT=self.root, Lock=contextlib.nullcontext,
                            env_local=lambda: {"UE_ROOT": "ue"}), \
                patch.object(build_cpp.subprocess, "run", side_effect=compiler), \
                patch.object(sys, "argv", ["build_cpp.py", *args]), \
                contextlib.redirect_stdout(io.StringIO()) as self.printed:
            return build_cpp.main()

    def test_only_a_clean_build_of_this_source_is_current(self):
        self.modules()
        self.assertIn("no usable editor build receipt", compiled.stale(self.root))  # modules alone prove nothing
        self.assertEqual(self.build(), 0)
        self.assertEqual(compiled.stale(self.root), "")
        self.code.write_bytes(b"int rain = 1;\n")
        self.assertEqual(compiled.stale(self.root), "")  # line endings are no change
        self.code.write_bytes(b"this does not compile")
        self.assertIn("Source changed", compiled.stale(self.root))
        self.code.write_bytes(b"int rain = 1;\n")
        added = self.write("Source/MurimGame/New.cpp", b"")
        self.assertIn("Source changed", compiled.stale(self.root))
        added.unlink()
        self.project.write_bytes(b'{"Plugins": []}')
        self.assertIn("project file", compiled.stale(self.root))
        self.project.write_bytes(b"{}")
        self.modules(b"from elsewhere")
        self.assertIn("not the ones that were compiled", compiled.stale(self.root))
        (self.root / "Binaries/Win64/UnrealEditor-MurimCore.dll").unlink()
        self.assertIn("modules are missing", compiled.stale(self.root))

    def test_a_failed_or_overtaken_build_leaves_no_receipt(self):
        self.assertEqual(self.build(), 0)
        self.assertEqual(self.build(code=6), 6)
        self.assertFalse(self.receipt.exists())

        def edited():
            self.modules()
            self.code.write_bytes(b"int rain = 2;\n")

        self.assertNotEqual(self.build(during=edited), 0)
        self.assertFalse(self.receipt.exists())
        self.assertNotEqual(self.build(during=(self.root / "Binaries/Win64/UnrealEditor.modules").unlink), 0)
        self.assertFalse(self.receipt.exists())

    def test_a_compiler_that_skips_a_changed_file_gets_no_receipt(self):
        """The build tool goes by file times. A copy that kept an old time ends with "up to date" and the old modules."""
        self.assertEqual(self.build(), 0)
        self.code.write_bytes(b"int rain = 2;\n")
        for attempt in range(2):  # asking again changes nothing
            self.assertNotEqual(self.build(during=lambda: None), 0, attempt)
            self.assertFalse(self.receipt.exists())
            self.assertIn("--fresh", self.printed.getvalue())
        self.assertNotEqual(self.build(code=6, during=lambda: None), 0)  # nor does a failure in between
        self.assertNotEqual(self.build(during=lambda: None), 0)
        self.assertEqual(self.build(during=lambda: self.modules(b"new dll")), 0)
        self.assertEqual(compiled.stale(self.root), "")
        self.assertEqual(self.build(during=lambda: None), 0)  # unchanged source is up to date for good reason

    def test_a_fresh_build_restamps_every_source_file_and_may_give_the_same_modules(self):
        self.assertEqual(self.build(), 0)
        self.code.write_bytes(b"int rain = 1; // same machine code\n")
        os.utime(self.code, (1e9, 1e9))
        self.assertEqual(self.build(args=["--fresh"], during=lambda: self.assertGreater(self.code.stat().st_mtime, 1.7e9)), 0)
        self.assertEqual(compiled.stale(self.root), "")

    def test_verify_all_asks_for_the_receipt_before_it_starts_the_engine(self):
        bash = next((c for c in (r"C:\Program Files\Git\bin\bash.exe", None if os.name == "nt" else shutil.which("bash"))
                     if c and Path(c).is_file()), None)
        if not bash:
            self.skipTest("no POSIX shell")
        for name in ("tools/verify-all.sh", "tools/shuangjin/engine/compiled.py"):
            self.write(name, (compiled.ROOT / name).read_bytes())
        editor = self.write("editor.sh", b'#!/usr/bin/env bash\necho started >> "$(dirname "$0")/ran.txt"\n')
        editor.chmod(0o755)
        environment = {k: v for k, v in os.environ.items() if not k.startswith(("TWOM_", "UE"))}
        environment.update(UE_EDITOR_CMD=editor.as_posix(), PYTHON_VENV=Path(sys.executable).as_posix())

        def engine():
            done = subprocess.run([bash, "tools/verify-all.sh", "--suite", "engine"], cwd=self.root, env=environment,
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", check=False)
            return done.returncode, done.stdout + done.stderr

        self.modules()
        code, text = engine()
        self.assertEqual(code, 2, text)
        self.assertIn("no usable editor build receipt", text)
        self.assertFalse((self.root / "ran.txt").exists())
        self.assertEqual(self.build(), 0)
        code, text = engine()
        self.assertEqual(code, 0, text)
        self.assertTrue((self.root / "ran.txt").is_file())
        self.code.write_bytes(b"int rain = 3;\n")
        code, text = engine()
        self.assertEqual(code, 2, text)
        self.assertIn("Source changed", text)
        self.assertEqual((self.root / "ran.txt").read_text().split(), ["started"])

    def test_a_damaged_receipt_is_no_proof(self):
        self.build()
        for text in ("", "{", "[]", "{}", "null"):
            self.receipt.write_text(text)
            self.assertTrue(compiled.stale(self.root), text)

    def test_identity_records_per_file_source_hashes_and_detects_changed_files(self):
        other = self.write("Source/MurimGame/Sky.cpp", b"int sky = 1;\n")
        self.assertEqual(self.build(), 0)
        saved = json.loads(self.receipt.read_text(encoding="utf-8"))
        self.assertEqual(saved["sourceFiles"], compiled.source_file_hashes(self.root))
        self.assertEqual(saved["sourceSha256"], compiled.source_digest(self.root))
        self.assertEqual(compiled.changed_source_files(self.root), [])

        self.code.write_bytes(b"int rain = 1;\n")  # line endings only
        self.assertEqual(compiled.changed_source_files(self.root), [])

        self.code.write_bytes(b"int rain = 2;\n")
        added = self.write("Source/MurimGame/Added.cpp", b"int added = 1;\n")
        self.assertEqual(compiled.changed_source_files(self.root), [added, self.code])
        self.assertNotIn(other, compiled.changed_source_files(self.root))

        # Falls back to editor_build_last.json when editor_build.json is absent.
        last = self.receipt.with_name("editor_build_last.json")
        self.receipt.rename(last)
        self.assertEqual(compiled.changed_source_files(self.root), [added, self.code])

        # Legacy receipt without sourceFiles returns an empty list cleanly.
        saved.pop("sourceFiles")
        last.write_text(json.dumps(saved), encoding="utf-8")
        self.assertEqual(compiled.changed_source_files(self.root), [])

    def test_incremental_smart_touch_restamps_only_changed_source_files(self):
        other = self.write("Source/MurimGame/Sky.cpp", b"int sky = 1;\n")
        self.assertEqual(self.build(), 0)
        self.code.write_bytes(b"int rain = 2;\n")
        os.utime(self.code, (1e9, 1e9))
        os.utime(other, (1e9, 1e9))

        def incremental_compiler():
            self.assertGreater(self.code.stat().st_mtime, 1.7e9)
            self.assertEqual(other.stat().st_mtime, 1e9)
            self.modules(b"incremental dll")

        self.assertEqual(self.build(during=incremental_compiler), 0)
        self.assertEqual(compiled.stale(self.root), "")
        self.assertIn("touched 1 changed source file(s)", self.printed.getvalue())

    def test_legacy_receipt_without_source_files_keeps_fresh_fallback(self):
        self.assertEqual(self.build(), 0)
        saved = json.loads(self.receipt.read_text(encoding="utf-8"))
        saved.pop("sourceFiles")
        self.receipt.write_text(json.dumps(saved), encoding="utf-8")
        self.code.write_bytes(b"int rain = 2;\n")
        os.utime(self.code, (1e9, 1e9))

        def skipped_compiler():
            self.assertEqual(self.code.stat().st_mtime, 1e9)

        self.assertNotEqual(self.build(during=skipped_compiler), 0)
        self.assertFalse(self.receipt.exists())
        self.assertIn("build_cpp.py --fresh.", self.printed.getvalue())


if __name__ == "__main__":
    unittest.main()
