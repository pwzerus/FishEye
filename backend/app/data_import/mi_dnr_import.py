"""Michigan DNR: fish stocking, family fishing sites, boat launches.

Three layers the Michigan Department of Natural Resources publishes on the
State's ArcGIS organisation (Jdnp1TjADvSDxMAX). Each item's licence says:
"This dataset is a public record and, as more fully described below, there
are no restrictions on the use, reproduction, or distribution of this
dataset." That makes them OPEN (docs/data-sources.md, Michigan). The DNR
website's own terms (michigan.gov/dnrpolicies) cover the website, not these
datasets, whose licence says it doesn't apply to "other materials or content"
on the portal.

- Fish stocking events (FishStockingReportGISAGO, 1979 to now; we take 2016
  on): each lake DNR stocked gets the species as confirmed evidence, with
  the latest year. Private plants under permit are left out. Stocking rows
  name a water and a county, not a point, so a lake matches when exactly one
  lake of that name lies in that county; anything else is listed, not
  guessed.
- Family Friendly Fishing Points (~270 sites DNR picked as easy to reach,
  likely to catch fish, good for families): a confirmed public access point
  on the lake, and the species DNR lists there. Sites on privately managed
  water are left out.
- Developed Boating Access Sites (~1,300 state-sponsored launches): a
  confirmed public boat ramp on the lake.

The Michigan Fish Atlas (same licence) is not imported: of its 12,270
records since 2000, 9 are from inland lakes; the rest are Great Lakes and
stream samples, which a lake's box would wrongly credit to the nearest big
lake. Its Source column names people (data-sourcing rule 8).

A lake with DNR stocking or a DNR family fishing site is marked verified;
one with a DNR access site (family site or launch) is marked open.

    python -m app.data_import.mi_dnr_import --fetch          # download into mi_dnr_cache/
    python -m app.data_import.mi_dnr_import                  # re-import from the cache
    python -m app.data_import.mi_dnr_import --dry-run

Run the OpenStreetMap import for Michigan first (osm_cache/mi_osm.json).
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
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data_import.ga_wrd_import import _GENERIC_KEYS, BoxIndex, Site, lake_key, match_site
from app.data_import.gbif_occurrence_import import lake_targets
from app.data_import.osm_waterbody_import import merge_pieces, parse_elements
from app.data_import.agency_summary import AGENCY_NAMES, agency_summary
from app.data_import.provenance import DATASETS, USER_AGENT, add_evidence, link_dataset, prune_evidence, source_record
from app.data_import.species_names import GENERIC_NAMES, canonical
from app.data_import.tpwd_statewide_import import km_between
from app.models.waterbody import AccessPoint, State, Waterbody

ORG = "https://services3.arcgis.com/Jdnp1TjADvSDxMAX/arcgis/rest/services"
FAMILY_LAYER = f"{ORG}/family_friendly_fishing_readonly/FeatureServer/0"
BOATING_LAYER = f"{ORG}/DNR_State_Sponsored_Developed_Boating_Access_Sites_Public_View/FeatureServer/0"
STOCKING_TABLE = (
    "https://utility.arcgis.com/usrsvcs/servers/fc7739be5f5247e7bf7f2c6bc9471140"
    "/rest/services/DNR/FishStockingReportGISAGO/MapServer/0"
)
DEFAULT_CACHE = Path("mi_dnr_cache")
PAGE_SIZE = 1000
STOCKING_SINCE = "2016-01-01"

# (file, layer, where, order by, fields kept, seconds between pages)
LAYERS = (
    ("family_fishing.json", FAMILY_LAYER, "1=1", "OBJECTID",
     "OBJECTID,Waterbody_Name,Waterbody_Size,Who_manages_waterbody,Shore__Pier__Boat_fishing,County,"
     "City___Township,Hours_of_Operation,Parking,Entrance_Fee,Fish_Species,Bait,Bathrooms,Amenities,POINT_X,POINT_Y", 1.0),
    ("boating_access.json", BOATING_LAYER, "1=1", "OBJECTID",
     "OBJECTID,LEGACYID,name,waterbody,WaterbodyType,BAS_Type,OWNEDBY,Latitude,Longitude,nLanes,CarryDown,nPiers,"
     "nTrailerableParking,nVehicleOnlyParking,nVaultToilets,nFlushToilets", 1.0),
    ("stocking.json", STOCKING_TABLE, f"stocking_date >= DATE '{STOCKING_SINCE}'", "ObjectID",
     "ObjectID,County_Name,Water_Body_Name,waters_id,SPEC_COMM_Alt,stocking_date,Number_Fish_Stocked,Operation", 2.0),
)

DUPLICATE_ACCESS_M = 150.0
SITE_MARGIN_M = 300.0


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------


def fetch_layer(client: Any, url: str, where: str, order_by: str, fields: str, delay_s: float) -> list[dict[str, Any]]:
    """Every row of a layer or table, a page at a time, points in WGS84."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        params = {
            "where": where, "outFields": fields, "outSR": "4326", "orderByFields": order_by,
            "resultOffset": str(offset), "resultRecordCount": str(PAGE_SIZE), "f": "json",
        }
        for attempt in range(4):
            resp = client.get(f"{url}/query", params=params)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(5 * 2**attempt)
                continue
            resp.raise_for_status()
            break
        body = resp.json()
        if "error" in body:
            raise RuntimeError(f"{url}: {body['error']}")
        page = body.get("features") or []
        rows += page
        time.sleep(delay_s)
        if not page or not body.get("exceededTransferLimit"):
            return rows
        offset += len(page)


