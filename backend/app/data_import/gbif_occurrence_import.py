"""Species records from GBIF, the "reported" tier (docs/adr/0012-gbif-reported-species.md).

The statewide OSM layer (ADR 0010) knows a lake exists but nothing about its
fish. GBIF aggregates museum specimens, agency surveys (including Fishes of
Texas and TPWD) and iNaturalist research-grade observations. This importer
attaches those records to lakes, so a lake's panel can say "Largemouth Bass:
37 records, most recent 2023, from Fishes of Texas and iNaturalist".

The measurement that justified doing this is in
docs/experiments/2026-09-24-gbif-texas-coverage.md.

WHAT IT WRITES
--------------
One SpeciesOccurrence row per GBIF record inside a lake. Never a
WaterbodySpecies row: a record says a fish was recorded here once, not that
an official survey confirms it, and scoring and the AI advisor only read
confirmed species.

HOW A RECORD IS MATCHED TO A LAKE
---------------------------------
- Coordinates must be precise to MAX_UNCERTAINTY_M; fossils are dropped.
- A record goes to the smallest OSM lake bounding box containing it whose
  water it is on or within SHORE_M of, by the lake outlines water_shapes.py
  stored (ADR 0040), so bank and inflowing-creek records still count. Before
  2026-12-22 the box alone decided, and Lake Michigan's box, which reaches
  far inland, took records from Michigan ponds. A lake with no outline
  stored is still matched by its box.
- An OSM element that is one of our verified lakes (the importer's own twin
  rule) credits that verified lake, so TPWD lakes get their records too.

Re-running replaces every GBIF record for the state: records GBIF has since
removed or re-located disappear, nothing is duplicated.

Run from backend/, after the OSM import, on a machine that can reach
api.gbif.org. The experiment's download can be reused as-is:

    python -m app.data_import.gbif_occurrence_import --osm tx_osm.json --from-file gbif_tx_raw.json
    python -m app.data_import.gbif_occurrence_import --osm tx_osm.json --save-raw gbif_tx_raw.json
    python -m app.data_import.gbif_occurrence_import --state GA --osm ga_osm.json --save-raw gbif_ga_raw.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import httpx
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data_import.osm_waterbody_import import (
    OsmLake,
    _find_verified_twin,
    merge_pieces,
    parse_elements,
)
from app.db.session import Base, SessionLocal, engine
from app.knowledge.species_guides import GUIDES
from app.models.water import WaterPiece
from app.models.waterbody import SpeciesOccurrence, State, Waterbody
from app.services.reported_species import REPORTED_SINCE_YEAR
from app.services.water import SNAP_M, neighbour_cells, piece_distance

GBIF_API = "https://api.gbif.org/v1"
# Generous boxes around each state. Records outside the state proper are
# harmless: they only count if they fall inside one of its lakes.
STATE_BOUNDS: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {
    "TX": ((25.8, 36.6), (-106.7, -93.5)),
    "GA": ((30.3, 35.1), (-85.7, -80.7)),
    "CA": ((32.4, 42.1), (-124.6, -114.0)),
    # Both peninsulas; the box also covers bits of WI, IN, OH and Ontario,
    # whose records fall in no Michigan lake and are dropped.
    "MI": ((41.6, 48.4), (-90.5, -82.1)),
    "NY": ((40.4, 45.1), (-79.8, -71.8)),
    "PA": ((39.7, 42.3), (-80.6, -74.6)),
    "FL": ((24.4, 31.1), (-87.7, -79.9)),
    "NC": ((33.8, 36.6), (-84.4, -75.4)),
    "WI": ((42.4, 47.1), (-92.9, -86.7)),
    # Mainland and the Aleutians east of the 180th meridian; a box from
    # OpenStreetMap would span the whole globe.
    "AK": ((51.2, 71.5), (-179.2, -129.9)),
}
# Other states get a box drawn around their OpenStreetMap lakes (bounds_from_osm).
BOX_MARGIN_DEG = 0.05

# Only records from this year on are fetched for a new download; older ones
# aren't used anywhere (app/services/reported_species.py, 2026-12-21).
FETCH_SINCE_YEAR = REPORTED_SINCE_YEAR

# Minnesota's agency data is on hold (docs/data-sources.md), and MARIS is
# state agency survey data, so MARIS records there are left out.
NO_MARIS = frozenset({"MN"})
PAGE_SIZE = 300
# GBIF documents a 100,000-record paging depth, but users report errors past
# 10,000. Every query window is split until it holds fewer than this.
MAX_WINDOW = 9_000
MAX_UNCERTAINTY_M = 1_000
REQUEST_DELAY_S = 1.0

# Names GBIF may file a species under besides the guide's scientific name.
# Largemouth bass taxonomy is in flux (Florida bass, M. nigricans).
EXTRA_NAMES: dict[str, list[str]] = {
    "Largemouth Bass": ["Micropterus nigricans", "Micropterus floridanus"],
}


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------


def _get_json(client: httpx.Client, path: str, params: dict[str, Any]) -> dict[str, Any]:
    for attempt in range(6):
        try:
            resp = client.get(f"{GBIF_API}{path}", params=params)
        except httpx.TransportError:  # dropped connection: wait and ask again
            if attempt == 5:
                raise
            time.sleep(30 * 2**attempt)
            continue
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 5:
            # Honour Retry-After when GBIF sends it; otherwise back off
            # from 30 s (a few seconds is not enough after a big state).
            wait = resp.headers.get("Retry-After")
            time.sleep(float(wait) if wait and wait.isdigit() else 30 * 2**attempt)
            continue
        resp.raise_for_status()
        time.sleep(REQUEST_DELAY_S)
        data: dict[str, Any] = resp.json()
        return data
    raise RuntimeError("unreachable")


def resolve_taxon_keys(client: httpx.Client) -> dict[str, list[int]]:
    """Common name -> GBIF taxon keys. A synonym resolves to its accepted
    key, so records filed under either name are found."""
    keys: dict[str, list[int]] = {}
    for guide in GUIDES:
        names = [guide.scientific_name, *EXTRA_NAMES.get(guide.common_name, [])]
        found: list[int] = []
        for name in names:
            if "×" in name:  # hybrids aren't a GBIF species; recorded under a parent at best
                continue
            m = _get_json(client, "/species/match", {"name": name, "strict": "true"})
            key = m.get("acceptedUsageKey") or m.get("usageKey")
            if key and m.get("matchType") in {"EXACT", "FUZZY"} and m.get("rank") == "SPECIES":
                if key not in found:
                    found.append(int(key))
        keys[guide.common_name] = found
    return keys


@dataclass(frozen=True)
class Window:
    lat: tuple[float, float]
    lng: tuple[float, float]
    year: tuple[int, int]

    def params(self) -> dict[str, str]:
        return {
            "decimalLatitude": f"{self.lat[0]},{self.lat[1]}",
            "decimalLongitude": f"{self.lng[0]},{self.lng[1]}",
            "year": f"{self.year[0]},{self.year[1]}",
        }

    def split(self) -> tuple[Window, Window]:
        y0, y1 = self.year
        if y1 > y0:
            mid = (y0 + y1) // 2
            return Window(self.lat, self.lng, (y0, mid)), Window(self.lat, self.lng, (mid + 1, y1))
        a, b = self.lat
        mid_lat = (a + b) / 2
        return Window((a, mid_lat), self.lng, self.year), Window((mid_lat, b), self.lng, self.year)


BASE_FILTERS = {
    "country": "US",
    "hasCoordinate": "true",
    "hasGeospatialIssue": "false",
    "occurrenceStatus": "PRESENT",
}


def _fetch_window(client: httpx.Client, taxon_key: int, window: Window, depth: int = 0) -> list[dict[str, Any]]:
    params = {**BASE_FILTERS, "taxonKey": taxon_key, **window.params()}
    count = int(_get_json(client, "/occurrence/search", {**params, "limit": 0})["count"])
    if count == 0:
        return []
    if count > MAX_WINDOW and depth < 30:
        a, b = window.split()
        # GBIF ranges include both ends, so a record exactly on a latitude
        # split line comes back from both halves: keep one copy.
        merged: dict[Any, dict[str, Any]] = {}
        for r in _fetch_window(client, taxon_key, a, depth + 1) + _fetch_window(client, taxon_key, b, depth + 1):
            merged.setdefault(r.get("key"), r)
        return list(merged.values())
    out: list[dict[str, Any]] = []
    offset = 0
    while offset < count:
        page = _get_json(client, "/occurrence/search", {**params, "limit": PAGE_SIZE, "offset": offset})
        out.extend(page.get("results", []))
        if page.get("endOfRecords"):
            break
        offset += PAGE_SIZE
    return out


KEEP_FIELDS = (
    "key",
    "decimalLatitude",
    "decimalLongitude",
    "coordinateUncertaintyInMeters",
    "year",
    "basisOfRecord",
    "license",
    "datasetName",
    "institutionCode",
)


def bounds_from_osm(osm_payload: dict[str, Any]) -> tuple[tuple[float, float], tuple[float, float]]:
    """((south, north), (west, east)) around every lake in the payload."""
    lakes = parse_elements(osm_payload)[0]
    if not lakes:
        raise ValueError("no lakes in the OpenStreetMap payload")
    m = BOX_MARGIN_DEG
    return ((min(lk.bounds.south for lk in lakes) - m, max(lk.bounds.north for lk in lakes) + m),
            (min(lk.bounds.west for lk in lakes) - m, max(lk.bounds.east for lk in lakes) + m))


def fetch_all(
    client: httpx.Client, taxon_keys: dict[str, list[int]], state_code: str = "TX",
    bounds: tuple[tuple[float, float], tuple[float, float]] | None = None,
) -> list[dict[str, Any]]:
    lat, lng = bounds or STATE_BOUNDS[state_code]
    records: list[dict[str, Any]] = []
    seen: set[int] = set()
    full = Window(lat, lng, (FETCH_SINCE_YEAR, 2030))
    for common_name, keys in taxon_keys.items():
        for key in keys:
            raw = _fetch_window(client, key, full)
            print(f"  {common_name} (taxon {key}): {len(raw)} records")
            for r in raw:
                if r.get("key") in seen:
                    continue
                seen.add(r["key"])
                records.append({**{f: r.get(f) for f in KEEP_FIELDS}, "species": common_name})
    return records


# --------------------------------------------------------------------------
# Matching (pure)
# --------------------------------------------------------------------------

CELL_DEG = 0.1


class LakeIndex:
    """Grid index over lake bounding boxes; point -> smallest containing lake."""

    def __init__(self, lakes: list[OsmLake]) -> None:
        self.lakes = lakes
        self.cells: dict[tuple[int, int], list[int]] = defaultdict(list)
        for i, lake in enumerate(lakes):
            b = lake.bounds
            for cy in range(math.floor(b.south / CELL_DEG), math.floor(b.north / CELL_DEG) + 1):
                for cx in range(math.floor(b.west / CELL_DEG), math.floor(b.east / CELL_DEG) + 1):
                    self.cells[(cy, cx)].append(i)

    def lookup(self, lat: float, lng: float, near: Near | None = None) -> OsmLake | None:
        """The smallest lake whose box holds the point and, given `near`,
        whose water the point is near."""
        cell = (math.floor(lat / CELL_DEG), math.floor(lng / CELL_DEG))
        hits = [self.lakes[i] for i in self.cells.get(cell, []) if self.lakes[i].bounds.contains(lat, lng)]
        for lake in sorted(hits, key=lambda lake: lake.bounds.area()):
            if near is None or near(lake, lat, lng):
                return lake
        return None


# A record this close to a lake's outline is the lake's: photos from the bank,
# GPS error. The same distance a catch may be from named water (services/water.py).
SHORE_M = SNAP_M

Near = Callable[[OsmLake, float, float], bool]


class Outlines:
    """The lake outlines in water_pieces, for asking whether a point is on a
    lake's water or near it. Pieces are read one grid cell at a time."""

    def __init__(self, db: Session, waterbody_ids: Iterable[int]) -> None:
        self.db = db
        ids = sorted(set(waterbody_ids))
        self.outlined: set[int] = set()
        for i in range(0, len(ids), 900):
            self.outlined |= set(db.scalars(
                select(WaterPiece.waterbody_id).where(WaterPiece.waterbody_id.in_(ids[i:i + 900])).distinct()))
        self._cells: dict[int, list[tuple[int, str, str]]] = {}

    def _pieces(self, cell: int) -> list[tuple[int, str, str]]:
        if cell not in self._cells:
            self._cells[cell] = [
                (wid, shape, geometry) for wid, shape, geometry in self.db.execute(
                    select(WaterPiece.waterbody_id, WaterPiece.shape, WaterPiece.geometry)
                    .where(WaterPiece.cell == cell, WaterPiece.waterbody_id.is_not(None)))
            ]
        return self._cells[cell]

    def near(self, waterbody_id: int, lat: float, lng: float) -> bool:
        """On the lake's water or within SHORE_M of it; True for a lake with
        no outline stored (its box is all we have)."""
        if waterbody_id not in self.outlined:
            return True
        return any(
            wid == waterbody_id and piece_distance(shape, geometry, lat, lng) <= SHORE_M
            for cell in neighbour_cells(lat, lng)
            for wid, shape, geometry in self._pieces(cell)
        )


