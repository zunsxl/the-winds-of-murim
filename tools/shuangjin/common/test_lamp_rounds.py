"""Tests for the lamplighter's round."""

import unittest

from tools.shuangjin.common.lamp_rounds import round_minutes


class RoundTest(unittest.TestCase):
    def test_a_street_of_ten_lamps(self) -> None:
        self.assertEqual(round_minutes(10, 144.0), 9.5)


if __name__ == "__main__":
    unittest.main()
