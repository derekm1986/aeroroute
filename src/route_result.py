"""
The answer that compute_route gives for every route string
"""
from dataclasses import dataclass, field


@dataclass
class RouteItem:
    """
    one item of a route, and what the program decided it was
    """
    name: str
    type: str  # airport, point, airway, SID or STAR
    latitude: float | None = None  # airways, SIDs and STARs don't have a position
    longitude: float | None = None
    points: list["RouteItem"] = field(default_factory=list)  # points passed along an airway


@dataclass
class RouteResult:
    """
    ok is True if there is a distance, otherwise error says what went wrong
    dataclasses.asdict() turns this into plain data, for JSON
    """
    ok: bool
    distance: float | None = None  # nautical miles
    route: list[RouteItem] | None = None
    error: str | None = None
    cycle: str | None = None  # AIRAC cycle of the nav data, None if it is unknown