def fetch_all(cache: Path) -> None:
    import httpx

    cache.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    with httpx.Client(timeout=120, headers={"User-Agent": USER_AGENT}) as client:
        for filename, url, where, order, fields, delay in LAYERS:
            rows = fetch_layer(client, url, where, order, fields, delay)
            (cache / filename).write_text(
                json.dumps({"fetched_at": now, "source": url, "where": where, "features": rows}), encoding="utf-8")
            print(f"{len(rows)} rows saved to {cache / filename}")


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------


def _num(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _acres(text: Any) -> float:
    m = re.search(r"([\d,.]+)\s*acre", str(text or ""), re.I)
    return float(m.group(1).replace(",", "")) if m else 0.0


def fish_names(text: str | None) -> list[str]:
    """DNR's species list ("Bluegill, Largemouth Bass, Sunfish") as canonical
    names; generic words ("Sunfish", "Catfish") and fish not mapped are left out."""
    out: list[str] = []
    for part in re.split(r"[,;/]|\band\b", text or ""):
        hit = canonical(part.strip())
        if hit and hit[0] not in GENERIC_NAMES and hit[0] not in out:
            out.append(hit[0])
    return out


def _modes(text: Any) -> set[str]:
    t = str(text or "").lower()
    return {m for m in ("shore", "pier", "boat") if m in t}


def parse_family(features: list[dict[str, Any]]) -> tuple[list[Site], Counter[str]]:
    sites: list[Site] = []
    skipped: Counter[str] = Counter()
    for f in features:
        a = f.get("attributes") or {}
        g = f.get("geometry") or {}
        lat, lng = _num(g.get("y")) or _num(a.get("POINT_Y")), _num(g.get("x")) or _num(a.get("POINT_X"))
        if lat is None or lng is None:
            skipped["no coordinates"] += 1
            continue
        if re.match(r"\s*(primarily\s+)?private", str(a.get("Who_manages_waterbody") or ""), re.I):
            skipped["privately managed water"] += 1
            continue
        modes = _modes(a.get("Shore__Pier__Boat_fishing"))
        access = "pier" if "pier" in modes else "bank" if "shore" in modes else "boat_ramp" if "boat" in modes else "bank"
        name = str(a.get("Waterbody_Name") or "").strip()
        sites.append(Site(
            wrd_id=int(a["OBJECTID"]), name=name or "Family fishing site", waterbody=name, water_type="",
            county=str(a.get("County") or "").strip(), latitude=lat, longitude=lng,
            acres=_acres(a.get("Waterbody_Size")), access_type=access,
            parking=bool(str(a.get("Parking") or "").strip()) and "no parking" not in str(a.get("Parking")).lower(),
            species=tuple(fish_names(a.get("Fish_Species"))),
        ))
    return sites, skipped


def parse_boating(features: list[dict[str, Any]]) -> tuple[list[tuple[str, Site]], Counter[str]]:
    sites: list[tuple[str, Site]] = []
    skipped: Counter[str] = Counter()
    for f in features:
        a = f.get("attributes") or {}
        g = f.get("geometry") or {}
        lat, lng = _num(g.get("y")) or _num(a.get("Latitude")), _num(g.get("x")) or _num(a.get("Longitude"))
        if lat is None or lng is None:
            skipped["no coordinates"] += 1
            continue
        wtype = str(a.get("WaterbodyType") or "")
        if "great lake" in wtype.lower() or "river" in wtype.lower():
            skipped["Great Lake or river"] += 1
            continue
        if str(a.get("OWNEDBY") or "").strip().lower() == "private":
            skipped["privately owned"] += 1
            continue
        ref = f"mi_bas/{a.get('LEGACYID') or a.get('OBJECTID')}"[:32]
        parking = any((_num(a.get(k)) or 0) > 0 for k in ("nTrailerableParking", "nVehicleOnlyParking"))
        sites.append((ref, Site(
            wrd_id=int(a["OBJECTID"]), name=str(a.get("name") or "Boat launch").strip(),
            waterbody=str(a.get("waterbody") or "").strip(), water_type=wtype, county="",
            latitude=lat, longitude=lng, acres=0.0, access_type="boat_ramp", parking=parking, species=(),
        )))
    return sites, skipped


@dataclass
class Stocked:
    water_id: str
    name: str
    county: str
    latest: dict[str, int] = field(default_factory=dict)  # species -> latest year


def parse_stocking(features: list[dict[str, Any]]) -> tuple[list[Stocked], Counter[str]]:
    by_water: dict[str, Stocked] = {}
    skipped: Counter[str] = Counter()
    for f in features:
        a = f.get("attributes") or {}
        if "private" in str(a.get("Operation") or "").lower():
            skipped["private plant under permit"] += 1
            continue
        hit = canonical(str(a.get("SPEC_COMM_Alt") or "").strip())
        if not hit or hit[0] in GENERIC_NAMES:
            skipped["species not mapped"] += 1
            continue
        ms = _num(a.get("stocking_date"))
        if ms is None:
            skipped["no date"] += 1
            continue
        year = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).year
        wid = str(a.get("waters_id") or a.get("Water_Body_Name"))
        row = by_water.setdefault(wid, Stocked(wid, str(a.get("Water_Body_Name") or "").strip(),
                                               str(a.get("County_Name") or "").strip()))
        row.latest[hit[0]] = max(year, row.latest.get(hit[0], 0))
    return list(by_water.values()), skipped


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------


