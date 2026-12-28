"""The sea's shore from county outlines (app/data_import/sea_shore.py)."""
from __future__ import annotations

from app.data_import.sea_shore import not_sea, rows_of, shore_cells
from app.services.counties import County, CountyIndex


def _box(geoid: str, state: str, w: float, s: float, e: float, n: float) -> County:
    return County(geoid, geoid, state, (((w, s), (e, s), (e, n), (w, n)),), (w, s, e, n))


def test_shore_is_where_no_county_is_on_the_other_side():
    # Two counties side by side; the west one's west edge is the only sea here.
    west, east = _box("1", "OR", -124.0, 44.0, -123.9, 44.1), _box("2", "OR", -123.9, 44.0, -123.8, 44.1)
    around = [_box("3", "OR", -124.0, 43.9, -123.8, 44.0), _box("4", "OR", -124.0, 44.1, -123.8, 44.2),
              _box("5", "ID", -123.8, 43.9, -123.7, 44.2)]
    index = CountyIndex([west, east, *around])
    cells = shore_cells(index, [west, east])
    assert {row for row, _ in cells} == set(range(4400, 4410))
    assert {col for _, col in cells} <= {-12401, -12400}


def test_land_borders_and_great_lakes_are_not_the_sea():
    assert not_sea("NY", 42.88, -78.88) and not not_sea("NY", 40.57, -73.98)  # Buffalo, Coney Island
    assert not_sea("TX", 27.5, -99.5) and not not_sea("TX", 29.29, -94.79)  # Laredo, Galveston
    assert not_sea("CA", 32.55, -117.04) and not not_sea("CA", 33.2, -117.39)  # San Ysidro, Oceanside


def test_a_row_is_its_first_cell_then_steps():
    assert rows_of({(3320, -11739), (3320, -11740), (3320, -11700), (3319, -5)}) == {
        "3319": [-5], "3320": [-11740, 1, 39]}
