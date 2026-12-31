"""Tests that the data files are found no matter where the program was started from."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tests.nav_fixtures  # noqa: F401  # puts src on the path
from parsers import airports_parser, ats_parser, cdr_parser, cycle_parser, navaids_parser, waypoints_parser  # type: ignore

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
READERS = {
    'data/AIRAC/Airports.txt': airports_parser.airport_dict_maker,
    'data/AIRAC/ATS.txt': ats_parser.airway_dict_maker,
    'data/AIRAC/Navaids.txt': navaids_parser.navaid_dict_maker,
    'data/AIRAC/Waypoints.txt': waypoints_parser.waypoint_dict_maker,
    'data/AIRAC/cycle.json': cycle_parser.cycle_maker,
    'data/routes/codedswap_db.csv': cdr_parser.cdr_dict_maker,
}


class PathTests(unittest.TestCase):
    def test_files_are_found_from_another_folder(self):
        start_folder = os.getcwd()
        self.addCleanup(os.chdir, start_folder)

        with tempfile.TemporaryDirectory() as other_folder:
            os.chdir(other_folder)
            for name, reader in READERS.items():
                with self.subTest(name=name), mock.patch('builtins.open', side_effect=FileNotFoundError) as opened:
                    self.assertRaises(FileNotFoundError, reader)
                    self.assertEqual(Path(opened.call_args.args[0]), PROJECT_FOLDER / name)
            os.chdir(start_folder)  # Windows can't delete the folder while we are in it


if __name__ == '__main__':
    unittest.main()
