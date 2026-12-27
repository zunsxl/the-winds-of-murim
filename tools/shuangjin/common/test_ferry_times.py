"""Tests for the ferry board."""

import unittest

from tools.shuangjin.common.ferry_times import format_wait, next_departure


class FerryTest(unittest.TestCase):
    def test_during_the_day(self) -> None:
        self.assertEqual(next_departure(6 * 60), 0)
        self.assertEqual(next_departure(6 * 60 + 10), 30)

    def test_before_the_first_boat(self) -> None:
        self.assertEqual(next_departure(5 * 60), 60)

    def test_board_text(self) -> None:
        self.assertEqual(format_wait(65), "1 h 05")


if __name__ == "__main__":
    unittest.main()
