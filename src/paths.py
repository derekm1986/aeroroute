# This file works out where the project's files are, no matter where the program was started from

from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
AIRAC_FOLDER = PROJECT_FOLDER / "data" / "AIRAC"
ROUTES_FOLDER = PROJECT_FOLDER / "data" / "routes"