def near_water(db: Session, targets: dict[str, int]) -> Near:
    """A `near` test for LakeIndex.lookup. A lake that isn't in the database
    passes, so the record is still dropped as "lake not in database"."""
    outlines = Outlines(db, targets.values())

    def near(lake: OsmLake, lat: float, lng: float) -> bool:
        wb_id = targets.get(lake.osm_ref)
        return wb_id is None or outlines.near(wb_id, lat, lng)

    return near


def usable(record: dict[str, Any]) -> bool:
    u = record.get("coordinateUncertaintyInMeters")
    return u is None or float(u) <= MAX_UNCERTAINTY_M


def license_family(url: str | None) -> str:
    u = (url or "").lower()
    if "publicdomain/zero" in u or "cc0" in u:
        return "CC0"
    if "by-nc" in u:
        return "CC BY-NC"
    if "/by/" in u or "cc_by_4" in u or u.endswith("by/4.0/legalcode"):
        return "CC BY"
    return "other/unknown"


def source_group(record: dict[str, Any]) -> str:
    """Who collected the record, in the groups the UI shows. Checked against
    every institution/dataset pair in the Texas and Georgia downloads.

    MARIS (Multistate Aquatic Resources Information System) is state fish
    and wildlife agencies' sampling-survey data, pooled by a consortium of
    those agencies (USGS support ended in 2014). It is 82% of Georgia's
    download and none of Texas's, mostly 1986-2010, at fixed survey stations
    — which is why a few reservoirs hold most of Georgia's records."""
    dataset = (record.get("datasetName") or "").lower()
    institution = (record.get("institutionCode") or "").lower()
    if "fishes of texas" in dataset:
        return "fishes_of_texas"
    if institution == "inaturalist" or "inaturalist" in dataset:
        return "inaturalist"
    if institution == "tpwd":
        return "tpwd"
    if "multistate aquatic resources information system" in dataset:
        return "maris"
    return "other"


