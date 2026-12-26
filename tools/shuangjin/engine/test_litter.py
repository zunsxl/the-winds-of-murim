"""The launchers take back what a killed editor leaves in the project config. No Unreal launch."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import run


class EditorLitter(unittest.TestCase):
    TOKEN = b"[Section]\r\nKey=1\r\n\r\n[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]\r\nSecurityToken=AB12\r\n"

    def config(self, root):
        path = Path(root) / "Config/DefaultEngine.ini"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.TOKEN)
        return path

    def test_every_way_out_of_a_launch_cleans_the_config(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(run, ROOT=Path(tmp), LOGS=Path(tmp) / "logs"):
            for ending in (KeyboardInterrupt, OSError, None):
                path = self.config(tmp)  # already dirty from a run that was killed

                def editor(*args):
                    self.assertEqual(path.read_bytes(), b"[Section]\nKey=1\n")  # cleaned before the start
                    self.config(tmp)
                    if ending:
                        raise ending
                    return 0

                with self.subTest(ending=ending), patch.object(run, "run_editor", side_effect=editor):
                    if ending:
                        with self.assertRaises(ending):
                            run.launch([], "x.log", {})
                    else:
                        self.assertEqual(run.launch([], "x.log", {}), 0)
                    self.assertEqual(path.read_bytes(), b"[Section]\nKey=1\n")

    def test_a_killed_run_does_not_mark_the_next_build_dirty(self):
        from tools.shuangjin.engine import capture
        with tempfile.TemporaryDirectory() as tmp:
            path = self.config(tmp)
            seen = []
            with patch.object(capture, "ROOT", Path(tmp)), patch.object(capture, "city_inputs", return_value={}), \
                    patch.object(capture, "git", side_effect=lambda *a: seen.append(path.read_bytes()) or ""):
                capture.build_facts()
            self.assertEqual(set(seen), {b"[Section]\nKey=1\n"})
            run.strip_editor_litter(Path(tmp) / "nowhere")  # no config, nothing to do


if __name__ == "__main__":
    unittest.main()