@dataclass
class ImportSummary:
    family_read: int = 0
    boating_read: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    unplaced: list[tuple[str, str]] = field(default_factory=list)
    access_added: int = 0
    access_updated: int = 0
    access_duplicate: int = 0
    osm_confirmed: int = 0
    family_lakes: int = 0
    boating_lakes: int = 0
    stocked_waters: int = 0
    stocked_lakes: int = 0
    stocking_unmatched: Counter[str] = field(default_factory=Counter)
    species_evidence: int = 0
    verified: int = 0
    opened: int = 0


def _fetched_at(payload: dict[str, Any] | None) -> datetime:
    stamp = (payload or {}).get("fetched_at")
    if stamp:
        return datetime.fromisoformat(stamp).astimezone(timezone.utc).replace(tzinfo=None)
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _write_access(db: Session, wb: Waterbody, ref: str, site: Site, summary: ImportSummary) -> None:
    existing = list(wb.access_points)
    mine = next((ap for ap in existing if ap.osm_ref == ref), None)
    if mine is None:
        near = [ap for ap in existing
                if km_between(ap.latitude, ap.longitude, site.latitude, site.longitude) * 1000 < DUPLICATE_ACCESS_M]
        if any(ap.public_status == "confirmed_public" for ap in near):
            summary.access_duplicate += 1
            return
        for ap in near:  # OpenStreetMap's entrance at this spot, now confirmed by DNR
            wb.access_points.remove(ap)
            summary.osm_confirmed += 1
        db.flush()
        mine = AccessPoint(osm_ref=ref, public_status="confirmed_public")
        wb.access_points.append(mine)
        summary.access_added += 1
    else:
        summary.access_updated += 1
    mine.name = site.name[:128]
    mine.latitude = site.latitude
    mine.longitude = site.longitude
    mine.access_type = site.access_type
    mine.parking = site.parking
    mine.public_status = "confirmed_public"