GUIDE_NAMES = frozenset(g.common_name for g in GUIDES)


@dataclass
class MatchSummary:
    records_read: int = 0
    duplicates: int = 0
    skipped: dict[str, int] = field(default_factory=dict)
    matched: int = 0
    lakes_with_records: int = 0
    by_license: dict[str, int] = field(default_factory=dict)


def match_records(
    lakes: list[OsmLake],
    records: list[dict[str, Any]],
    target_for: dict[str, int],  # osm_ref -> waterbody id
    near: Near | None = None,
) -> tuple[list[tuple[int, dict[str, Any]]], MatchSummary]:
    """(waterbody_id, record) pairs, plus what was dropped and why."""
    summary = MatchSummary(records_read=len(records))
    skipped: Counter[str] = Counter()
    index = LakeIndex(lakes)
    seen: set[Any] = set()
    out: list[tuple[int, dict[str, Any]]] = []
    for r in records:
        if r.get("key") in seen:
            summary.duplicates += 1
            continue
        seen.add(r.get("key"))
        if r.get("species") not in GUIDE_NAMES:
            skipped["not a guide species"] += 1
            continue
        if r.get("basisOfRecord") == "FOSSIL_SPECIMEN":
            skipped["fossil"] += 1
            continue
        if r.get("decimalLatitude") is None or r.get("decimalLongitude") is None:
            skipped["no coordinates"] += 1
            continue
        if not usable(r):
            skipped["coordinates imprecise"] += 1
            continue
        lat, lng = float(r["decimalLatitude"]), float(r["decimalLongitude"])
        lake = index.lookup(lat, lng, near)
        if lake is None:
            boxed = near is not None and index.lookup(lat, lng) is not None
            skipped["in a lake's box, off its water" if boxed else "not in any lake"] += 1
            continue
        wb_id = target_for.get(lake.osm_ref)
        if wb_id is None:
            skipped["lake not in database"] += 1
            continue
        out.append((wb_id, r))
    summary.skipped = dict(skipped)
    summary.matched = len(out)
    summary.lakes_with_records = len({wb_id for wb_id, _ in out})
    summary.by_license = dict(Counter(license_family(r.get("license")) for _, r in out).most_common())
    return out, summary


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------


