"""State fishing agencies' own data for NY, PA, FL, NC and WI.

What each state's agency publishes as data (not web pages), checked
2026-12-18 (docs/state-data-research/<ST>.md, docs/data-sources.md):

- NY (data.ny.gov, OPEN-NY terms, OPEN): DEC's 320 recommended fishing lakes
  with the fish present, DEC and State Parks boat launches, fishing piers and
  access sites on DEC land, and DEC stocking since 2016.
- PA (PFBC map services; use is free provided PFBC is credited and changes
  are described, OPEN): lakes PFBC stocks with trout, lakes PFBC biologists
  list for warm and cool water fish, fishing and boating access points.
- FL (FWC-FWRI open data, public domain, OPEN): Fish Management Areas
  (water FWC manages for public fishing) and the boat ramp inventory.
- NC (NCWRC, "free and unrestricted use", OPEN): public fishing areas,
  boating access areas, and the public mountain trout lakes (RESTRICTED:
  facts and a link).
- WI (WI DNR map services, no licence stated, RESTRICTED: facts and a link):
  stocking on lakes, public boat access sites, shore fishing sites.

Only facts are kept: where an access site is and what it is, which fish an
agency lists or stocked in a lake, and the year. No agency text, photos or
staff names (each layer is fetched with a short field list).

A lake with agency fish (listed or stocked) or inside an FWC Fish Management
Area is marked verified; one with an agency access site, or inside an FMA,
is marked open.

    python -m app.data_import.state_agency_import --state NY --fetch
    python -m app.data_import.state_agency_import --state NY
    python -m app.data_import.state_agency_import --state NY --dry-run

Run the OpenStreetMap import for the state first (osm_cache/<st>_osm.json).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data_import.ga_wrd_import import _GENERIC_KEYS, BoxIndex, Site, lake_key
from app.data_import.gbif_occurrence_import import lake_targets
from app.data_import.mi_dnr_import import (
    SITE_MARGIN_M, ImportSummary as _MiSummary, _county_key, _num, _place, _write_access, fish_names,
)
from app.data_import.osm_waterbody_import import merge_pieces, parse_elements
from app.data_import.padus_import import contains
from app.data_import.agency_summary import AGENCY_NAMES, agency_summary
from app.data_import.provenance import DATASETS, USER_AGENT, add_evidence, link_dataset, prune_evidence, source_record
from app.data_import.species_names import GENERIC_NAMES, canonical
from app.models.waterbody import AccessPoint, State, Waterbody

DEFAULT_CACHE = Path("state_agency_cache")
STOCKING_SINCE = 2016
PAGE_SIZE = 1000


@dataclass(frozen=True)
class Layer:
    file: str
    url: str
    fields: str
    where: str = "1=1"
    order: str = "OBJECTID"
    kind: str = "arcgis"  # arcgis | socrata
    delay_s: float = 1.5


PFBC = "https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services"
NCWRC = "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services"
WIDNR = "https://dnrmaps.wi.gov/arcgis2/rest/services"
# WWCW_FisheriesStatewide's lake (point) layers, one per species; the others are streams.
_PA_LAKE_LAYERS = (0, 2, 4, 5, 7, 9, 12, 14, 16, 18, 20, 22, 23, 25, 27, 29, 30, 33, 35, 37, 39, 41, 43)

LAYERS: dict[str, tuple[Layer, ...]] = {
    "NY": (
        Layer("ny_recommended.json", "https://data.ny.gov/resource/mw8j-wduf.json",
              "water,acres_mile,boat_launc,owner,fish_speci,county,point_x,point_y", order=":id", kind="socrata"),
        Layer("ny_launches.json", "https://data.ny.gov/resource/icvg-v8xr.json",
              "waterbody,sanitary_f,car,trail,access,point_x,point_y", order=":id", kind="socrata"),
        Layer("ny_park_launches.json", "https://data.ny.gov/resource/2gcg-hikh.json",
              "name,category,county,x,y", order=":id", kind="socrata"),
        Layer("ny_dec_poi.json", "https://data.ny.gov/resource/yvkb-z58x.json",
              "facility,name,asset,latitude,longitude", order=":id", kind="socrata",
              where="asset in ('FISHING ACCESS SITE','FISHING PIER','ACCESSIBLE FISHING PIER',"
                    "'ACCESSIBLE FISHING PLATFORM','BOAT LAUNCH','ACCESSIBLE HAND LAUNCH')"),
        Layer("ny_stocking.json", "https://data.ny.gov/resource/e52k-ymww.json",
              "year,county,town,waterbody,species", order=":id", kind="socrata",
              where=f"year >= '{STOCKING_SINCE}'"),
    ),
    "PA": (
        Layer("pa_trout_lakes.json", f"{PFBC}/PFBC_Stocked_Trout_Waters/MapServer/0",
              "OBJECTID,GNIS_NAME,WtrName,County,Latitude,Longitude,RFP_WaterID"),
        # One lake layer per species (the joined all-species layer fails to query, 2026-12-18).
        *(Layer(f"pa_wwcw_{i}.json", f"{PFBC}/WWCW_FisheriesStatewide/MapServer/{i}",
                "OBJECTID,WtrName,County,WtrLatDD,WtrLonDD,RFP_WaterID,Comname", delay_s=2.0) for i in _PA_LAKE_LAYERS),
        Layer("pa_access.json", f"{PFBC}/Access/MapServer/0",
              "OBJECTID,ID_NO,ACC_NAME,WATERBODY,COUNTY,OWNERSHIP,PIER,SHORE_FISH,RAMP,PARKING,Lat,Long_"),
    ),
    "FL": (
        Layer("fl_fma.json", "https://gis.myfwc.com/hosting/rest/services/Open_Data/Fish_Management_Areas_Florida/MapServer/3",
              "OBJECTID,NAME,TYPE,COUNTY"),
        Layer("fl_ramps.json", "https://gis.myfwc.com/mapping/rest/services/Open_Data/FWC_Florida_Boat_Ramp_Inventory/MapServer/4",
              "OBJECTID,RampID,RampName,Status,WaterType,WaterBodyName,County,Latitude,Longitude,Trailer,Vehicle,"
              "AccessType"),
    ),
    "NC": (
        Layer("nc_pfa.json", f"{NCWRC}/NCWRC_Public_Fishing_Areas_view/FeatureServer/0",
              "OBJECTID,Site_Status,PFA_Name,Water_Access,Waterbody_Type,County,Latitude,Longitude,Owner,CFP,"
              "Fix_Pier_No,Float_Pier_No,Boat_Ramp,Parking_Trailer,Parking_nonTrailer"),
        Layer("nc_baa.json", f"{NCWRC}/NCWRC_Boating_Access_Areas_view/FeatureServer/0",
              "OBJECTID,Site_Status,BAA_Name,Water_Access,County,Latitude,Longitude,Fishing_Pier,Parking_Trailer,"
              "Parking_nonTrailer"),
        Layer("nc_trout_lakes.json", f"{NCWRC}/PMTW_Impoundments_2026/FeatureServer/0",
              "FID,WRC_Class,GNIS_Name,DISPL_NAME,CNTY_Name", order="FID"),
    ),
    "WI": (
        Layer("wi_stocking.json", f"{WIDNR}/FM_WFF/FH_ANNUAL_STOCKING_SUMMARY/MapServer/0",
              "ID,WBIC,WATERBODY_NAME,STOCKING_RECORDS_JSON", order="ID"),
        Layer("wi_launches.json", f"{WIDNR}/PR_Recreation/PR_Boat_Access_Shore_Fishing_WTM_Ext/MapServer/2",
              "OBJECTID,BOATLANDING_SEQ_NO,LMS_BOAT_LANDING_NAME,LANDING_TYPE_CODE,WATERBODY_NAME_TEXT,"
              "COUNTY_NAME_TEXT,LL_LAT_DD_AMT,LL_LONG_DD_AMT,ABANDON_FLAG"),
        Layer("wi_shore.json", f"{WIDNR}/PR_Recreation/PR_Boat_Access_Shore_Fishing_WTM_Ext/MapServer/1",
              "OBJECTID,SHOREFISH_SEQ_NO,FACILITY_NAME_TEXT,WATERBODY_NAME_TEXT,COUNTY_NAME_TEXT,"
              "LL_LAT_DD_AMT,LL_LONG_DD_AMT"),
    ),
}


# --------------------------------------------------------------------------
# Fetching (data-sourcing rule 5: one request at a time, a pause between)
# --------------------------------------------------------------------------


def _get(client: Any, url: str, params: dict[str, str]) -> Any:
    for attempt in range(4):
        resp = client.get(url, params=params)
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
            time.sleep(5 * 2**attempt)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(url)


def fetch_layer(client: Any, layer: Layer) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        if layer.kind == "socrata":
            params = {"$select": layer.fields, "$order": layer.order, "$limit": str(PAGE_SIZE), "$offset": str(offset)}
            if layer.where != "1=1":
                params["$where"] = layer.where
            page = _get(client, layer.url, params)
            rows += [{"attributes": r} for r in page]
            more = len(page) == PAGE_SIZE
        else:
            body = _get(client, f"{layer.url}/query", {
                "where": layer.where, "outFields": layer.fields, "outSR": "4326", "orderByFields": layer.order,
                "resultOffset": str(offset), "resultRecordCount": str(PAGE_SIZE), "f": "json"})
            if "error" in body:
                raise RuntimeError(f"{layer.url}: {body['error']}")
            page = body.get("features") or []
            rows += page
            more = bool(page) and bool(body.get("exceededTransferLimit"))
        time.sleep(layer.delay_s)
        if not more:
            return rows
        offset += len(page)


def fetch_all(state: str, cache: Path) -> None:
    import httpx

    cache.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    with httpx.Client(timeout=180, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for layer in LAYERS[state]:
            rows = fetch_layer(client, layer)
            (cache / layer.file).write_text(json.dumps(
                {"fetched_at": now, "source": layer.url, "where": layer.where, "features": rows}), encoding="utf-8")
            print(f"{len(rows)} rows saved to {cache / layer.file}")


# --------------------------------------------------------------------------
# What a state's layers say, in one shape
# --------------------------------------------------------------------------


@dataclass
class Listed:
    """Fish an agency lists (or stocked) at a point on a lake."""
    key: str
    site: Site
    years: dict[str, int | None]  # species -> latest year (None: a list with no year)


@dataclass
class NamedStocking:
    """Stocking that names a water and a county, not a point."""
    key: str
    name: str
    county: str
    latest: dict[str, int] = field(default_factory=dict)


@dataclass
class Zone:
    """An agency polygon: lakes whose centre lies inside get its facts."""
    key: str
    name: str
    rings: tuple[tuple[tuple[float, float], ...], ...]
    bbox: tuple[float, float, float, float]
    years: dict[str, int | None]
    opens: bool  # the agency manages it for public fishing


@dataclass
class Group:
    dataset: str
    access: list[tuple[str, Site]] = field(default_factory=list)
    listed: list[Listed] = field(default_factory=list)
    named: list[NamedStocking] = field(default_factory=list)
    zones: list[Zone] = field(default_factory=list)
    verifies: bool = True  # listed fish / zones mark a lake verified
    # The access rows are a lake-level point (NY's recommended-lakes list puts
    # its "boat launch: yes" on the lake), not the launch itself: written only
    # for lakes no other list gives a real entrance, and after the others.
    fallback_access: bool = False
    evidence: str = "{agency} lists {fish} here."
    year_evidence: str = "{agency} stocked {fish} here in {year}."


def _attrs(f: dict[str, Any]) -> dict[str, Any]:
    return f.get("attributes") or {}


def _point(f: dict[str, Any], lat_key: str, lng_key: str) -> tuple[float, float] | None:
    a, g = _attrs(f), f.get("geometry") or {}
    lat, lng = _num(g.get("y")), _num(g.get("x"))
    if lat is None or lng is None:
        lat, lng = _num(a.get(lat_key)), _num(a.get(lng_key))
    if lat is None or lng is None or not (-90 <= lat <= 90) or lat == 0:
        return None
    return lat, lng


def _site(ref_id: int, name: str, water: str, county: str, pt: tuple[float, float], access: str,
          parking: bool = False, species: tuple[str, ...] = ()) -> Site:
    return Site(wrd_id=ref_id, name=(name or water or "Access site").strip(), waterbody=(water or "").strip(),
                water_type="", county=(county or "").strip(), latitude=pt[0], longitude=pt[1], acres=0.0,
                access_type=access, parking=parking, species=species)


def _yes(v: Any) -> bool:
    return str(v or "").strip().lower() in ("y", "yes", "true", "1")


def _count(v: Any) -> float:
    return _num(v) or 0.0


def _rings(f: dict[str, Any]) -> tuple[tuple[tuple[tuple[float, float], ...], ...], tuple[float, float, float, float]] | None:
    rings = tuple(tuple((float(x), float(y)) for x, y, *_ in ring) for ring in (f.get("geometry") or {}).get("rings") or [])
    if not rings:
        return None
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return rings, (min(xs), min(ys), max(xs), max(ys))


def _fish(text: Any) -> tuple[str, ...]:
    return tuple(fish_names(str(text or "")))


# ---- New York


def parse_ny(cache: dict[str, Any], skipped: Counter[str]) -> list[Group]:
    groups = []
    rec = Group("ny_dec_recommended_lakes", fallback_access=True, evidence="NYS DEC lists {fish} in this lake among its recommended fishing waters.")
    for i, f in enumerate(cache.get("ny_recommended.json") or []):
        a = _attrs(f)
        pt = _point({"attributes": a}, "point_y", "point_x")
        if pt is None:
            skipped["NY recommended lake: no coordinates"] += 1
            continue
        fish = _fish(a.get("fish_speci"))
        site = _site(i, a.get("water"), a.get("water"), a.get("county"), pt, "boat_ramp")
        if fish:
            rec.listed.append(Listed(f"ny_rec/{lake_key(a.get('water') or '')}/{i}", site, {n: None for n in fish}))
        if str(a.get("boat_launc") or "").strip() and str(a.get("boat_launc")).strip().lower() not in ("none", "no"):
            rec.access.append((f"ny_rec/{i}", site))
    groups.append(rec)

    launches = Group("ny_dec_boat_launches", verifies=False)
    for i, f in enumerate(cache.get("ny_launches.json") or []):
        a = _attrs(f)
        pt = _point({"attributes": a}, "point_y", "point_x")
        if pt is None:
            skipped["NY launch: no coordinates"] += 1
            continue
        parking = _count(a.get("car")) > 0 or _count(a.get("trail")) > 0
        launches.access.append((f"ny_bl/{i}", _site(i, f"{a.get('waterbody') or ''} boat launch", a.get("waterbody"), "",
                                                    pt, "boat_ramp", parking)))
    for i, f in enumerate(cache.get("ny_park_launches.json") or []):
        a = _attrs(f)
        pt = _point({"attributes": a}, "y", "x")
        if pt is None:
            skipped["NY park launch: no coordinates"] += 1
            continue
        launches.access.append((f"ny_sp/{i}", _site(i, a.get("name"), a.get("name"), a.get("county"), pt, "boat_ramp")))
    groups.append(launches)

    poi = Group("ny_dec_lands_poi", verifies=False)
    kinds = {"FISHING PIER": "pier", "ACCESSIBLE FISHING PIER": "pier", "ACCESSIBLE FISHING PLATFORM": "pier",
             "FISHING ACCESS SITE": "bank", "BOAT LAUNCH": "boat_ramp", "ACCESSIBLE HAND LAUNCH": "boat_ramp"}
    for i, f in enumerate(cache.get("ny_dec_poi.json") or []):
        a = _attrs(f)
        kind = kinds.get(str(a.get("asset") or "").strip().upper())
        pt = _point({"attributes": a}, "latitude", "longitude")
        if kind is None or pt is None:
            skipped["NY DEC point: not a fishing site or no coordinates"] += 1
            continue
        poi.access.append((f"ny_poi/{i}", _site(i, a.get("name") or a.get("facility"), a.get("facility") or a.get("name"),
                                                 "", pt, kind)))
    groups.append(poi)

    stock = Group("ny_dec_stocking", year_evidence="NYS DEC stocked {fish} here in {year}.")
    by_water: dict[tuple[str, str], NamedStocking] = {}
    for f in cache.get("ny_stocking.json") or []:
        a = _attrs(f)
        name = str(a.get("waterbody") or "").strip()
        if re.search(r"\b(creek|river|brook|kill|stream|outlet|inlet|canal|branch|run)\b", name, re.I):
            skipped["NY stocking: stream or river"] += 1
            continue
        hit = canonical(str(a.get("species") or "").strip())
        year = int(_num(a.get("year")) or 0)
        if not hit or hit[0] in GENERIC_NAMES:
            skipped["NY stocking: species not mapped"] += 1
            continue
        county = str(a.get("county") or "").strip()
        row = by_water.setdefault((lake_key(name), county.lower()), NamedStocking(f"ny/{lake_key(name)}/{county.lower()}", name, county))
        row.latest[hit[0]] = max(year, row.latest.get(hit[0], 0))
    stock.named = list(by_water.values())
    groups.append(stock)
    return groups


# ---- Pennsylvania


def parse_pa(cache: dict[str, Any], skipped: Counter[str]) -> list[Group]:
    trout = Group("pa_pfbc_stocked_trout_lakes", year_evidence="PFBC stocks trout here ({year} list).")
    year = _fetch_year(cache, "pa_trout_lakes.json")
    for f in cache.get("pa_trout_lakes.json") or []:
        a = _attrs(f)
        pt = _point(f, "Latitude", "Longitude")
        if pt is None:
            skipped["PA trout lake: no coordinates"] += 1
            continue
        name = a.get("WtrName") or a.get("GNIS_NAME")
        # The layer says trout are stocked, not which: no species is claimed, the lake is verified.
        trout.listed.append(Listed(f"pa_trout/{a.get('RFP_WaterID') or a.get('OBJECTID')}",
                                   _site(int(a.get("OBJECTID") or 0), name, name, a.get("County"), pt, "bank"), {}))
    ww = Group("pa_pfbc_warmwater_lakes", evidence="PFBC fishery biologists list this lake for {fish}.")
    by_lake: dict[str, Listed] = {}
    rows = [f for name, fs in cache.items() if name.startswith("pa_wwcw") for f in fs or []]
    for f in rows:
        a = {k.split(".")[-1]: v for k, v in _attrs(f).items()}
        pt = _point({"attributes": a, "geometry": f.get("geometry")}, "WtrLatDD", "WtrLonDD")
        hit = canonical(str(a.get("Comname") or "").strip())
        if pt is None:
            skipped["PA warmwater lake: no coordinates"] += 1
            continue
        if not hit or hit[0] in GENERIC_NAMES:
            skipped["PA warmwater lake: species not mapped"] += 1
            continue
        wid = str(a.get("RFP_WaterID") or a.get("OBJECTID"))
        row = by_lake.setdefault(wid, Listed(f"pa_ww/{wid}", _site(int(_num(a.get("OBJECTID")) or 0), a.get("WtrName"),
                                                                   a.get("WtrName"), a.get("County"), pt, "bank"), {}))
        row.years[hit[0]] = None
    ww.listed = list(by_lake.values())
    access = Group("pa_pfbc_access", verifies=False)
    for f in cache.get("pa_access.json") or []:
        a = _attrs(f)
        owner = str(a.get("OWNERSHIP") or "").strip().lower()
        if not owner or "private" in owner or "unknown" in owner:
            skipped["PA access: private or unknown owner"] += 1
            continue
        pt = _point(f, "Lat", "Long_")
        if pt is None or not (39.6 <= pt[0] <= 42.3 and -80.6 <= pt[1] <= -74.6):
            skipped["PA access: no coordinates or outside PA"] += 1
            continue
        kind = "pier" if _yes(a.get("PIER")) else "bank" if _yes(a.get("SHORE_FISH")) else "boat_ramp" if _yes(a.get("RAMP")) else None
        if kind is None:
            skipped["PA access: no pier, shore fishing or ramp"] += 1
            continue
        parking = str(a.get("PARKING") or "").strip().upper() not in ("", "N")
        access.access.append((f"pa_acc/{a.get('OBJECTID')}",
                              _site(int(a.get("OBJECTID") or 0), a.get("ACC_NAME"), a.get("WATERBODY"), a.get("COUNTY"),
                                    pt, kind, parking)))
    trout.year_evidence = trout.year_evidence.replace("{year}", str(year))
    return [trout, ww, access]


# ---- Florida


def parse_fl(cache: dict[str, Any], skipped: Counter[str]) -> list[Group]:
    fma = Group("fl_fwc_fish_management_areas", evidence="")
    for f in cache.get("fl_fma.json") or []:
        a = _attrs(f)
        shape = _rings(f)
        if shape is None:
            skipped["FL FMA: no shape"] += 1
            continue
        fma.zones.append(Zone(f"fl_fma/{a.get('OBJECTID')}", str(a.get("NAME") or ""), shape[0], shape[1], {}, True))
    ramps = Group("fl_fwc_boat_ramps", verifies=False)
    for f in cache.get("fl_ramps.json") or []:
        a = _attrs(f)
        if str(a.get("WaterType") or "").strip().lower() != "freshwater":
            skipped["FL ramp: salt or brackish water"] += 1
            continue
        if str(a.get("Status") or "").strip().lower() != "open for business":
            skipped["FL ramp: not open"] += 1
            continue
        if "private" in str(a.get("AccessType") or "").lower():
            skipped["FL ramp: private"] += 1
            continue
        pt = _point(f, "Latitude", "Longitude")
        if pt is None:
            skipped["FL ramp: no coordinates"] += 1
            continue
        parking = _count(a.get("Trailer")) > 0 or _count(a.get("Vehicle")) > 0
        ramps.access.append((f"fl_ramp/{a.get('RampID') or a.get('OBJECTID')}",
                             _site(int(a.get("OBJECTID") or 0), a.get("RampName"), a.get("WaterBodyName"), a.get("County"),
                                   pt, "boat_ramp", parking)))
    return [fma, ramps]


# ---- North Carolina


def parse_nc(cache: dict[str, Any], skipped: Counter[str]) -> list[Group]:
    pfa = Group("nc_wrc_public_fishing_areas", verifies=False)
    for f in cache.get("nc_pfa.json") or []:
        a = _attrs(f)
        if str(a.get("Site_Status") or "").strip().upper() != "OPEN":
            skipped["NC fishing area: not open"] += 1
            continue
        if str(a.get("Waterbody_Type") or "").strip().upper() not in ("LAKE", "POND"):
            skipped["NC fishing area: river or sound"] += 1
            continue
        pt = _point(f, "Latitude", "Longitude")
        if pt is None:
            skipped["NC fishing area: no coordinates"] += 1
            continue
        piers = _count(a.get("Fix_Pier_No")) + _count(a.get("Float_Pier_No"))
        kind = "pier" if piers > 0 else "bank"
        parking = _count(a.get("Parking_Trailer")) + _count(a.get("Parking_nonTrailer")) > 0
        pfa.access.append((f"nc_pfa/{a.get('OBJECTID')}", _site(int(a.get("OBJECTID") or 0), a.get("PFA_Name"),
                                                                a.get("Water_Access"), a.get("County"), pt, kind, parking)))
    baa = Group("nc_wrc_boating_access_areas", verifies=False)
    for f in cache.get("nc_baa.json") or []:
        a = _attrs(f)
        if str(a.get("Site_Status") or "").strip().upper() != "OPEN":
            skipped["NC boating access: not open"] += 1
            continue
        pt = _point(f, "Latitude", "Longitude")
        if pt is None:
            skipped["NC boating access: no coordinates"] += 1
            continue
        parking = _count(a.get("Parking_Trailer")) + _count(a.get("Parking_nonTrailer")) > 0
        baa.access.append((f"nc_baa/{a.get('OBJECTID')}", _site(int(a.get("OBJECTID") or 0), a.get("BAA_Name"),
                                                                a.get("Water_Access"), a.get("County"), pt,
                                                                "boat_ramp", parking)))
    trout = Group("nc_wrc_trout_lakes", evidence="")
    for f in cache.get("nc_trout_lakes.json") or []:
        a = _attrs(f)
        shape = _rings(f)
        if shape is None:
            skipped["NC trout lake: no shape"] += 1
            continue
        # Hatchery Supported, Delayed Harvest, Wild, Catch and Release: all managed trout water;
        # the layer names no species, so the lake is verified without one.
        trout.zones.append(Zone(f"nc_pmtw/{a.get('FID')}", str(a.get("DISPL_NAME") or a.get("GNIS_Name") or ""),
                                shape[0], shape[1], {}, False))
    return [pfa, baa, trout]


# ---- Wisconsin


def parse_wi(cache: dict[str, Any], skipped: Counter[str]) -> list[Group]:
    stock = Group("wi_dnr_lake_stocking", year_evidence="Wisconsin DNR stocked {fish} here in {year}.")
    for f in cache.get("wi_stocking.json") or []:
        a = _attrs(f)
        name = str(a.get("WATERBODY_NAME") or "")
        if re.match(r"lake (michigan|superior)\b", name, re.I):
            skipped["WI stocking: Great Lakes"] += 1
            continue
        shape = _rings(f)
        if shape is None:
            skipped["WI stocking: no shape"] += 1
            continue
        try:
            records = json.loads(a.get("STOCKING_RECORDS_JSON") or "[]")
        except ValueError:
            skipped["WI stocking: unreadable records"] += 1
            continue
        years: dict[str, int | None] = {}
        for r in records if isinstance(records, list) else []:
            src = str(r.get("source_type") or r.get("SOURCE_TYPE") or "").upper()
            if not src.startswith("DNR"):
                continue  # private, tribal, federal or cooperative plants: DNR's own only
            year = int(_num(r.get("year") or r.get("YEAR")) or 0)
            hit = canonical(str(r.get("species") or r.get("SPECIES") or "").strip())
            if not hit or hit[0] in GENERIC_NAMES or year < STOCKING_SINCE:
                continue
            years[hit[0]] = max(year, years.get(hit[0]) or 0)
        if not years:
            skipped["WI stocking: no DNR stocking since 2016"] += 1
            continue
        stock.zones.append(Zone(f"wi_stock/{a.get('WBIC') or a.get('ID')}", name, shape[0], shape[1], years, False))
    launches = Group("wi_dnr_boat_access", verifies=False)
    for f in cache.get("wi_launches.json") or []:
        a = _attrs(f)
        if _yes(a.get("ABANDON_FLAG")):
            skipped["WI launch: abandoned"] += 1
            continue
        pt = _point({"attributes": a}, "LL_LAT_DD_AMT", "LL_LONG_DD_AMT")
        if pt is None:
            skipped["WI launch: no coordinates"] += 1
            continue
        launches.access.append((f"wi_bl/{a.get('BOATLANDING_SEQ_NO') or a.get('OBJECTID')}",
                                _site(int(a.get("OBJECTID") or 0), a.get("LMS_BOAT_LANDING_NAME"), a.get("WATERBODY_NAME_TEXT"),
                                      a.get("COUNTY_NAME_TEXT"), pt, "boat_ramp")))
    shore = Group("wi_dnr_shore_fishing", verifies=False)
    for f in cache.get("wi_shore.json") or []:
        a = _attrs(f)
        pt = _point({"attributes": a}, "LL_LAT_DD_AMT", "LL_LONG_DD_AMT")
        if pt is None:
            skipped["WI shore site: no coordinates"] += 1
            continue
        kind = "pier" if re.search(r"pier", str(a.get("FACILITY_NAME_TEXT") or ""), re.I) else "bank"
        shore.access.append((f"wi_sf/{a.get('SHOREFISH_SEQ_NO') or a.get('OBJECTID')}",
                             _site(int(a.get("OBJECTID") or 0), a.get("FACILITY_NAME_TEXT"), a.get("WATERBODY_NAME_TEXT"),
                                   a.get("COUNTY_NAME_TEXT"), pt, kind)))
    return [stock, launches, shore]


# Access point refs each state's importer owns (osm_ref prefixes).
ACCESS_PREFIXES = {
    "NY": ("ny_rec/", "ny_bl/", "ny_sp/", "ny_poi/"), "PA": ("pa_acc/",), "FL": ("fl_ramp/",),
    "NC": ("nc_pfa/", "nc_baa/"), "WI": ("wi_bl/", "wi_sf/"),
}

PARSERS: dict[str, Callable[[dict[str, Any], Counter[str]], list[Group]]] = {
    "NY": parse_ny, "PA": parse_pa, "FL": parse_fl, "NC": parse_nc, "WI": parse_wi,
}
_FETCHED: dict[str, str] = {}


def _fetch_year(cache: dict[str, Any], name: str) -> int:
    stamp = _FETCHED.get(name)
    return datetime.fromisoformat(stamp).year if stamp else datetime.now(timezone.utc).year


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------


@dataclass
class Summary:
    read: Counter[str] = field(default_factory=Counter)
    skipped: Counter[str] = field(default_factory=Counter)
    unplaced: list[tuple[str, str]] = field(default_factory=list)
    access_added: int = 0
    access_updated: int = 0
    access_duplicate: int = 0
    osm_confirmed: int = 0
    lakes: Counter[str] = field(default_factory=Counter)  # dataset -> lakes
    named_unmatched: Counter[str] = field(default_factory=Counter)
    species_evidence: int = 0
    verified: int = 0
    opened: int = 0


def _agency(dataset: str) -> str:
    return DATASETS[dataset].publisher


def _evidence(group: Group, fish: str, year: int | None) -> str:
    agency = _agency(group.dataset)
    if year:
        return group.year_evidence.format(agency=agency, fish=fish, year=year)
    return group.evidence.format(agency=agency, fish=fish)


def _counties_by_lake(db: Session, state: State) -> dict[tuple[str, str], list[Waterbody]]:
    from app.services.counties import load

    counties = load()
    out: dict[tuple[str, str], list[Waterbody]] = defaultdict(list)
    for wb in db.scalars(select(Waterbody).where(Waterbody.state_id == state.id)):
        c = counties.at(wb.latitude, wb.longitude)
        if c is not None:
            out[(lake_key(wb.name), _county_key(c.name))].append(wb)
    return out


def _add_fish(db: Session, wb: Waterbody, group: Group, key: str, years: dict[str, int | None], record: Any,
              at: datetime, keep: set[str], summary: Summary) -> None:
    url = DATASETS[group.dataset].url
    for fish, year in sorted(years.items()):
        skey = f"{key}:{fish}"
        keep.add(skey)
        if add_evidence(db, wb, fish, source=group.dataset, source_key=skey[:120],
                        kind="stocking" if year else "agency_list", year=year or at.year,
                        evidence=_evidence(group, fish, year), source_url=url, record=record,
                        confidence="confirmed", now=at):
            summary.species_evidence += 1


def run(db: Session, code: str, osm_payload: dict[str, Any], cache: dict[str, dict[str, Any] | None]) -> Summary:
    state = db.scalar(select(State).where(State.code == code))
    if state is None:
        raise ValueError(f"no {code} lakes in the database; run the OpenStreetMap import for {code} first")
    _FETCHED.clear()
    _FETCHED.update({name: p["fetched_at"] for name, p in cache.items() if p and p.get("fetched_at")})
    features = {name: (p or {}).get("features") for name, p in cache.items() if p is not None}
    summary = Summary()
    for name, rows in features.items():
        summary.read[name] = len(rows or [])
    groups = sorted(PARSERS[code](features, summary.skipped), key=lambda g: g.fallback_access)

    lakes = merge_pieces(parse_elements(osm_payload)[0])
    targets = lake_targets(db, state, lakes)
    index = BoxIndex(lakes, SITE_MARGIN_M)
    at = datetime.fromisoformat(max(_FETCHED.values())).astimezone(timezone.utc).replace(tzinfo=None) \
        if _FETCHED else datetime.now(timezone.utc).replace(tzinfo=None)
    verified: set[int] = set()
    opened: set[int] = set()
    mi = _MiSummary()  # _write_access / _place count into it
    all_lakes: list[Waterbody] | None = None
    by_county: dict[tuple[str, str], list[Waterbody]] | None = None
    current_refs: dict[str, set[str]] = defaultdict(set)

    for group in groups:
        record = source_record(db, group.dataset, at)
        url = DATASETS[group.dataset].url
        keep: set[str] = set()
        touched: set[int] = set()

        seen: set[str] = set()
        unique = []
        for ref, site in group.access:  # a source id listed twice: the first row stands
            if ref in seen:
                summary.skipped["access: same id listed twice"] += 1
                continue
            seen.add(ref)
            unique.append((ref, site))
        placed = _place(unique, index, targets, mi)
        for wb_id, sites in placed.items():
            wb = db.get(Waterbody, wb_id)
            if wb is None or wb.public_access_status == "closed":
                continue
            if group.fallback_access and any(
                    ap.public_status == "confirmed_public" and (ap.osm_ref or "").split("/")[0] != sites[0][0].split("/")[0]
                    for ap in wb.access_points):
                summary.skipped["lake-level launch: the lake has a mapped entrance"] += len(sites)
                touched.add(wb_id)
                link_dataset(db, wb, record, url=url)
                continue
            for ref, site in sites:
                _write_access(db, wb, ref, site, mi)
                current_refs[ref.split("/")[0] + "/"].add(ref)
            link_dataset(db, wb, record, url=url)
            opened.add(wb_id)
            touched.add(wb_id)

        placed_l = _place([(item.key, item.site) for item in group.listed], index, targets, mi)
        by_key = {item.key: item for item in group.listed}
        for wb_id, items in placed_l.items():
            wb = db.get(Waterbody, wb_id)
            if wb is None or wb.public_access_status == "closed":
                continue
            for key, _ in items:
                _add_fish(db, wb, group, key, by_key[key].years, record, at, keep, summary)
            link_dataset(db, wb, record, url=url)
            touched.add(wb_id)
            if group.verifies:
                verified.add(wb_id)

        if group.zones:
            if all_lakes is None:
                all_lakes = list(db.scalars(select(Waterbody).where(Waterbody.state_id == state.id)))
            for zone in group.zones:
                hits = [wb for wb in all_lakes if contains(zone, wb.latitude, wb.longitude)]  # type: ignore[arg-type]
                if not hits:
                    summary.named_unmatched["zone holds none of our lakes"] += 1
                for wb in hits:
                    if wb.public_access_status == "closed":
                        continue
                    _add_fish(db, wb, group, zone.key, zone.years, record, at, keep, summary)
                    link_dataset(db, wb, record, source_key=zone.key, url=url)
                    touched.add(wb.id)
                    if group.verifies:
                        verified.add(wb.id)
                    if zone.opens:
                        opened.add(wb.id)

        if group.named:
            if by_county is None:
                by_county = _counties_by_lake(db, state)
            for w in group.named:
                k = (lake_key(w.name), _county_key(w.county))
                if k[0] in _GENERIC_KEYS:
                    summary.named_unmatched["no lake name"] += 1
                    continue
                hits = by_county.get(k, [])
                if len(hits) != 1:
                    summary.named_unmatched["no lake of that name in the county" if not hits
                                            else "several lakes of that name in the county"] += 1
                    continue
                wb = hits[0]
                if wb.public_access_status == "closed":
                    continue
                _add_fish(db, wb, group, w.key, dict(w.latest), record, at, keep, summary)
                link_dataset(db, wb, record, source_key=w.key[:64], url=url)
                touched.add(wb.id)
                verified.add(wb.id)

        prune_evidence(db, group.dataset, keep)
        summary.lakes[group.dataset] = len(touched)

    # Access points a source no longer lists go (only when every layer was read).
    if all(cache.get(layer.file) is not None for layer in LAYERS[code]):
        for prefix in ACCESS_PREFIXES[code]:
            refs = current_refs.get(prefix, set())
            for ap in db.scalars(select(AccessPoint).where(AccessPoint.osm_ref.like(f"{prefix}%"))):
                if ap.osm_ref not in refs:
                    db.delete(ap)
    db.flush()

    for wb_id in verified | opened:
        wb = db.get(Waterbody, wb_id)
        if wb is None:
            continue
        if wb_id in verified and wb.data_tier != "verified":
            wb.data_tier = "verified"
            summary.verified += 1
        if wb_id in opened and wb.public_access_status != "open":
            wb.public_access_status = "open"
            summary.opened += 1
    db.flush()
    # Replace OpenStreetMap's "nothing verified here" line on the lakes this
    # source verified (app/data_import/agency_summary.py).
    for wb_id in verified:
        wb = db.get(Waterbody, wb_id)
        if wb is not None:
            wb.access_summary = agency_summary(db, wb, AGENCY_NAMES[code])
    db.flush()
    summary.unplaced = mi.unplaced
    summary.access_added, summary.access_updated = mi.access_added, mi.access_updated
    summary.access_duplicate, summary.osm_confirmed = mi.access_duplicate, mi.osm_confirmed
    return summary


def main(argv: list[str] | None = None) -> int:
    from app.db.session import SessionLocal, engine
    from app.db.upgrades import prepare_database

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", required=True, choices=sorted(LAYERS))
    ap.add_argument("--osm", type=Path)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--fetch", action="store_true", help="download the state's layers into --cache first")
    ap.add_argument("--dry-run", action="store_true", help="do everything, then roll back")
    args = ap.parse_args(argv)
    code = args.state
    osm = args.osm or Path("osm_cache") / f"{code.lower()}_osm.json"
    if args.fetch:
        fetch_all(code, args.cache)
    files = {layer.file: (json.loads((args.cache / layer.file).read_text(encoding="utf-8"))
                          if (args.cache / layer.file).exists() else None) for layer in LAYERS[code]}
    if not any(files.values()):
        print(f"Nothing for {code} in {args.cache}: run with --fetch first.", file=sys.stderr)
        return 2
    prepare_database(engine)
    with SessionLocal() as db:
        try:
            s = run(db, code, json.loads(osm.read_text(encoding="utf-8")), files)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        if args.dry_run:
            db.rollback()
        else:
            db.commit()
    print(f"{code} agency data{' (dry run, nothing saved)' if args.dry_run else ''}:")
    print("  rows read: " + ", ".join(f"{k} {v}" for k, v in s.read.items()))
    print("  lakes touched: " + ", ".join(f"{k} {v}" for k, v in s.lakes.items()))
    print(f"  access points added {s.access_added}, updated {s.access_updated}, already there {s.access_duplicate}, "
          f"OpenStreetMap entrances confirmed {s.osm_confirmed}")
    print(f"  new species evidence {s.species_evidence}; lakes newly verified {s.verified}, newly open {s.opened}")
    print("  not matched: " + ", ".join(f"{k} {v}" for k, v in s.named_unmatched.most_common()))
    print("  left out: " + ", ".join(f"{k} {v}" for k, v in s.skipped.most_common()))
    print(f"  sites not placed: {len(s.unplaced)}; reasons: "
          + ", ".join(f"{k} {v}" for k, v in Counter(r.split(' (')[0] for _, r in s.unplaced).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
