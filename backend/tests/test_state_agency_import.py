"""NY, PA, FL, NC and WI agency data (app/data_import/state_agency_import.py).

Network-free. Rows are trimmed copies of the real layers' rows, on
OpenStreetMap lakes built the way the OSM import builds them. Stocking that
names a water and a county is matched within the county, so those lakes
sit at real points: Otisco Lake (Onondaga County, NY).
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from app.data_import import osm_waterbody_import as osm
from app.data_import import state_agency_import as sa
from app.models.waterbody import AccessPoint, Waterbody
from tests.test_osm_import import _lake

FETCHED = "2026-12-18T12:00:00+00:00"


def _cache(**files: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    return {f"{k}.json": {"fetched_at": FETCHED, "features": v} for k, v in files.items()}


def _named(db, name) -> Waterbody:
    return db.scalars(select(Waterbody).where(Waterbody.name == name)).one()


def _box(lat, lng, half):
    return {"rings": [[[lng - half, lat - half], [lng + half, lat - half], [lng + half, lat + half],
                       [lng - half, lat + half], [lng - half, lat - half]]]}


NY_OSM = {"elements": [
    _lake(1, "Otisco Lake", 42.88, -76.27, half_deg=0.02),
    _lake(2, "Song Lake", 42.80, -76.10, half_deg=0.005),
]}


def test_new_york_lists_stocking_and_launches(db_session):
    osm.run("NY", NY_OSM, db_session)
    db_session.flush()
    s = sa.run(db_session, "NY", NY_OSM, _cache(
        ny_recommended=[{"attributes": {"water": "Song Lake", "fish_speci": "Largemouth Bass, Bluegill, Sunfish",
                                        "boat_launc": "", "county": "Cortland", "point_x": "-76.10", "point_y": "42.80"}},
                        # Listed with a launch, at the lake's middle: the real launch below stands instead.
                        {"attributes": {"water": "Otisco Lake", "fish_speci": "Walleye",
                                        "boat_launc": "State", "county": "Onondaga", "point_x": "-76.27", "point_y": "42.87"}}],
        ny_launches=[{"attributes": {"waterbody": "Otisco Lake", "car": "20", "trail": "10", "point_x": "-76.27",
                                     "point_y": "42.885"}}],
        ny_park_launches=[], ny_dec_poi=[],
        ny_stocking=[
            {"attributes": {"year": "2023", "county": "Onondaga", "town": "Spafford", "waterbody": "Otisco Lake",
                            "species": "Walleye"}},
            {"attributes": {"year": "2024", "county": "Onondaga", "town": "Spafford", "waterbody": "Otisco Lake",
                            "species": "Walleye"}},
            {"attributes": {"year": "2024", "county": "Onondaga", "town": "Spafford", "waterbody": "Spafford Creek",
                            "species": "Brown Trout"}},
        ],
    ))
    song = _named(db_session, "Song Lake")
    # A recommended lake: its fish are confirmed, the lake verified; no launch listed, so not opened by it.
    assert sorted(link.species.common_name for link in song.species_links) == ["Bluegill", "Largemouth Bass"]
    assert song.data_tier == "verified" and song.public_access_status != "open"
    assert song.access_summary == (
        "New York State DEC lists the fish in this lake. FishEye has no official access information "
        "for this lake yet: check with New York State DEC before you go.")
    otisco = _named(db_session, "Otisco Lake")
    assert otisco.public_access_status == "open" and otisco.data_tier == "verified"
    assert otisco.access_summary.startswith("New York State DEC stocked fish here in 20")
    assert otisco.access_summary.endswith("Official lists show 1 public access site here.")
    assert [(ap.osm_ref, ap.access_type, ap.parking) for ap in otisco.access_points] == [("ny_bl/0", "boat_ramp", True)]
    walleye = next(link for link in otisco.species_links if link.species.common_name == "Walleye")
    assert walleye.confidence == "confirmed"
    assert s.skipped["NY stocking: stream or river"] == 1
    assert s.skipped["lake-level launch: the lake has a mapped entrance"] == 1

    # Run again: nothing doubles; a launch the source dropped goes.
    sa.run(db_session, "NY", NY_OSM, _cache(ny_recommended=[], ny_launches=[], ny_park_launches=[], ny_dec_poi=[],
                                            ny_stocking=[]))
    db_session.flush()
    assert db_session.scalars(select(AccessPoint).where(AccessPoint.osm_ref.like("ny_bl/%"))).all() == []


PA_OSM = {"elements": [_lake(1, "Lake Nockamixon", 40.47, -75.23, half_deg=0.02)]}


def test_pennsylvania_leaves_private_access_out_and_keeps_biologists_fish(db_session):
    osm.run("PA", PA_OSM, db_session)
    db_session.flush()
    ww = "GISDATAVIEWER.%LAKES_POINT."
    sp = "FBGISOwner.SPECIESTABLELISTINGALLPROGRAMS."
    s = sa.run(db_session, "PA", PA_OSM, _cache(
        pa_trout_lakes=[],
        pa_wwcw_35=[{"attributes": {f"{ww}OBJECTID": 7, f"{ww}WtrName": "Lake Nockamixon", f"{ww}County": "Bucks",
                                 f"{ww}WtrLatDD": 40.47, f"{ww}WtrLonDD": -75.23, f"{ww}RFP_WaterID": 99,
                                 f"{sp}Comname": "Walleye"}}],
        pa_access=[
            {"attributes": {"OBJECTID": 1, "ID_NO": 11, "ACC_NAME": "Haycock Access", "WATERBODY": "Lake Nockamixon",
                            "COUNTY": "Bucks", "OWNERSHIP": "State Parks", "PIER": "N", "SHORE_FISH": "Y", "RAMP": "Y",
                            "PARKING": "L", "Lat": 40.475, "Long_": -75.235}},
            {"attributes": {"OBJECTID": 2, "ID_NO": 12, "ACC_NAME": "Club Dock", "WATERBODY": "Lake Nockamixon",
                            "COUNTY": "Bucks", "OWNERSHIP": "Private", "PIER": "Y", "Lat": 40.465, "Long_": -75.225}},
        ],
    ))
    lake = _named(db_session, "Lake Nockamixon")
    assert [(ap.osm_ref, ap.access_type) for ap in lake.access_points] == [("pa_acc/1", "bank")]
    assert [link.species.common_name for link in lake.species_links] == ["Walleye"]
    assert lake.data_tier == "verified" and lake.public_access_status == "open"
    assert s.skipped["PA access: private or unknown owner"] == 1


FL_OSM = {"elements": [_lake(1, "Lake Talquin", 30.43, -84.60, half_deg=0.02),
                       _lake(2, "Other Pond", 30.60, -84.40, half_deg=0.003)]}


def test_florida_fish_management_area_opens_its_lake_and_salt_ramps_stay_out(db_session):
    osm.run("FL", FL_OSM, db_session)
    db_session.flush()
    s = sa.run(db_session, "FL", FL_OSM, _cache(
        fl_fma=[{"attributes": {"OBJECTID": 5, "NAME": "Lake Talquin", "TYPE": "Lake"}, "geometry": _box(30.43, -84.60, 0.05)}],
        fl_ramps=[
            {"attributes": {"OBJECTID": 1, "RampID": "R1", "RampName": "Talquin ramp", "Status": "Open for Business",
                            "WaterType": "Salt or Brackish", "Latitude": 30.60, "Longitude": -84.40}},
        ],
    ))
    talquin = _named(db_session, "Lake Talquin")
    assert talquin.data_tier == "verified" and talquin.public_access_status == "open"
    assert talquin.access_summary.startswith("Florida Fish and Wildlife Conservation Commission manages this lake")
    assert _named(db_session, "Other Pond").public_access_status != "open"
    assert s.skipped["FL ramp: salt or brackish water"] == 1


WI_OSM = {"elements": [_lake(1, "Lake Mendota", 43.10, -89.42, half_deg=0.03)]}


def test_wisconsin_keeps_dnr_stocking_since_2016(db_session):
    osm.run("WI", WI_OSM, db_session)
    db_session.flush()
    records = [
        {"year": 2022, "species": "WALLEYE", "source_type": "DNR HATCHERY"},
        {"year": 2010, "species": "MUSKELLUNGE", "source_type": "DNR HATCHERY"},
        {"year": 2023, "species": "NORTHERN PIKE", "source_type": "PRIVATE HATCHERY"},
    ]
    sa.run(db_session, "WI", WI_OSM, _cache(
        wi_stocking=[{"attributes": {"ID": 1, "WBIC": 805400, "WATERBODY_NAME": "Lake Mendota",
                                     "STOCKING_RECORDS_JSON": json.dumps(records)}, "geometry": _box(43.10, -89.42, 0.05)}],
        wi_launches=[], wi_shore=[],
    ))
    lake = _named(db_session, "Lake Mendota")
    assert [(link.species.common_name, link.confidence) for link in lake.species_links] == [("Walleye", "confirmed")]
    assert lake.data_tier == "verified"


def test_every_dataset_is_registered_with_its_licence():
    from app.data_import.provenance import DATASETS

    for code in sa.LAYERS:
        for group in sa.PARSERS[code]({}, __import__("collections").Counter()):
            d = DATASETS[group.dataset]
            assert d.licence_class in ("OPEN", "RESTRICTED") and d.citation
