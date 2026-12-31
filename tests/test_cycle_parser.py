"""Tests for reading the AIRAC cycle file."""
import unittest
from datetime import date
from unittest import mock

import tests.nav_fixtures  # puts src on the path

from parsers import cycle_parser  # type: ignore

CYCLE_FILE = '{"cycle": "2612", "revision": "1", "provider": "JEPPESEN", "validityPeriod": "2026-11-26/2026-12-23"}'


class CycleParserTests(unittest.TestCase):
    def setUp(self):
        with mock.patch('builtins.open', mock.mock_open(read_data=CYCLE_FILE)):
            self.cycle = cycle_parser.cycle_maker()

    def test_cycle_is_read(self):
        self.assertEqual(self.cycle, cycle_parser.Cycle('2612', '1', date(2026, 11, 26), date(2026, 12, 23)))

    def test_first_and_last_day_are_valid(self):
        cases = {date(2026, 11, 25): False, date(2026, 11, 26): True, date(2026, 12, 23): True, date(2026, 12, 24): False}
        for day, expected in cases.items():
            with self.subTest(day=day):
                self.assertEqual(self.cycle.is_valid_on(day), expected)


if __name__ == '__main__':
    unittest.main()