def lake_targets(db: Session, state: State, lakes: list[OsmLake]) -> dict[str, int]:
    """Which waterbody each OSM element stands for. Usually the row the OSM
    import created for it; for an element that is one of our verified lakes,
    that verified lake, even when it's a second element of the same lake
    (OSM often maps a reservoir as a way plus a relation, or by its arms)."""
    by_ref = {
        wb.osm_ref: wb.id
        for wb in db.scalars(
            select(Waterbody).where(Waterbody.state_id == state.id, Waterbody.osm_ref.is_not(None))
        )
        if wb.osm_ref is not None
    }
    verified = list(
        db.scalars(select(Waterbody).where(Waterbody.state_id == state.id, Waterbody.data_tier == "verified"))
    )
    targets: dict[str, int] = {}
    for lake in lakes:
        row = next((by_ref[ref] for ref in lake.refs if ref in by_ref), None)
        if row is not None:
            targets[lake.osm_ref] = row
            continue
        twin = _find_verified_twin(lake, verified)
        if twin is not None:
            targets[lake.osm_ref] = twin.id
    return targets


def replace_occurrences(
    db: Session,
    state: State,
    matched: list[tuple[int, dict[str, Any]]],
    now: datetime | None = None,
) -> None:
    now = now or datetime.now(timezone.utc)
    state_lakes = select(Waterbody.id).where(Waterbody.state_id == state.id)
    db.execute(
        delete(SpeciesOccurrence).where(
            SpeciesOccurrence.source == "gbif", SpeciesOccurrence.waterbody_id.in_(state_lakes)
        )
    )
    rows = [
        {
            "waterbody_id": wb_id,
            "species_name": r["species"],
            "source": "gbif",
            "source_record_id": str(r["key"]),
            "year": int(r["year"]) if r.get("year") is not None else None,
            "basis_of_record": r.get("basisOfRecord"),
            "source_group": source_group(r),
            "dataset_name": (r.get("datasetName") or None) and str(r["datasetName"])[:256],
            "institution_code": (r.get("institutionCode") or None) and str(r["institutionCode"])[:128],
            "license": license_family(r.get("license")),
            "latitude": float(r["decimalLatitude"]),
            "longitude": float(r["decimalLongitude"]),
            "imported_at": now,
        }
        for wb_id, r in matched
    ]
    # A lake on a state line is in both states' OpenStreetMap extracts, and
    # the query boxes overlap: a record the neighbouring state already holds
    # stays with it (one row per GBIF record).
    ids = [row["source_record_id"] for row in rows]
    taken: set[str] = set()
    for i in range(0, len(ids), 900):
        taken |= set(db.scalars(select(SpeciesOccurrence.source_record_id).where(
            SpeciesOccurrence.source == "gbif", SpeciesOccurrence.source_record_id.in_(ids[i:i + 900]))))
    rows = [row for row in rows if row["source_record_id"] not in taken]
    if rows:
        db.execute(insert(SpeciesOccurrence), rows)
    db.flush()


