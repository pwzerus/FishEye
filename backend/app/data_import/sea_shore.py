"""Build the sea's shore the map knows "by the sea" from.

By the sea the map doesn't say "No lakes in this view" (the product owner,
2026-12-27, standing at Oceanside's harbor). The coastal spots can't answer
that: in most states only a third to a half of the shore has one within 3 km.
The county outlines FishEye already ships can (app/data/us_counties.json.gz,
Census Bureau, public domain, cut at the shoreline): where a coastal state's
county has no county on its other side, that side is the sea. The Great Lakes
and the land borders with Canada and Mexico are left out by `not_sea`.

    python -m app.data_import.sea_shore

writes frontend/public/geo/sea-shore.json: the cells of 0.01 degree (about
1 km) that hold shore, by row. "3320": [-11740, 1] is the cells whose
south-west corners are 33.20, -117.40 and 33.20, -117.39: a row's first
cell, then the step to each next one.
"""
from __future__ import annotations

import json
import math
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from app.data_import.coastal_spots import COASTAL
from app.services.counties import County, CountyIndex, load

OUT = Path(__file__).resolve().parents[3] / "frontend" / "public" / "geo" / "sea-shore.json"
CELLS_PER_DEGREE = 100
STEP_M = 400.0  # an outline is tested this often...
# ...this far to each side: past the slivers between neighbours that
# simplifying each outline on its own (~100 m) leaves.
SIDE_M = 400.0
_LAT_M = 110_574.0
_LNG_M = 111_320.0

Cell = tuple[int, int]


def not_sea(state: str, lat: float, lng: float) -> bool:
    """The outer edges of coastal states that are not on the sea."""
    if state == "NY":
        return lat > 41.6  # Lake Erie, Lake Ontario, Quebec, Lake Champlain
    if state == "ME":
        return lat > 45.2  # Quebec, New Brunswick
    if state == "NH":
        return lat > 43.3  # Quebec
    if state == "WA":
        return lat > 48.99  # British Columbia
    if state == "CA":
        return lat < 32.72 and lng > -117.12  # Baja California
    if state == "TX":
        return lng < -98.0 or (lat < 26.0 and lng < -97.2)  # the Rio Grande
    if state == "AK":
        return abs(lng + 141.0) < 0.02  # Yukon
    return False


def shore_cells(index: CountyIndex, counties: Iterable[County]) -> set[Cell]:
    cells: set[Cell] = set()
    for c in counties:
        for ring in c.rings:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                lng_m = _LNG_M * math.cos(math.radians(y1))
                dx, dy = (x2 - x1) * lng_m, (y2 - y1) * _LAT_M
                length = math.hypot(dx, dy)
                if length == 0:
                    continue
                side_x, side_y = -dy / length * SIDE_M / lng_m, dx / length * SIDE_M / _LAT_M
                n = max(1, round(length / STEP_M))
                for i in range(n):
                    f = (i + 0.5) / n
                    x, y = x1 + (x2 - x1) * f, y1 + (y2 - y1) * f
                    if not_sea(c.state, y, x):
                        continue
                    if index.at(y + side_y, x + side_x) and index.at(y - side_y, x - side_x):
                        continue
                    cells.add((math.floor(y * CELLS_PER_DEGREE), math.floor(x * CELLS_PER_DEGREE)))
    return cells


def rows_of(cells: set[Cell]) -> dict[str, list[int]]:
    rows: dict[int, list[int]] = {}
    for row, col in sorted(cells):
        rows.setdefault(row, []).append(col)
    return {str(row): [cols[0], *(b - a for a, b in zip(cols, cols[1:]))] for row, cols in rows.items()}


_index: CountyIndex | None = None


def _part(geoids: list[str]) -> set[Cell]:
    global _index
    _index = _index or load()
    return shore_cells(_index, [_index.by_geoid[g] for g in geoids])


def main() -> int:
    counties = [c for c in load().by_geoid.values() if c.state in COASTAL]
    # The longest outlines first, dealt out so no worker gets all of Alaska's.
    counties.sort(key=lambda c: -sum(len(r) for r in c.rings))
    parts = [[c.geoid for c in counties[k::48]] for k in range(48)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        cells = set().union(*pool.map(_part, parts))
    OUT.write_text(
        json.dumps(
            {
                "source": "US Census Bureau, cb_2024_us_county_500k (public domain); backend app/data_import/sea_shore.py",
                "rows": rows_of(cells),
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
        newline="\n",
    )
    print(f"{len(cells)} cells, {OUT.stat().st_size // 1024} KB: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
