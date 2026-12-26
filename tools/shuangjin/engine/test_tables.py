"""The table check run alone must tell its caller about faults."""
import contextlib
import io
import unittest
from unittest.mock import patch

from tools.shuangjin.engine import tables


class TableCheck(unittest.TestCase):
    def test_faults_reach_the_exit_code(self):
        for faults, code in (([], 0), (["houses.json[3]: no manifest row for SM_Gone"], 1)):
            with patch.object(tables, "read", return_value=({"mesh": []}, faults)), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(tables.main(), code)
            self.assertIn(faults[0].split(": ")[1] if faults else "no problems", out.getvalue())


if __name__ == "__main__":
    unittest.main()
