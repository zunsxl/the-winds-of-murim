"""The editor modules must be the ones compiled from the source on disk. No compiler and no Unreal."""
import contextlib
import io
import json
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

    def build(self, code=0, during=None):
        def compiler(*args, **kwargs):
            self.assertFalse(self.receipt.exists())  # nobody may rely on the old one while it runs
            (during or self.modules)()
            return SimpleNamespace(returncode=code, stdout=self.output)

        with patch.multiple(build_cpp, ROOT=self.root, Lock=contextlib.nullcontext,
                            env_local=lambda: {"UE_ROOT": "ue"}), \
                patch.object(build_cpp.subprocess, "run", side_effect=compiler), \
                contextlib.redirect_stdout(io.StringIO()):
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

    def test_a_damaged_receipt_is_no_proof(self):
        self.build()
        for text in ("", "{", "[]", "{}", "null"):
            self.receipt.write_text(text)
            self.assertTrue(compiled.stale(self.root), text)


if __name__ == "__main__":
    unittest.main()