def _place(sites: list[tuple[str, Site]], index: BoxIndex, targets: dict[str, int], summary: ImportSummary) -> dict[int, list[tuple[str, Site]]]:
    by_lake: dict[int, list[tuple[str, Site]]] = defaultdict(list)
    for ref, site in sites:
        lake, method = match_site(site, index)
        if lake is None:
            summary.unplaced.append((site.name, "no lake on the map here" if method == "none" else "several lakes here, none with its name"))
            continue
        wb_id = targets.get(lake.osm_ref)
        if wb_id is None:
            summary.unplaced.append((site.name, f"its lake ({lake.name}) is not in the database"))
            continue
        by_lake[wb_id].append((ref, site))
    return by_lake


def _county_key(name: str) -> str:
    return re.sub(r"\s+(county|parish)$", "", name.strip().lower())


def import_stocking(db: Session, state: State, waters: list[Stocked], retrieved_at: datetime, summary: ImportSummary) -> set[int]:
    """Confirmed species from DNR stocking, matched by lake name within the county."""
    from app.services.counties import load

    counties = load()
    by_key: dict[tuple[str, str], list[Waterbody]] = defaultdict(list)
    for wb in db.scalars(select(Waterbody).where(Waterbody.state_id == state.id)):
        c = counties.at(wb.latitude, wb.longitude)
        if c is not None:
            by_key[(lake_key(wb.name), _county_key(c.name))].append(wb)
    record = source_record(db, "mi_dnr_stocking", retrieved_at)
    url = DATASETS["mi_dnr_stocking"].url
    keep: set[str] = set()
    lakes: set[int] = set()
    for w in waters:
        key = (lake_key(w.name), _county_key(w.county))
        if key[0] in _GENERIC_KEYS:
            summary.stocking_unmatched["no lake name"] += 1
            continue
        hits = by_key.get(key, [])
        if len(hits) != 1:
            summary.stocking_unmatched["no lake of that name in the county" if not hits else "several lakes of that name in the county"] += 1
            continue
        wb = hits[0]
        if wb.public_access_status == "closed":
            summary.stocking_unmatched["lake closed to the public"] += 1
            continue
        summary.stocked_waters += 1
        for name, year in sorted(w.latest.items()):
            skey = f"{w.water_id}:{name}"
            keep.add(skey)
            if add_evidence(db, wb, name, source="mi_dnr_stocking", source_key=skey, kind="stocking", year=year,
                            evidence=f"Michigan DNR stocked {name} here in {year}.", source_url=url,
                            record=record, confidence="confirmed", now=retrieved_at):
                summary.species_evidence += 1
        link_dataset(db, wb, record, source_key=w.water_id, url=url)
        lakes.add(wb.id)
    prune_evidence(db, "mi_dnr_stocking", keep)
    summary.stocked_lakes = len(lakes)
    return lakes