def run(db: Session, state_code: str, osm_payload: dict[str, Any], records: list[dict[str, Any]]) -> MatchSummary:
    state = db.scalar(select(State).where(State.code == state_code.upper()))
    if state is None:
        raise ValueError(f"no {state_code} lakes in the database; run the OSM import first")
    # The same merged lakes the OSM import stored (merge_pieces), so a record
    # in any piece of a lake goes to that lake.
    lakes = merge_pieces(parse_elements(osm_payload)[0])
    targets = lake_targets(db, state, lakes)
    left_out = 0
    if state.code in NO_MARIS:
        kept = [r for r in records if source_group(r) != "maris"]
        left_out, records = len(records) - len(kept), kept
    matched, summary = match_records(lakes, records, targets, near_water(db, targets))
    if left_out:
        summary.records_read += left_out
        summary.skipped["MARIS (state agency data on hold here)"] = left_out
    replace_occurrences(db, state, matched)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", default="TX")
    parser.add_argument("--osm", type=Path, required=True, help="the Overpass file the OSM import used (--save-raw)")
    parser.add_argument("--from-file", type=Path, help="reuse GBIF records saved by --save-raw")
    parser.add_argument("--save-raw", type=Path, help="save fetched GBIF records here")
    args = parser.parse_args(argv)

    code = args.state.upper()
    osm_payload = json.loads(args.osm.read_text(encoding="utf-8"))
    bounds = STATE_BOUNDS.get(code) or bounds_from_osm(osm_payload)
    if args.from_file:
        records = json.loads(args.from_file.read_text(encoding="utf-8"))
    else:
        headers = {"User-Agent": get_settings().nominatim_user_agent}
        with httpx.Client(timeout=60, headers=headers) as client:
            print("Resolving species names on GBIF...")
            keys = resolve_taxon_keys(client)
            print(f"Fetching {code} records (a few minutes)...")
            records = fetch_all(client, keys, code, bounds)
        if args.save_raw:
            # A bad path must not throw away minutes of downloading: warn
            # and import anyway (the records are only a cache for re-runs).
            try:
                args.save_raw.write_text(json.dumps(records), encoding="utf-8")
                print(f"raw records saved to {args.save_raw}")
            except OSError as exc:
                print(f"warning: could not save raw records to {args.save_raw} ({exc}); importing anyway", file=sys.stderr)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        summary = run(db, code, osm_payload, records)
        db.commit()
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        db.close()

    print(f"GBIF records read: {summary.records_read}" + (f" ({summary.duplicates} duplicates)" if summary.duplicates else ""))
    print(f"saved {summary.matched} records on {summary.lakes_with_records} lakes")
    print("licences: " + ", ".join(f"{k} {v}" for k, v in summary.by_license.items()))
    print("not saved: " + ", ".join(f"{k} {v}" for k, v in sorted(summary.skipped.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
