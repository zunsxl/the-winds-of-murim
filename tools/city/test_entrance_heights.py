"""New buildings near a street on the map can still sit far above or below it."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import district_design as dd

SHAPE = [[-300, -300], [300, -300], [300, 300], [-300, 300]]
LINK = dict(id="LNK_TEST", widthCm=400, pointsCm=[[-5000, 0, 1000], [5000, 0, 1000]])
TEXT = "Dressed stone rises from the kerb to the open counter"


def lot(z):
    """Door faces the street, 700 cm from its near edge."""
    return dict(centerCm=[0, 1200, z], yawDeg=0, streetLinkId="LNK_TEST")


def found(z, **record):
    return "\n".join(dd.check_approach("BLD_X", lot(z), SHAPE, LINK, record or None))


class Entrances(unittest.TestCase):
    def test_one_step_needs_no_record(self):
        for z in (982, 1000, 1018):
            self.assertEqual(found(z), "")

    def test_height_is_reported_in_both_directions(self):
        self.assertIn("55 cm below LNK_TEST", found(945))
        self.assertIn("60 cm above LNK_TEST", found(1060))

    def test_steps_must_be_low_enough_and_fit(self):
        good = dict(streetCm=1000, by="steps", reads=TEXT)
        self.assertEqual(found(945, rises=4, **good), "")
        self.assertIn("at least 4 steps", found(945, rises=3, **good))
        self.assertIn("do not fit", found(1600, rises=34, **good))
        self.assertEqual(found(1600, rises=34, viaCm=[[600, 900], [600, 600]], joinCm=[0, 150], **good), "")

    def test_ramp_slope(self):
        ramp = dict(streetCm=1000, by="ramp", reads=TEXT)
        self.assertEqual(found(1100, **ramp), "")
        self.assertIn("steeper than 18", found(1300, **ramp))

    def test_records_are_measured(self):
        self.assertIn("measured 1000", found(945, streetCm=950, by="steps", rises=4, reads=TEXT))
        self.assertIn("missing decision", found(945, streetCm=1000, by="steps", rises=4, reads=""))
        self.assertIn("short of LNK_TEST", found(945, streetCm=1000, by="steps", rises=4, reads=TEXT, joinCm=[0, 700]))
        self.assertIn("steps or ramp", found(945, streetCm=1000, by="magic", reads=TEXT))
        self.assertIn("finite", found(945, streetCm=1000, by="steps", rises=4, reads=TEXT, joinCm=[0]))

    def test_street_height_follows_the_slope(self):
        line = [[0, 0, 0], [100, 0, 50], [200, 0, 50]]
        self.assertEqual([dd.street_height(line, v) for v in (0, 50, 150, 900)], [0, 25, 50, 50])


if __name__ == "__main__":
    unittest.main()