def run(db: Session, osm_payload: dict[str, Any], cache: dict[str, dict[str, Any] | None]) -> ImportSummary:
    state = db.scalar(select(State).where(State.code == "MI"))
    if state is None:
        raise ValueError("no Michigan lakes in the database; run the OpenStreetMap import for MI first")
    lakes = merge_pieces(parse_elements(osm_payload)[0])
    targets = lake_targets(db, state, lakes)
    index = BoxIndex(lakes, SITE_MARGIN_M)
    summary = ImportSummary()
    verified: set[int] = set()
    opened: set[int] = set()

    family = cache.get("family_fishing.json")
    if family is not None:
        at = _fetched_at(family)
        record = source_record(db, "mi_dnr_family_fishing", at)
        url = DATASETS["mi_dnr_family_fishing"].url
        sites, skipped = parse_family(family.get("features") or [])
        summary.family_read = len(family.get("features") or [])
        summary.skipped.update({f"family: {k}": v for k, v in skipped.items()})
        keep: set[str] = set()
        placed = _place([(f"mi_ffw/{s.wrd_id}", s) for s in sites], index, targets, summary)
        for wb_id, group in placed.items():
            wb = db.get(Waterbody, wb_id)
            if wb is None or wb.public_access_status == "closed":
                continue
            for ref, site in group:
                _write_access(db, wb, ref, site, summary)
                for name in site.species:
                    skey = f"{site.wrd_id}:{name}"
                    keep.add(skey)
                    if add_evidence(db, wb, name, source="mi_dnr_family_fishing", source_key=skey, kind="agency_list",
                                    year=at.year, evidence=f"Michigan DNR lists {name} at its family fishing site here.",
                                    source_url=url, record=record, confidence="confirmed", now=at):
                        summary.species_evidence += 1
            link_dataset(db, wb, record, url=url)
            verified.add(wb.id)
            opened.add(wb.id)
        prune_evidence(db, "mi_dnr_family_fishing", keep)
        summary.family_lakes = len(placed)

    boating = cache.get("boating_access.json")
    if boating is not None:
        record = source_record(db, "mi_dnr_boating_access", _fetched_at(boating))
        sites_b, skipped = parse_boating(boating.get("features") or [])
        summary.boating_read = len(boating.get("features") or [])
        summary.skipped.update({f"launch: {k}": v for k, v in skipped.items()})
        placed = _place(sites_b, index, targets, summary)
        for wb_id, group in placed.items():
            wb = db.get(Waterbody, wb_id)
            if wb is None or wb.public_access_status == "closed":
                continue
            for ref, site in group:
                _write_access(db, wb, ref, site, summary)
            link_dataset(db, wb, record, url=DATASETS["mi_dnr_boating_access"].url)
            opened.add(wb.id)
        summary.boating_lakes = len(placed)

    current = {ref for ref, _ in sites_b} if boating is not None else set()
    if family is not None:
        current |= {f"mi_ffw/{s.wrd_id}" for s in sites}
    for prefix, loaded in (("mi_bas/", boating is not None), ("mi_ffw/", family is not None)):
        if loaded:
            for ap in db.scalars(select(AccessPoint).where(AccessPoint.osm_ref.like(f"{prefix}%"))):
                if ap.osm_ref not in current:
                    db.delete(ap)
    db.flush()

    stocking = cache.get("stocking.json")
    if stocking is not None:
        waters, skipped = parse_stocking(stocking.get("features") or [])
        summary.skipped.update({f"stocking: {k}": v for k, v in skipped.items()})
        verified |= import_stocking(db, state, waters, _fetched_at(stocking), summary)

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
            wb.access_summary = agency_summary(db, wb, AGENCY_NAMES["MI"])
    db.flush()
    return summary


def main(argv: list[str] | None = None) -> int:
    from app.db.session import SessionLocal, engine
    from app.db.upgrades import prepare_database

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--osm", type=Path, default=Path("osm_cache") / "mi_osm.json")
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--fetch", action="store_true", help="download the three DNR layers into --cache first")
    ap.add_argument("--dry-run", action="store_true", help="do everything, then roll back")
    args = ap.parse_args(argv)
    if args.fetch:
        fetch_all(args.cache)
    files = {name: (json.loads((args.cache / name).read_text(encoding="utf-8")) if (args.cache / name).exists() else None)
             for name, *_ in LAYERS}
    if not any(files.values()):
        print(f"Nothing in {args.cache}: run with --fetch first.", file=sys.stderr)
        return 2
    prepare_database(engine)
    with SessionLocal() as db:
        try:
            s = run(db, json.loads(args.osm.read_text(encoding="utf-8")), files)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        if args.dry_run:
            db.rollback()
        else:
            db.commit()
    print(f"MI DNR{' (dry run, nothing saved)' if args.dry_run else ''}:")
    print(f"  family fishing sites read {s.family_read}, on {s.family_lakes} lakes; launches read {s.boating_read}, on {s.boating_lakes} lakes")
    print(f"  access points added {s.access_added}, updated {s.access_updated}, already there {s.access_duplicate}, "
          f"OpenStreetMap entrances confirmed {s.osm_confirmed}")
    print(f"  stocked waters matched to a lake {s.stocked_waters} ({s.stocked_lakes} lakes); not matched: "
          + ", ".join(f"{k} {v}" for k, v in s.stocking_unmatched.most_common()))
    print(f"  new species evidence {s.species_evidence}; lakes newly verified {s.verified}, newly open {s.opened}")
    print("  left out: " + ", ".join(f"{k} {v}" for k, v in s.skipped.most_common()))
    print(f"  sites not placed: {len(s.unplaced)}; reasons: "
          + ", ".join(f"{k} {v}" for k, v in Counter(r.split(' (')[0] for _, r in s.unplaced).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
