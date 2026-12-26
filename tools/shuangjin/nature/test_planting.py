"""Check local planting edits and plant silhouettes without a DCC or mesh cache."""
import copy
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common.frame import ue
from tools.shuangjin.nature import placement, window


class PlantingTests(unittest.TestCase):
    def test_replant_only_changes_the_original_clump(self):
        clump = {"mesh": "SM_Grass_Tall_B", "at": [3731.1, -225.8, 951.0], "yaw": 264.4,
                 "pitch": -28.7, "roll": -26.8, "scale": .848}
        neighbour = dict(clump, at=[3731.2, -225.8, 951.0])
        original = copy.deepcopy(neighbour)
        with patch.object(placement.ground, "height", return_value=9.661) as height:
            for _ in range(2):
                placement.replant([clump, neighbour])
            height.assert_called_once_with(263.6, 270.9)
        self.assertEqual(neighbour, original)
        self.assertEqual(clump, {"mesh": "SM_Grass_Tall_B", "at": [3860., -410., 963.1], "yaw": 264.4, "scale": .848})

    def test_a_leaf_can_span_the_whole_view_with_every_corner_outside(self):
        # A broad leaf card centred on a ray that reaches the estuary at 400 m.
        east, south, z = window.V["eye"]
        yaw = math.radians(153)
        at = ue(east + 30 * math.cos(yaw), south + 30 * math.sin(yaw), z * (1 - 30 / 400))
        card = {"mesh": "leaf", "at": at, "yaw": 153, "cull": 1}
        above = dict(card, at=(*at[:2], at[2] + 300))
        vertices = np.array([[0, -1, -1], [0, 1, -1], [0, 1, 1], [0, -1, 1]], float)
        man = {"leaf": {"group": "Plants", "min": [0, -1, -1], "max": [0, 1, 1]}}
        with patch.dict(window._mesh, {"leaf": (vertices, [(0, 1, 2, 3)])}):
            self.assertEqual(window.estuary([card, above], man), {0})


if __name__ == "__main__":
    unittest.main()
