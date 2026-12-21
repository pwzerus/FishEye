"""Michigan DNR stocking, family fishing sites and launches (app/data_import/mi_dnr_import.py).

Network-free. Rows are shaped like the real layers' rows (trimmed), on
OpenStreetMap lakes built the way the OSM import builds them. Stocking is
matched by lake name within the county, so the lakes sit at real Michigan
points: Houghton Lake and the two Long Lakes in Roscommon County, Coldwater
Lake in Branch County.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.data_import import mi_dnr_import as mi
from app.data_import import osm_waterbody_import as osm
from app.models.waterbody import AccessPoint, SpeciesEvidence, Waterbody
from tests.test_osm_import import _lake

FETCHED = "2026-12-08T12:00:00+00:00"
MS_2019 = 1561939200000  # 2019-07-01
MS_2024 = 1719792000000  # 2024-07-01

OSM = {
    "elements": [
        _lake(1, "Houghton Lake", 44.32, -84.75, half_deg=0.03),
        _lake(2, "Coldwater Lake", 41.83, -84.99, half_deg=0.01),
        _lake(3, "Long Lake", 44.40, -84.60, half_deg=0.004),
        _lake(4, "Long Lake", 44.45, -84.65, half_deg=0.004),
    ]
}


def _family(oid, name, lat, lng, *, manages="State", modes="Shore, pier", fish="Bluegill, Largemouth Bass, Sunfish"):
    return {"attributes": {
        "OBJECTID": oid, "Waterbody_Name": name, "Waterbody_Size": "1650 acres", "Who_manages_waterbody": manages,
        "Shore__Pier__Boat_fishing": modes, "County": "Branch", "Parking": "Paved parking", "Fish_Species": fish,
        "POINT_X": lng, "POINT_Y": lat,
    }, "geometry": {"x": lng, "y": lat}}


def _launch(oid, name, water, lat, lng, *, wtype="Inland Lake", owned="DNR-PRD"):
    return {"attributes": {
        "OBJECTID": oid, "LEGACYID": f"A-{oid}", "name": name, "waterbody": water, "WaterbodyType": wtype,
        "OWNEDBY": owned, "Latitude": lat, "Longitude": lng, "nTrailerableParking": 12,
    }, "geometry": {"x": lng, "y": lat}}


def _stock(oid, water, county, species, ms, op="State Plant", wid=None):
    return {"attributes": {
        "ObjectID": oid, "County_Name": county, "Water_Body_Name": water, "waters_id": wid or abs(hash((water, county))) % 10**6,
        "SPEC_COMM_Alt": species + "   ", "stocking_date": ms, "Number_Fish_Stocked": 5000, "Operation": op,
    }}


def _cache(**files: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    return {f"{k}.json": {"fetched_at": FETCHED, "features": v} for k, v in files.items()}


def _setup(db):
    osm.run("MI", OSM, db)
    db.flush()


def _lake_named(db, name) -> Waterbody:
    return db.scalars(select(Waterbody).where(Waterbody.name == name)).one()


def test_a_family_site_confirms_the_lake_its_access_and_its_fish(db_session):
    _setup(db_session)
    s = mi.run(db_session, OSM, _cache(family_fishing=[
        _family(1, "Coldwater Lake", 41.8335, -84.9882),
        _family(2, "Coldwater Lake", 41.8250, -84.9950, manages="Private (local power company)"),
    ]))
    wb = _lake_named(db_session, "Coldwater Lake")
    assert wb.data_tier == "verified" and wb.public_access_status == "open"
    aps = [(ap.osm_ref, ap.access_type, ap.public_status, ap.parking) for ap in wb.access_points]
    assert aps == [("mi_ffw/1", "pier", "confirmed_public", True)]
    # "Sunfish" names no one fish: left out.
    assert sorted(link.species.common_name for link in wb.species_links) == ["Bluegill", "Largemouth Bass"]
    assert all(link.confidence == "confirmed" for link in wb.species_links)
    assert s.skipped["family: privately managed water"] == 1


def test_launches_open_a_lake_but_rivers_great_lakes_and_private_ones_are_left_out(db_session):
    _setup(db_session)
    s = mi.run(db_session, OSM, _cache(boating_access=[
        _launch(10, "Houghton Lake West", "Houghton Lake", 44.30, -84.77),
        _launch(11, "Muskegon River", "Muskegon River", 44.30, -84.77, wtype="River/Stream"),
        _launch(12, "Lake Michigan Ramp", "Lake Michigan", 44.30, -84.77, wtype="Great Lake"),
        _launch(13, "Club Ramp", "Houghton Lake", 44.33, -84.72, owned="Private"),
    ]))
    wb = _lake_named(db_session, "Houghton Lake")
    assert wb.public_access_status == "open"
    assert wb.data_tier != "verified"  # a launch says the public can reach it, not that it's fished
    assert [(ap.osm_ref, ap.access_type) for ap in wb.access_points] == [("mi_bas/A-10", "boat_ramp")]
    assert s.skipped["launch: Great Lake or river"] == 2 and s.skipped["launch: privately owned"] == 1


def test_stocking_matches_one_lake_of_its_name_in_its_county(db_session):
    _setup(db_session)
    s = mi.run(db_session, OSM, _cache(stocking=[
        _stock(1, "Houghton Lake", "Roscommon", "Walleye", MS_2019, wid=100),
        _stock(2, "Houghton Lake", "Roscommon", "Walleye", MS_2024, wid=100),
        _stock(3, "Houghton Lake", "Roscommon", "Rainbow trout", MS_2024, op="Private Plant (under permit)", wid=100),
        _stock(4, "Long Lake", "Roscommon", "Bluegill", MS_2024, wid=200),  # two Long Lakes there
        _stock(5, "Coldwater Lake", "Kent", "Walleye", MS_2024, wid=300),  # ours is in Branch County
    ]))
    wb = _lake_named(db_session, "Houghton Lake")
    assert wb.data_tier == "verified"
    assert wb.public_access_status != "open"  # stocking alone doesn't say where the public gets in
    assert wb.access_summary.startswith("Michigan DNR stocked fish here in 20")
    assert "no official access information" in wb.access_summary
    [link] = wb.species_links
    assert (link.species.common_name, link.confidence, link.observed_at.year) == ("Walleye", "confirmed", 2024)
    assert link.evidence == "Michigan DNR stocked Walleye here in 2024."
    assert s.stocked_lakes == 1
    assert s.stocking_unmatched == {"several lakes of that name in the county": 1, "no lake of that name in the county": 1}
    assert s.skipped["stocking: private plant under permit"] == 1
    assert not _lake_named(db_session, "Coldwater Lake").species_links


def test_re_running_adds_nothing_twice_and_drops_what_the_source_dropped(db_session):
    _setup(db_session)
    cache = _cache(
        family_fishing=[_family(1, "Coldwater Lake", 41.8335, -84.9882)],
        boating_access=[_launch(10, "Houghton Lake West", "Houghton Lake", 44.30, -84.77),
                        _launch(14, "Houghton Lake East", "Houghton Lake", 44.32, -84.72)],
        stocking=[_stock(1, "Houghton Lake", "Roscommon", "Walleye", MS_2024, wid=100)],
    )
    mi.run(db_session, OSM, cache)
    again = mi.run(db_session, OSM, cache)
    assert again.access_added == 0 and again.species_evidence == 0
    assert db_session.scalar(select(SpeciesEvidence).where(SpeciesEvidence.source == "mi_dnr_stocking")) is not None

    cache["boating_access.json"]["features"] = cache["boating_access.json"]["features"][:1]
    cache["stocking.json"]["features"] = []
    mi.run(db_session, OSM, cache)
    refs = sorted(ap.osm_ref for ap in db_session.scalars(select(AccessPoint)) if ap.osm_ref.startswith("mi_"))
    assert refs == ["mi_bas/A-10", "mi_ffw/1"]
    assert db_session.scalar(select(SpeciesEvidence).where(SpeciesEvidence.source == "mi_dnr_stocking")) is None


def test_fetch_pages_through_a_layer_and_asks_only_for_the_kept_fields():
    calls: list[dict[str, str]] = []

    class Resp:
        status_code = 200

        def __init__(self, body):
            self._body = body

        def raise_for_status(self):
            pass

        def json(self):
            return self._body

    class Client:
        def get(self, url, params):
            calls.append(params)
            first = params["resultOffset"] == "0"
            return Resp({"features": [{"attributes": {"OBJECTID": 1 if first else 2}}], "exceededTransferLimit": first})

    _, url, where, order, fields, _ = mi.LAYERS[0]
    rows = mi.fetch_layer(Client(), url, where, order, fields, 0)
    assert [r["attributes"]["OBJECTID"] for r in rows] == [1, 2]
    assert [c["resultOffset"] for c in calls] == ["0", "1"]
    # No field that names a person is ever asked for.
    for _, _, _, _, kept, _ in mi.LAYERS:
        assert not {"Creator", "Editor", "Source", "Phone", "Contact"} & set(kept.split(","))
