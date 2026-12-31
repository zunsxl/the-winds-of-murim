"""Keep the review leads tied to the right model, look and lighting."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.residents import look_audit as audit


class Comparisons(unittest.TestCase):
    def test_matrix_and_nearest_use_same_model_and_setting(self):
        rows = [dict(id=i, model=model) for i, model in enumerate((1, 2, 2, 1, 1), 1)]
        views = list(product(("epic", "low"), ("noon", "night")))
        # Each frame ID stands for a constant grid. Different settings have
        # known multiples of the same distances, including a matching pair.
        values = (1, 5, 7, 3, 3)
        frames = {i: {(p, "figure", light): v * scale for scale, (p, light) in enumerate(views, 1)}
                  for i, v in enumerate(values, 1)}
        with TemporaryDirectory() as tmp, patch.object(audit, "samples", lambda v, h: np.array([[v, 0, 0]] * 50)):
            path = Path(tmp) / "pairs.tsv"
            audit.matrix(frames, rows, views, path)
            self.assertEqual(path.read_text(encoding="utf8").splitlines(), [
                "model\ta\tb\tepic-noon\tepic-night\tlow-noon\tlow-night",
                "1\t1\t4\t2.0\t4.0\t6.0\t8.0",
                "1\t1\t5\t2.0\t4.0\t6.0\t8.0",
                "1\t4\t5\t0.0\t0.0\t0.0\t0.0",
                "2\t2\t3\t2.0\t4.0\t6.0\t8.0",
            ])
            nearest = list(audit.closest(frames, rows, "low", "night"))
            self.assertEqual([(r["a"], r["b"], r["p75"]) for r in nearest], [(4, 5, 0.), (2, 3, 8.)])


if __name__ == "__main__":
    unittest.main()
