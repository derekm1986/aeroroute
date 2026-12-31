# This file parses the cycle.json file that comes with the nav data
# cycle.json file must be in AIRAC directory

import json
from dataclasses import dataclass
from datetime import date

from paths import AIRAC_FOLDER


@dataclass(frozen=True)
class Cycle:
    """
    Stores which AIRAC cycle the nav data is from, and the dates it is valid
    """
    identifier: str  # such as 2612
    revision: str
    valid_from: date
    valid_to: date  # last day it is valid

    def is_valid_on(self, day: date) -> bool:
        return self.valid_from <= day <= self.valid_to


def cycle_maker() -> Cycle:

    with open(AIRAC_FOLDER / "cycle.json", "r", encoding="utf-8") as cycle_file:
        contents = json.load(cycle_file)

    valid_from, valid_to = contents["validityPeriod"].split("/")  # 2026-11-26/2026-12-23

    return Cycle(contents["cycle"], contents["revision"], date.fromisoformat(valid_from), date.fromisoformat(valid_to))
