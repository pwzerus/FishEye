"""Trip planner (api/trip_plan.py, the /trip page).

A person gives a place (a ZIP code or "Town, ST"), a day, and ticks a few
boxes (first time, no boat, a fish they want). The code does all
the choosing: which water is near, confirmed open to the public, and has fish
on record; the forecast for that day; sunrise and sunset; the state's rules;
the guide and handbook passages that fit. Each of those becomes a numbered
fact with its source. The model (Ask's model, Haiku) only writes the facts
up as a one-page plan, every sentence carrying the ids of the facts it uses,
and says plainly what isn't known. `check` then verifies the plan against
the facts: no unknown or missing citations, no number a cited fact doesn't
hold, no lake the facts don't name, nothing about how thick ice is.

Opened in CA, TX, GA and MI (docs/adr pending; the owner, 2026-12-08).
"""
from __future__ import annotations

import json
from functools import lru_cache
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.data_import.provenance import DATASETS, USER_AGENT
from app.knowledge import jurisdictions
from app.knowledge.angling_handbook import get_topic
from app.knowledge.species_guides import get_guide, slugify, sources_for
from app.knowledge.state_licenses import STATE_LICENSES
from app.knowledge.translations import table
from app.models.waterbody import AccessPoint, State, Waterbody
from app.services.reported_species import recent

# Every state and DC since 2026-12-22 (the product owner: open it everywhere we can).
# Nine have state agency data; the rest national data only (PAD-US, USGS NAS,
# GBIF), so where nothing nearby qualifies the reply says so (no_water).
OPEN_STATES = tuple(sorted(jurisdictions.STATE_NAMES))
# "kids" was dropped 2026-12-18 (the product owner: children can go anywhere).
OPTIONS = ("first_time", "shore_only")
RADII_KM = (40.0, 80.0)
MAX_SPOTS = 3
SITE = "https://fisheyefishing.com"
# For first trips, the fish to plan for, easiest first.
EASY_FISH = ("Bluegill", "Redear Sunfish", "Pumpkinseed", "Green Sunfish", "Yellow Perch", "Black Crappie",
             "White Crappie", "Channel Catfish", "Largemouth Bass")
PANFISH = frozenset({
    "Bluegill", "Redear Sunfish", "Pumpkinseed", "Green Sunfish", "Redbreast Sunfish", "Longear Sunfish",
    "Yellow Perch", "Black Crappie", "White Crappie", "Rock Bass", "Warmouth",
})
# Water no one should be sent to fish, whatever records sit in it.
NOT_FOR_FISHING = re.compile(
    r"\b(oxidation|sewage|waste ?water|treatment|settling|evaporation|tailings?|percolation|detention|"
    r"retention|stormwater|lagoons?|wetlands?)\b", re.I)
MI_ICE_PAGE = "https://www.michigan.gov/dnr/things-to-do/winter/ice-fish"
# Each northern state's own ice page (link only), shown December to March.
ICE_PAGES = {
    "MI": ("Michigan DNR", MI_ICE_PAGE, "密歇根州自然资源部"),
    "NY": ("NYS DEC", "https://dec.ny.gov/things-to-do/ice-fishing", "纽约州环境保护部"),
    "PA": ("Pennsylvania Fish and Boat Commission", "https://www.pa.gov/agencies/fishandboat/fishing/basics/ice-fishing.html",
           "宾夕法尼亚州渔业和划船委员会"),
    "WI": ("Wisconsin DNR", "https://dnr.wisconsin.gov/Education/OutdoorSkills/IceSafety", "威斯康星州自然资源部"),
    # Standing agency pages on ice safety, each opened and read 2026-12-22. States
    # with only a dated news release or no page (AK, KS, KY, NM, NV, OR, SD, UT, VA,
    # WV, WY) get the plain line that names the agency instead.
    "CO": ("Colorado Parks and Wildlife", "https://cpw.state.co.us/activities/fishing/learn-fish/ice-fishing",
           "科罗拉多州公园与野生动物局"),
    "CT": ("CT DEEP", "https://portal.ct.gov/deep/outdoor-recreation/ice-safety", "康涅狄格州能源与环境保护部"),
    "IA": ("Iowa DNR", "https://www.iowadnr.gov/things-do/fishing/fishing-tips-safety/ice-fishing", "爱荷华州自然资源部"),
    "ID": ("Idaho Fish and Game", "https://idfg.idaho.gov/ice-fishing-safety", "爱达荷州渔猎部"),
    "IL": ("Illinois DNR", "https://ifishillinois.org/Pages/Fishing/LearnToFish/IceFishing", "伊利诺伊州自然资源部"),
    "IN": ("Indiana DNR", "https://www.in.gov/dnr/fish-and-wildlife/fishing/ice-fishing-safely/", "印第安纳州自然资源部"),
    "MA": ("MassWildlife", "https://www.mass.gov/info-details/ice-strength-and-safety", "马萨诸塞州渔业和野生动物处"),
    "MD": ("Maryland DNR", "https://dnr.maryland.gov/nrp/Pages/Ice-Dangers-and-Safety.aspx", "马里兰州自然资源部"),
    "ME": ("Maine IF&W", "https://www.maine.gov/ifw/programs-resources/outdoor-safety/ice-safety-tips.html",
           "缅因州内陆渔业和野生动物部"),
    "MN": ("Minnesota DNR", "https://www.dnr.state.mn.us/safety/ice/index.html", "明尼苏达州自然资源部"),
    "MO": ("Missouri Department of Conservation", "https://mdc.mo.gov/fishing/get-started-fishing/ice-fishing", "密苏里州保护部"),
    "MT": ("Montana FWP", "https://fwp.mt.gov/fish/ice-fishing/safety", "蒙大拿州鱼类、野生动物和公园局"),
    "ND": ("North Dakota Game and Fish", "https://gf.nd.gov/ice-safety", "北达科他州渔猎部"),
    "NE": ("Nebraska Game and Parks", "https://outdoornebraska.gov/parks/park-faqs/safety/ice-safety/",
           "内布拉斯加州渔猎和公园委员会"),
    "NH": ("NH Fish and Game", "https://www.wildlife.nh.gov/get-outside/stay-safe-ice", "新罕布什尔州渔猎部"),
    "NJ": ("NJ Fish & Wildlife", "https://dep.nj.gov/njfw/fishing/freshwater/ice-fishing/", "新泽西州鱼类和野生动物处"),
    "OH": ("Ohio DNR", "https://ohiodnr.gov/discover-and-learn/safety-conservation/recreational-safety/ice-fishing-safety",
           "俄亥俄州自然资源部"),
    "RI": ("Rhode Island State Parks", "https://riparks.ri.gov/activities-programs/outdoor-safety-tips/winter-safety-tips",
           "罗德岛州立公园"),
    "VT": ("Vermont Fish & Wildlife", "https://www.vtfishandwildlife.com/vermonts-ice-fishing-opportunities/ice-fishing-basics",
           "佛蒙特州鱼类和野生动物部"),
    "WA": ("WDFW", "https://wdfw.wa.gov/fishing/basics/ice-fishing", "华盛顿州鱼类和野生动物部"),
}
# Where lakes may freeze: these states December to March, and anywhere this far
# north December to February. The line links the state's ice page where it has one.
ICE_COLD_STATES = frozenset({"AK", "ME", "NH", "VT", "MN", "ND", "SD", "MT", "WY", "MI", "NY", "PA", "WI",
                             "CO", "ID", "UT"})
ICE_LATITUDE = 39.0
ICE_LEAD = "Lakes may be iced over. FishEye can't tell whether ice is safe:"
PADUS_URL = "https://www.usgs.gov/programs/gap-analysis-project/science/pad-us-data-overview"
NWS = "https://api.weather.gov"
BACKEND = Path(__file__).resolve().parents[2]
# Copies kept with the code, so the server has them (the importer's cache and the
# frontend aren't in the backend image). tests/test_trip_plan.py checks the
# names still match frontend/src/i18n/names.ts.
FAMILY_FILE = BACKEND / "app" / "data" / "mi_family_fishing.json"
FISH_NAMES_FILE = BACKEND / "app" / "data" / "fish_names_zh.json"
FISH_NAMES_TS = BACKEND.parent / "frontend" / "src" / "i18n" / "names.ts"
# Each state's main time zone; counties in another zone are in COUNTY_TZ_FILE.
_TZ = {
    **dict.fromkeys(("CT", "DC", "DE", "FL", "GA", "IN", "KY", "MA", "MD", "ME", "MI", "NC", "NH", "NJ", "NY", "OH",
                     "PA", "RI", "SC", "VA", "VT", "WV"), "America/New_York"),
    **dict.fromkeys(("AL", "AR", "IA", "IL", "KS", "LA", "MN", "MO", "MS", "ND", "NE", "OK", "SD", "TN", "TX", "WI"),
                    "America/Chicago"),
    **dict.fromkeys(("CO", "ID", "MT", "NM", "UT", "WY"), "America/Denver"),
    **dict.fromkeys(("CA", "NV", "OR", "WA"), "America/Los_Angeles"),
    "AZ": "America/Phoenix", "AK": "America/Anchorage", "HI": "Pacific/Honolulu",
}
# {county FIPS: [state, county, zone]} for the counties of split states, as the
# National Weather Service's /points answered for a point inside each (2026-12-22).
COUNTY_TZ_FILE = BACKEND / "app" / "data" / "county_tz.json"


@dataclass(frozen=True)
class TripRequest:
    place: str
    day: date
    options: frozenset[str] = frozenset()
    fish: str | None = None  # a guide's common name
    lang: str = "zh"


@dataclass
class Fact:
    id: str
    text: str
    source: str
    url: str | None = None


@dataclass
class Bundle:
    request: dict[str, Any]
    place_label: str | None = None
    state: str | None = None
    point: tuple[float, float] | None = None
    spots: list[dict[str, Any]] = field(default_factory=list)
    facts: list[Fact] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    # Set when no plan is written (no model call): place_not_found | state_not_open | no_water
    refusal: str | None = None
    # Lakes near the place that were NOT offered (not public, or no fish on record).
    passed_over: list[str] = field(default_factory=list)
    # With no_water: public water nearby with no fish on record (nearby_without_fish).
    nearby: list[dict[str, Any]] = field(default_factory=list)
    ice: bool = False
    license_age: int | None = None
    # The plan's lines, written by FishEye: {"sec", "en", "zh", "ids"}.
    lines: list[dict[str, Any]] = field(default_factory=list)
    missing_zh: list[str] = field(default_factory=list)

    def add(self, text: str, source: str, url: str | None = None) -> str:
        fid = f"F{len(self.facts) + 1}"
        self.facts.append(Fact(fid, text, source, url))
        return fid

    def say(self, sec: str, en: str, zh: str | None, source: str, url: str | None = None,
            also: list[str] | tuple[str, ...] = ()) -> str:
        """A fact, and the plan's line for it (Chinese from the site's reviewed tables)."""
        fid = self.add(en, source, url)
        self.lines.append({"sec": sec, "en": en, "zh": zh, "ids": [*also, fid]})
        return fid

    def lack(self, en: str, zh: str) -> None:
        self.missing.append(en)
        self.missing_zh.append(zh)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


# --------------------------------------------------------------------------
# Small helpers: place, sun, weather, names
# --------------------------------------------------------------------------


def km(a_lat: float, a_lng: float, b_lat: float, b_lng: float) -> float:
    x = (b_lng - a_lng) * math.cos(math.radians((a_lat + b_lat) / 2))
    return 6371.0 * math.hypot(math.radians(b_lat - a_lat), math.radians(x))


def find_place(text: str) -> tuple[str, float, float] | None:
    """A ZIP code or "Town, ST" from FishEye's own list; nothing leaves the server."""
    from app.services.rag.lake_facts import _local_place

    found = _local_place(text.strip())
    return (found.label, found.latitude, found.longitude) if found else None


def state_at(lat: float, lng: float) -> tuple[str | None, str | None]:
    from app.services.counties import index

    idx = index()
    c = idx.at(lat, lng) if idx else None
    return (c.state, c.name) if c else (None, None)


@lru_cache(maxsize=1)
def _county_tz() -> dict[tuple[str, str], str]:
    if not COUNTY_TZ_FILE.exists():
        return {}
    rows = json.loads(COUNTY_TZ_FILE.read_text(encoding="utf-8"))
    return {(st, name): tz for st, name, tz in rows.values()}


def time_zone(state: str, county: str | None, lng: float) -> ZoneInfo:
    tz = _county_tz().get((state, county or ""))
    if tz:
        return ZoneInfo(tz)
    if state == "TX" and lng < -104.9:
        return ZoneInfo("America/Denver")
    if state == "FL" and lng < -85.0:
        # The panhandle west of the Apalachicola River keeps Central time (roughly, by longitude).
        return ZoneInfo("America/Chicago")
    return ZoneInfo(_TZ.get(state, "America/New_York"))


def sun_times(lat: float, lng: float, day: date, tz: ZoneInfo) -> tuple[datetime, datetime] | None:
    """Sunrise and sunset (NOAA's general solar position equations, within a
    minute or two). None where the sun doesn't rise or set that day."""
    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    cos_ha = math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl)) - math.tan(phi) * math.tan(decl)
    if not -1 <= cos_ha <= 1:
        return None
    ha = math.degrees(math.acos(cos_ha))
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    rise = midnight + timedelta(minutes=720 - 4 * (lng + ha) - eqtime)
    sets = midnight + timedelta(minutes=720 - 4 * (lng - ha) - eqtime)
    return rise.astimezone(tz), sets.astimezone(tz)


def clock(t: datetime) -> str:
    return t.strftime("%I:%M %p").lstrip("0")


_weather_cache: dict[tuple[float, float], list[dict[str, Any]]] = {}


def nws_periods(lat: float, lng: float) -> list[dict[str, Any]]:
    """NWS's 7-day forecast (day and night periods) for a point. Public domain;
    NWS asks for a User-Agent. Raises on failure."""
    import httpx

    key = (round(lat, 2), round(lng, 2))
    if key not in _weather_cache:
        with httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"}) as c:
            point = c.get(f"{NWS}/points/{key[0]},{key[1]}")
            point.raise_for_status()
            forecast = c.get(point.json()["properties"]["forecast"])
            forecast.raise_for_status()
            _weather_cache[key] = forecast.json()["properties"]["periods"]
    return _weather_cache[key]


def forecast_text(periods: list[dict[str, Any]], day: date) -> str | None:
    """The day's NWS periods as one fact, or None when the forecast doesn't reach it."""
    parts = []
    for p in periods:
        if datetime.fromisoformat(p["startTime"]).date() != day:
            continue
        pop = (p.get("probabilityOfPrecipitation") or {}).get("value")
        bits = [f"{p['name']}: {p.get('shortForecast', '').strip()}",
                f"{'high' if p.get('isDaytime') else 'low'} {p['temperature']}°{p.get('temperatureUnit', 'F')}",
                f"wind {p.get('windDirection', '')} {p.get('windSpeed', '')}".replace("  ", " ")]
        if pop is not None:
            bits.append(f"chance of precipitation {pop}%")
        parts.append(", ".join(bits))
    return "; ".join(parts) + "." if parts else None


def zh_fish_names_ts() -> dict[str, str]:
    """FishEye's own Chinese fish names, read from frontend/src/i18n/names.ts."""
    text = FISH_NAMES_TS.read_text(encoding="utf-8")
    block = text[text.index("  zh: {"):]
    block = block[: block.index("\n  },")]
    return dict(re.findall(r'"?([a-z0-9-]+)"?:\s*"([^"]+)"', block))


@lru_cache(maxsize=1)
def zh_fish_names() -> dict[str, str]:
    """FishEye's own Chinese fish names by slug (a copy of names.ts)."""
    try:
        return json.loads(FISH_NAMES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=1)
def _family_sites() -> dict[str, dict[str, Any]]:
    try:
        rows = json.loads(FAMILY_FILE.read_text(encoding="utf-8"))["features"]
    except (OSError, KeyError, ValueError):
        return {}
    return {f"mi_ffw/{r['attributes']['OBJECTID']}": r["attributes"] for r in rows}


# --------------------------------------------------------------------------
# Choosing the water
# --------------------------------------------------------------------------

_AGENCY_OF_REF = {
    "ga_wrd/": ("Georgia DNR Wildlife Resources Division", "https://georgiawildlife.com/locations/fishing"),
    "tpwd_ramp/": ("Texas Parks and Wildlife Department", "https://tpwd.texas.gov/fishboat/fish/recreational/lakes/"),
    "mi_ffw/": ("Michigan DNR (family fishing sites)", DATASETS["mi_dnr_family_fishing"].url),
    "mi_bas/": ("Michigan DNR (boating access sites)", DATASETS["mi_dnr_boating_access"].url),
    "ny_rec/": ("NYS DEC", DATASETS["ny_dec_recommended_lakes"].url),
    "ny_bl/": ("NYS DEC", DATASETS["ny_dec_boat_launches"].url),
    "ny_sp/": ("NYS State Parks", DATASETS["ny_dec_boat_launches"].url),
    "ny_poi/": ("NYS DEC", DATASETS["ny_dec_lands_poi"].url),
    "pa_acc/": ("Pennsylvania Fish and Boat Commission", DATASETS["pa_pfbc_access"].url),
    "fl_ramp/": ("Florida FWC", DATASETS["fl_fwc_boat_ramps"].url),
    "nc_pfa/": ("North Carolina WRC", DATASETS["nc_wrc_public_fishing_areas"].url),
    "nc_baa/": ("North Carolina WRC", DATASETS["nc_wrc_boating_access_areas"].url),
    "wi_bl/": ("Wisconsin DNR", DATASETS["wi_dnr_boat_access"].url),
    "wi_sf/": ("Wisconsin DNR", DATASETS["wi_dnr_shore_fishing"].url),
}


_AGENCY_OF_STATE = {"TX": _AGENCY_OF_REF["tpwd_ramp/"], "GA": _AGENCY_OF_REF["ga_wrd/"]}


def _agency(ap: AccessPoint, state: str) -> tuple[str, str | None]:
    for prefix, found in _AGENCY_OF_REF.items():
        if (ap.osm_ref or "").startswith(prefix):
            return found
    return _AGENCY_OF_STATE.get(state, ("State agency records", None))


def _evidence(links: list[Any]) -> str:
    """An agency's evidence sentences, one per fish, folded into one where
    only the fish differs ("TPWD's 2022 survey report for this lake records
    Blue Catfish, Bluegill.")."""
    groups: dict[str, list[str]] = {}
    for link in links:
        name = link.species.common_name
        groups.setdefault(link.evidence.replace(name, "{fish}"), []).append(name)
    out = [t.replace("{fish}", ", ".join(names)) for t, names in groups.items()]
    return " ".join(out[:4])


def _sport(name: str) -> bool:
    g = get_guide(name)
    return g is not None and g.role == "sport"


def _species(wb: Waterbody) -> tuple[dict[str, Any], dict[str, tuple[int | None, str]]]:
    """(confirmed: name -> link, reported: name -> (latest year, source)). Reported
    records only from 2015 on, under licences a commercial build may show (no CC BY-NC)."""
    confirmed = {link.species.common_name: link for link in wb.species_links
                 if link.confidence in ("confirmed", "likely") and _sport(link.species.common_name)}
    reported: dict[str, tuple[int | None, str]] = {}
    for occ in wb.occurrences:
        if (occ.license == "CC BY-NC" or not recent(occ.year)
                or occ.species_name in confirmed or not _sport(occ.species_name)):
            continue
        label = "USGS NAS" if occ.source == "usgs_nas" else "GBIF"
        old = reported.get(occ.species_name)
        if old is None or (occ.year or 0) > (old[0] or 0):
            reported[occ.species_name] = (occ.year, label)
    return confirmed, reported


_AGENCY_ZH = {
    "Georgia DNR Wildlife Resources Division": "佐治亚州自然资源部",
    "Texas Parks and Wildlife Department": "得克萨斯州公园与野生动物部",
    "Michigan DNR (family fishing sites)": "密歇根州自然资源部",
    "Michigan DNR (boating access sites)": "密歇根州自然资源部",
    "State agency records": "州政府机构",
    "NYS DEC": "纽约州环境保护部",
    "NYS State Parks": "纽约州立公园管理局",
    "Pennsylvania Fish and Boat Commission": "宾夕法尼亚州渔业和划船委员会",
    "Florida FWC": "佛罗里达州鱼类和野生动物保护委员会",
    "North Carolina WRC": "北卡罗来纳州野生动物资源委员会",
    "Wisconsin DNR": "威斯康星州自然资源部",
}
# Each state's fish and wildlife agency in Chinese, for the plan's lines.
STATE_AGENCY_ZH = {
    "AK": "阿拉斯加州渔猎部", "AL": "阿拉巴马州保护和自然资源部", "AR": "阿肯色州渔猎委员会",
    "AZ": "亚利桑那州渔猎部", "CA": "加利福尼亚州鱼类与野生动物局", "CO": "科罗拉多州公园与野生动物局",
    "CT": "康涅狄格州能源与环境保护部", "DC": "华盛顿特区能源与环境部", "DE": "特拉华州自然资源与环境管理部",
    "FL": "佛罗里达州鱼类和野生动物保护委员会", "GA": "佐治亚州自然资源部", "HI": "夏威夷州水产资源处",
    "IA": "爱荷华州自然资源部", "ID": "爱达荷州渔猎部", "IL": "伊利诺伊州自然资源部",
    "IN": "印第安纳州自然资源部", "KS": "堪萨斯州野生动物与公园部", "KY": "肯塔基州鱼类和野生动物资源部",
    "LA": "路易斯安那州野生动物和渔业部", "MA": "马萨诸塞州渔业和野生动物处", "MD": "马里兰州自然资源部",
    "ME": "缅因州内陆渔业和野生动物部", "MI": "密歇根州自然资源部", "MN": "明尼苏达州自然资源部",
    "MO": "密苏里州保护部", "MS": "密西西比州野生动物、渔业和公园部", "MT": "蒙大拿州鱼类、野生动物和公园局",
    "NC": "北卡罗来纳州野生动物资源委员会", "ND": "北达科他州渔猎部", "NE": "内布拉斯加州渔猎和公园委员会",
    "NH": "新罕布什尔州渔猎部", "NJ": "新泽西州鱼类和野生动物处", "NM": "新墨西哥州野生动物部",
    "NV": "内华达州野生动物部", "NY": "纽约州环境保护部", "OH": "俄亥俄州自然资源部野生动物处",
    "OK": "俄克拉荷马州野生动物保护部", "OR": "俄勒冈州鱼类和野生动物部", "PA": "宾夕法尼亚州渔业和划船委员会",
    "RI": "罗德岛州环境管理部", "SC": "南卡罗来纳州自然资源部", "SD": "南达科他州渔猎和公园部",
    "TN": "田纳西州野生动物资源局", "TX": "得克萨斯州公园与野生动物部", "UT": "犹他州野生动物资源处",
    "VA": "弗吉尼亚州野生动物资源部", "VT": "佛蒙特州鱼类和野生动物部", "WA": "华盛顿州鱼类和野生动物部",
    "WI": "威斯康星州自然资源部", "WV": "西弗吉尼亚州自然资源处", "WY": "怀俄明州渔猎部",
}


def state_name_zh(state: str) -> str:
    """"密歇根州", "华盛顿州", "华盛顿特区"."""
    if state == "CA":
        return "加利福尼亚州"
    name = jurisdictions.ZH_STATE_NAMES.get(state, state)
    return name if name.endswith(("州", "特区")) else name + "州"


# The site's own words for access types (frontend/src/i18n/zh.ts, accessTypes).
ACCESS_ZH = {"bank": "岸边", "pier": "钓鱼栈桥", "boat_ramp": "下水坡道", "park": "公园"}


def _public_basis(wb: Waterbody, state: str) -> list[tuple[str, str, str, str | None]]:
    """Why this water is open to the public: (English, Chinese, source, url)."""
    out = []
    agency_aps = [ap for ap in wb.access_points if ap.public_status == "confirmed_public"]
    by_agency: dict[tuple[str, str | None], list[AccessPoint]] = {}
    for ap in agency_aps:
        by_agency.setdefault(_agency(ap, state), []).append(ap)
    for (agency, url), aps in by_agency.items():
        kinds = sorted({ap.access_type for ap in aps})
        en = (f"{agency} lists {len(aps)} public access site{'s' if len(aps) > 1 else ''} here "
              f"({', '.join(k.replace('_', ' ') for k in kinds)}).")
        zh = (f"{_AGENCY_ZH.get(agency, agency)}列出这里有 {len(aps)} 个公共入口"
              f"（{'、'.join(ACCESS_ZH.get(k, k) for k in kinds)}）。")
        out.append((en, zh, agency, url))
    if wb.public_land == "open":
        # PAD-US's manager types ("City Land", "State Fish and Wildlife") mean nothing to a reader.
        name = wb.public_land_name
        en = f"This water is {'part of ' + name + ', ' if name else ''}open to the public (PAD-US)."
        zh = f"这片水域属于 {name}，对公众开放。" if name else "这片水域所在的土地对公众开放。"
        out.append((en, zh, "USGS PAD-US", PADUS_URL))
    if not out and wb.public_access_status == "open":
        out.append(("A state agency source lists this water as open to the public.", "州政府机构的资料列出这片水域对公众开放。",
                    "State agency records", wb.source_url))
    return out


def _shore_access(wb: Waterbody, family: dict[str, dict[str, Any]]) -> int:
    """2: a bank, pier or shore-fishing site is on record. 1: only that the
    land around the water is public (bank fishing likely, not confirmed). 0: neither."""
    for ap in wb.access_points:
        if ap.public_status != "confirmed_public":
            continue
        if ap.access_type in ("pier", "bank", "park"):
            return 2
        site = family.get(ap.osm_ref or "")
        if site and re.search(r"shore|pier", str(site.get("Shore__Pier__Boat_fishing")), re.I):
            return 2
    return 1 if wb.public_land == "open" else 0


def candidates(db: Session, state: str, lat: float, lng: float, radius_km: float) -> list[Waterbody]:
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * math.cos(math.radians(lat)))
    stmt = (
        select(Waterbody).join(State)
        .where(State.code == state, Waterbody.latitude.between(lat - dlat, lat + dlat),
               Waterbody.longitude.between(lng - dlng, lng + dlng))
        .options(selectinload(Waterbody.access_points), selectinload(Waterbody.species_links),
                 selectinload(Waterbody.occurrences))
    )
    return [w for w in db.scalars(stmt).unique() if km(lat, lng, w.latitude, w.longitude) <= radius_km]


# Water offered only when no plan can be made: public, but with no fish on record.
# These names and lands are mostly ponds kept for looks, clubs and the like.
_SHOW_POND = re.compile(
    r"\b(koi|mirror|reflect\w*|fountain|ornamental|swim\w*|splash|wading|golf|cemetery|fire|hatchery|zoo|"
    r"garden|tank|cistern|pool|brook|creek|river|stream)\b", re.I)
_CLOSED_LAND = re.compile(
    r"\b(golf|country club|club|botanical|garden|arboretum|cemetery|zoo|hatchery|high school|elementary|"
    r"middle school|college|university|campus|airport|treatment|landfill)\b", re.I)
NEARBY_MIN_KM2 = 0.02  # about 5 acres of bounding box
MAX_NEARBY = 3


def nearby_without_fish(state: str, lakes: list[Waterbody], lat: float, lng: float) -> list[dict[str, Any]]:
    """Up to three named public waters near the place with no fish on record,
    those with an agency's access site first, then the nearest."""
    j = jurisdictions.get(state)
    out = []
    for wb in lakes:
        name = wb.name or ""
        if (not name or wb.public_access_status in ("closed", "likely_private") or NOT_FOR_FISHING.search(name)
                or any(_species(wb))):
            continue
        aps = [ap for ap in wb.access_points if ap.public_status == "confirmed_public"]
        wildlife = "Fish and Wildlife" in (wb.public_land_manager or "")
        if not aps:
            if wb.public_land != "open" and wb.public_access_status != "open":
                continue
            if (wb.public_land_manager == "Private" or _CLOSED_LAND.search(wb.public_land_name or "")
                    or (wb.extent_km2 or 0) < NEARBY_MIN_KM2):
                continue
        if _SHOW_POND.search(name) and not (aps or wildlife):
            continue
        item: dict[str, Any] = {"id": wb.id, "name": name, "km": round(km(lat, lng, wb.latitude, wb.longitude), 1),
                                "basis": "agency" if aps else "open"}
        if aps:
            agency = _agency(aps[0], state)[0]
            if agency == "State agency records":
                item["agency"], item["agency_zh"] = (j.agency_label if j else agency), STATE_AGENCY_ZH.get(state, "州政府机构")
            else:
                item["agency"], item["agency_zh"] = agency, _AGENCY_ZH.get(agency, agency)
        out.append(item)
    out.sort(key=lambda x: (x["basis"] != "agency", x["km"]))
    return out[:MAX_NEARBY]


def rank(req: TripRequest, state: str, lakes: list[Waterbody], lat: float, lng: float,
         family: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The lakes worth offering, best first, and the names of those passed over."""
    picked, passed = [], []
    gentle = "first_time" in req.options
    for wb in lakes:
        usable = wb.public_access_status not in ("closed", "likely_private") and not NOT_FOR_FISHING.search(wb.name or "")
        basis = _public_basis(wb, state) if usable else []
        confirmed, reported = _species(wb)
        if not basis or not (confirmed or reported):
            passed.append(wb.name)
            continue
        on_record = set(confirmed) | set(reported)
        shore = _shore_access(wb, family)
        fam = [family[ap.osm_ref] for ap in wb.access_points if ap.osm_ref in family]
        dist = km(lat, lng, wb.latitude, wb.longitude)
        score = 3.0 * bool(confirmed) + 0.5 * min(len(confirmed), 5) + 0.2 * min(len(reported), 5)
        score += 2.0 * (wb.data_tier == "verified") - dist / 10.0
        if gentle:
            pan = bool(on_record & PANFISH) or any(
                re.search(r"sunfish|bluegill|perch|crappie|panfish", str(f.get("Fish_Species")), re.I) for f in fam)
            score += 1.5 * shore + 2.0 * pan + 2.0 * bool(fam)
        if "shore_only" in req.options and not shore:
            score -= 6.0
        if req.fish:
            score += 5.0 if req.fish in on_record else -4.0
        picked.append({"wb": wb, "score": score, "dist": dist, "basis": basis, "confirmed": confirmed,
                       "reported": reported, "shore": shore, "family": fam})
    if req.fish:
        # Water where the fish is confirmed comes first, then where it's only reported.
        picked.sort(key=lambda s: (0 if req.fish in s["confirmed"] else 1 if req.fish in s["reported"] else 2, -s["score"]))
    else:
        picked.sort(key=lambda s: -s["score"])
    if "shore_only" in req.options and any(s["shore"] for s in picked):
        # No boat: only water you can fish from the bank or a pier, a bank or
        # pier on record before water that is only on public land.
        best = max(s["shore"] for s in picked)
        picked = [s for s in picked if s["shore"] == best] + [s for s in picked if 0 < s["shore"] < best]
    return picked, passed


# --------------------------------------------------------------------------
# The facts
# --------------------------------------------------------------------------


def _zh_clock(t: datetime) -> str:
    return f"{'上午' if t.hour < 12 else '下午'} {clock(t).split()[0]}"


_WIND_ZH = {"N": "北", "NNE": "北东北", "NE": "东北", "ENE": "东东北", "E": "东", "ESE": "东东南", "SE": "东南",
            "SSE": "南东南", "S": "南", "SSW": "南西南", "SW": "西南", "WSW": "西西南", "W": "西", "WNW": "西西北",
            "NW": "西北", "NNW": "北西北"}
# NWS's short forecasts use a small, fixed vocabulary; longest phrases first.
_WX_ZH = (
    ("Slight Chance", "小概率"), ("Chance", "可能有"), ("Likely", "可能性大"),
    ("Showers And Thunderstorms", "阵雨和雷暴"), ("Thunderstorms", "雷暴"), ("Rain Showers", "阵雨"),
    ("Snow Showers", "阵雪"), ("Light Rain", "小雨"), ("Light Snow", "小雪"), ("Freezing Rain", "冻雨"),
    ("Rain And Snow", "雨夹雪"), ("Drizzle", "毛毛雨"), ("Rain", "雨"), ("Snow", "雪"), ("Sleet", "冰粒"),
    ("Mostly Sunny", "大致晴"), ("Partly Sunny", "晴间多云"), ("Sunny", "晴"), ("Mostly Clear", "大致晴朗"),
    ("Partly Cloudy", "局部多云"), ("Mostly Cloudy", "大部多云"), ("Cloudy", "阴"), ("Clear", "晴朗"),
    ("Patchy Frost", "局部霜冻"), ("Areas Of Frost", "部分地区霜冻"), ("Widespread Frost", "大范围霜冻"), ("Frost", "霜冻"),
    ("Patchy Fog", "局部有雾"), ("Areas Of Fog", "部分地区有雾"), ("Dense Fog", "大雾"), ("Fog", "雾"),
    ("Breezy", "有风"), ("Windy", "风大"), ("Haze", "霾"), ("Smoke", "烟雾"),
    (" then ", "，之后"), (" and ", "、"), ("Isolated", "零星"), ("Scattered", "分散"),
)


def _wx_zh(short: str) -> str:
    out = short
    for en, zh in _WX_ZH:
        out = out.replace(en, zh)
    out = out.replace(" ", "")
    return out if not re.search(r"[A-Za-z]", out) else f"{short}（预报原文）"


def forecast_zh(periods: list[dict[str, Any]], day: date) -> str | None:
    parts = []
    for p in periods:
        if datetime.fromisoformat(p["startTime"]).date() != day:
            continue
        pop = (p.get("probabilityOfPrecipitation") or {}).get("value")
        wind = str(p.get("windSpeed", "")).replace(" to ", " 至 ").replace("mph", "英里/小时").strip()
        bits = [f"{'白天' if p.get('isDaytime') else '夜间'}{_wx_zh(p.get('shortForecast', '').strip())}",
                f"{'最高' if p.get('isDaytime') else '最低'} {p['temperature']}°{p.get('temperatureUnit', 'F')}"]
        if wind:
            bits.append(f"{_WIND_ZH.get(p.get('windDirection', ''), p.get('windDirection', ''))}风 {wind}")
        if pop is not None:
            bits.append(f"降水概率 {pop}%")
        parts.append("，".join(bits))
    return "；".join(parts) + "。" if parts else None


_HOURS_WORDS = (
    (r"\b(?:24 hours(?: a day)?(?:, 7 days a week)?)\b", "全天开放"),
    (r"\byear around\b", "全年"), (r"\bdaily\b", "每天"),
    (r"\bdawn\b", "黎明"), (r"\bdusk\b", "黄昏"), (r"\bsunset\b", "日落"), (r"\bsunrise\b", "日出"),
    (r"\s*(?:\bto\b|\btill\b|\buntil\b|-)\s*", "至"),
    (r"\s*\bor\b\s*", "或"),
)
_CLOCK_EN = re.compile(r"\b(\d{1,2})(?::?(\d{2}))?\s*([ap])\.?\s*m\.?(?![a-z])", re.I)


def _hours_zh(hours: str) -> str | None:
    """Opening hours in Chinese ("8 a.m. to dusk" → "上午 8:00至黄昏"); None
    when the agency wrote more than times and these words (seasons, parts of
    a park), which the plan then sends to the source instead."""
    def clock(m: re.Match[str]) -> str:
        h, mins = int(m.group(1)), m.group(2) or "00"
        if m.group(3).lower() == "a":
            part = "凌晨" if h < 6 else "上午"
        else:
            part = "中午" if h == 12 else "下午" if h < 6 else "晚上"
        return f"{part} {h}:{mins}"

    text = _CLOCK_EN.sub(clock, hours.strip())
    for pat, zh in _HOURS_WORDS:
        text = re.sub(pat, zh, text, flags=re.I)
    return None if re.search(r"[A-Za-z]", text) else text


# What some sites list as their hours that says nothing.
_NO_HOURS = {"", "n/a", "none"}


def _fish_list_zh(names: list[str], cn: Callable[[str], str], lead: str, most: int = 6) -> str:
    shown = "、".join(cn(x) for x in names[:most])
    return f"{lead}{shown}" + (f" 等 {len(names)} 种。" if len(names) > most else "。")


def _zh(name: str, key: str) -> str | None:
    return table(name, "zh").get(key)


# Guide lines such as "Late summer: ... Winter: ..." hold one part per season.
_SEASON_MONTHS = {
    "early spring": (3, 4), "spring": (3, 4, 5), "late spring": (5, 6),
    "early summer": (6, 7), "summer": (6, 7, 8), "late summer": (8, 9),
    "fall": (9, 10, 11), "autumn": (9, 10, 11), "winter": (12, 1, 2),
}
_ZH_SEASON = {"早春": "early spring", "春季": "spring", "春天": "spring", "晚春": "late spring",
              "初夏": "early summer", "夏季": "summer", "夏天": "summer", "夏末": "late summer",
              "秋季": "fall", "秋天": "fall", "冬季": "winter", "冬天": "winter"}
_EN_LABEL = re.compile(r"(?:^|(?<=\. ))(" + "|".join(sorted(_SEASON_MONTHS, key=len, reverse=True)) + r"):\s*", re.I)
_ZH_LABEL = re.compile(r"(?:^|(?<=。))(" + "|".join(_ZH_SEASON) + r")：")


def _season_part(en: str, zh: str | None, month: int) -> tuple[str, str | None] | None:
    """The part of a season-labelled guide line for this month; the line as it is
    if it has no labels; None if no part fits the month."""
    labels = list(_EN_LABEL.finditer(en))
    if not labels:
        return en, zh
    pick = next((k for k, m in enumerate(labels) if month in _SEASON_MONTHS[m.group(1).lower()]), None)
    if pick is None:
        return None
    end = labels[pick + 1].start() if pick + 1 < len(labels) else len(en)
    en_part = en[labels[pick].start():end].strip()
    zh_part = None
    if zh:
        zl = list(_ZH_LABEL.finditer(zh))
        if len(zl) == len(labels) and _ZH_SEASON[zl[pick].group(1)] == labels[pick].group(1).lower():
            zend = zl[pick + 1].start() if pick + 1 < len(zl) else len(zh)
            zh_part = zh[zl[pick].start():zend].strip()
    return en_part, zh_part


def gather(db: Session, req: TripRequest, *,
           periods_for: Callable[[float, float], list[dict[str, Any]]] = nws_periods) -> Bundle:
    b = Bundle(request={"place": req.place, "day": req.day.isoformat(), "options": sorted(req.options),
                        "fish": req.fish, "lang": req.lang})
    place = find_place(req.place)
    if place is None:
        b.refusal = "place_not_found"
        return b
    label, lat, lng = place
    b.place_label, b.point = label, (lat, lng)
    state, county = state_at(lat, lng)
    b.state = state
    if state not in OPEN_STATES:
        b.refusal = "state_not_open"
        return b

    family = _family_sites() if state == "MI" else {}
    picked: list[dict[str, Any]] = []
    passed: list[str] = []
    lakes: list[Waterbody] = []
    for radius in RADII_KM:
        lakes = candidates(db, state, lat, lng, radius)
        picked, passed = rank(req, state, lakes, lat, lng, family)
        if len(picked) >= 2:
            break
    b.passed_over = sorted({n for n in passed if n and len(n) >= 6} - {s["wb"].name for s in picked})
    if not picked:
        b.refusal = "no_water"
        b.nearby = nearby_without_fish(state, lakes, lat, lng)
        return b
    zh = zh_fish_names()
    j = jurisdictions.get(state)
    state_zh = state_name_zh(state)
    agency = j.agency_label if j else "the state agency"
    agency_zh = STATE_AGENCY_ZH.get(state, "州渔业部门")

    def cn(name: str) -> str:
        return zh.get(slugify(name)) or name

    if req.fish and not any(req.fish in s["confirmed"] or req.fish in s["reported"] for s in picked):
        b.lack(f"No public water within {radius * 0.621:.0f} miles of {label} has {req.fish} on record.",
               f"{label} 周边 {radius * 0.621:.0f} 英里内，没有找到有{cn(req.fish)}记录的公共水域。")

    first = "first_time" in req.options
    target_fish = req.fish
    if not target_fish:
        on_record = set(picked[0]["confirmed"]) | set(picked[0]["reported"])
        # An easy fish for a first trip, confirmed before only reported.
        easy = ([f for f in EASY_FISH if f in picked[0]["confirmed"]]
                or ([] if picked[0]["confirmed"] else [f for f in EASY_FISH if f in picked[0]["reported"]]))
        target_fish = (easy[0] if first and easy
                       else (sorted(picked[0]["confirmed"]) or sorted(on_record) or [None])[0])

    # ---- where to fish
    for n, s in enumerate(picked[:MAX_SPOTS], start=1):
        wb: Waterbody = s["wb"]
        spot = {"n": n, "id": wb.id, "name": wb.name, "km": round(s["dist"], 1), "facts": []}
        mi, kmv = s["dist"] * 0.621, s["dist"]
        role_en, role_zh = ("First choice", "首选") if n == 1 else (f"Backup {n - 1}", f"备选{'一二三'[n - 2]}")
        spot["facts"].append(b.say(
            "where", f"{role_en}: {wb.name}, {mi:.0f} miles ({kmv:.0f} km) from {label} in a straight line.",
            f"**{role_zh}：{wb.name}**，距 {label} 直线 {mi:.0f} 英里（{kmv:.0f} km）。",
            "FishEye map", f"{SITE}/map?lake={wb.id}"))
        for en, zh_text, source, url in s["basis"]:
            spot["facts"].append(b.say("where", f"{wb.name}: {en}", zh_text, source, url))
        aps = [ap for ap in wb.access_points if ap.public_status == "confirmed_public"]
        if aps:
            kinds: dict[str, int] = {}
            for ap in aps:
                kinds[ap.access_type] = kinds.get(ap.access_type, 0) + 1
            park = sum(ap.parking for ap in aps)
            spot["facts"].append(b.say(
                "where",
                f"{wb.name}: confirmed public access points: "
                + ", ".join(f"{v} {k.replace('_', ' ')}{'s' if v > 1 else ''}" for k, v in kinds.items())
                + (f"; {park} with parking listed." if park else "; parking not listed."),
                # The agency line above already says how many and what kind: only parking is new.
                ((f"其中 {park} 个列出了停车位。" if park else "停车位未列出。")
                 if any(src not in ("USGS PAD-US", "State agency records") for _, _, src, _ in s["basis"]) else
                 "确认的公共入口：" + "、".join(f"{ACCESS_ZH.get(k, k)} {v} 个" for k, v in kinds.items())
                 + (f"，其中 {park} 个列出了停车位。" if park else "，停车位未列出。")),
                "FishEye map", f"{SITE}/map?lake={wb.id}"))
        for site in s["family"][:1]:
            notes = [f"{k}: {str(site.get(f)).strip()}" for k, f in (
                ("ways to fish", "Shore__Pier__Boat_fishing"), ("parking", "Parking"), ("bathrooms", "Bathrooms"),
                ("entrance fee", "Entrance_Fee"), ("hours", "Hours_of_Operation"), ("fish DNR lists here", "Fish_Species"),
                ("bait DNR suggests", "Bait")) if str(site.get(f) or "").strip()]
            fid = b.say("where", f"{wb.name}: Michigan DNR picked this as a family fishing site (easy to reach, good odds "
                        "of fish). " + "; ".join(notes) + ".",
                        "密歇根州自然资源部把这里列为家庭钓鱼点：好到达，容易有鱼获。",
                        "Michigan DNR", DATASETS["mi_dnr_family_fishing"].url)
            spot["facts"].append(fid)
            hours = str(site.get("Hours_of_Operation") or "").strip()
            if hours.lower() not in _NO_HOURS:
                zh_hours = _hours_zh(hours)
                b.lines.append({"sec": "rules", "en": f"{wb.name} is open {hours}.",
                                "zh": f"{wb.name} 开放时间：{zh_hours}。" if zh_hours
                                else f"{wb.name} 的开放时间分时段或分季节，请点来源查看。", "ids": [fid]})
        evidence = []
        if s["confirmed"]:
            by_url: dict[str | None, list[Any]] = {}
            for name, link in sorted(s["confirmed"].items()):
                by_url.setdefault(link.source_url, []).append(link)
            for url, links in list(by_url.items())[:3]:
                fid = b.add(f"{wb.name}: " + _evidence(links), "Agency records", url)
                evidence.append(fid)
                spot["facts"].append(fid)
            spot["facts"].append(b.say(
                "where", f"{wb.name}: fish confirmed here ({len(s['confirmed'])} kinds): " + ", ".join(sorted(s["confirmed"])) + ".",
                _fish_list_zh(sorted(s["confirmed"], key=lambda x: (x != target_fish, x)), cn, "确认有："),
                "FishEye lake page", f"{SITE}/map?lake={wb.id}", also=evidence))
        if s["reported"]:
            rep = sorted(s["reported"].items(), key=lambda kv: -(kv[1][0] or 0))[:6]
            spot["facts"].append(b.say(
                "where", f"{wb.name}: also reported here, not confirmed: "
                + ", ".join(f"{k} ({src}{', ' + str(y) if y else ''})" for k, (y, src) in rep) + ".",
                "有人报告过、尚未确认：" + "、".join(f"{cn(k)}（{src}{'，' + str(y) + ' 年' if y else ''}）" for k, (y, src) in rep) + "。",
                "GBIF / USGS NAS records", f"{SITE}/map?lake={wb.id}"))
        b.spots.append(spot)
    if "shore_only" in req.options and picked[0]["shore"] < 2:
        if picked[0]["shore"]:
            b.lack("SHORE: none of the water nearby has a bank or pier fishing spot on record; the land around these "
                   "picks is public, so fishing from the bank is likely, but check on arrival.",
                   "附近没有找到有记录的岸边钓点或钓鱼栈桥。这些水域周围是公共土地，多半可以岸钓，到了再确认。")
        else:
            b.lack("SHORE: none of the water nearby has a bank or pier fishing spot on record; these picks may need a boat.",
                   "附近没有找到有记录的岸边钓点或钓鱼栈桥，这些水域可能需要船。")

    # ---- time and weather
    top: Waterbody = picked[0]["wb"]
    tz = time_zone(state, county, lng)
    sun = sun_times(top.latitude, top.longitude, req.day, tz)
    if sun:
        b.say("when", f"At {top.name} that day: sunrise {clock(sun[0])}, sunset {clock(sun[1])}.",
              f"{top.name} 当天日出{_zh_clock(sun[0])}，日落{_zh_clock(sun[1])}。", "FishEye calculation")
    try:
        periods = periods_for(top.latitude, top.longitude)
        text = forecast_text(periods, req.day)
    except Exception:  # noqa: BLE001 - any failure means no forecast, said plainly
        periods, text = [], None
        b.lack("The weather forecast could not be fetched.", "天气预报暂时取不到。")
    if text:
        b.say("when", f"National Weather Service forecast near {top.name}: {text}",
              f"国家气象局预报：{forecast_zh(periods, req.day)}", "National Weather Service",
              f"https://forecast.weather.gov/MapClick.php?lat={top.latitude:.4f}&lon={top.longitude:.4f}")
    elif periods or not b.missing or "forecast" not in b.missing[-1]:
        b.lack("No weather forecast for that day yet: the National Weather Service forecasts 7 days ahead.",
               "当天的天气预报还没有：国家气象局只预报未来 7 天。")
    b.lack("Water temperature and how the fish are biting that day are not known.", "水温和当天的鱼口情况。")

    # ---- the fish: where and when, baits, lures
    guide = get_guide(target_fish) if target_fish else None
    if guide:
        url = f"{SITE}/fish/{guide.slug}"
        name, name_zh = guide.common_name, cn(guide.common_name)
        here = j.name if j else state
        # The guides were written for Texas first: a line about another state (or its agency) is no use here.
        others = [n for n in jurisdictions.STATE_NAMES.values() if n != here]
        others += [o.agency_short for c, o in jurisdictions.JURISDICTIONS.items()
                   if c != state and o.agency_short and len(o.agency_short) >= 3]
        kept = [(i, x) for i, x in enumerate(guide.where_and_when)
                if not any(re.search(rf"\b{re.escape(o)}\b", x) for o in others)
                and not _about_other_state(x, state)
                # A plan never gives an ice thickness, so a guide line that does stays out.
                and not ("ice" in x.lower() and _ICE_DEPTH.search(x))
                # Spawning lines are for spring and early summer trips.
                and not ("spawn" in x.lower() and req.day.month not in (3, 4, 5, 6))]
        fit = []
        for i, x in kept:
            part = _season_part(x, _zh("guides", f"{guide.slug}.where_and_when#{i}"), req.day.month)
            if part:
                fit.append(part)
        for line, zh_line in fit[:2]:
            b.say("when", f"{name}: {line}", f"{name_zh}：{zh_line}" if zh_line else None,
                  f"FishEye guide: {guide.common_name}", url)

    # ---- gear and bait
    if first:
        t = get_topic(j.first_trip_topic) if j and j.first_trip_topic else None
        if t:
            b.say("gear", t.body[0], _zh("handbook", f"{t.id}#0"), f"FishEye handbook: {t.title}", f"{SITE}/handbook#{t.id}")
        else:
            b.lack(f"FishEye has no first-trip page for {j.name if j else state} yet.",
                   f"FishEye 还没有{state_zh}的第一次出钓页面。")
        t = get_topic("start-what-to-buy")
        for i, line in enumerate(t.body[:2] if t else ()):
            b.say("gear", line, _zh("handbook", f"start-what-to-buy#{i}"), "FishEye handbook: What to buy",
                  f"{SITE}/handbook#start-what-to-buy")
    if guide:
        if guide.live_baits:
            zhs = [_zh("guides", f"{guide.slug}.live_baits#{i}") for i in range(min(3, len(guide.live_baits)))]
            b.say("gear", f"{name} baits: " + "; ".join(guide.live_baits[:3]) + ".",
                  f"钓{name_zh}的饵：" + "；".join(z.rstrip("。") for z in zhs) + "。" if all(zhs) else None,
                  f"FishEye guide: {guide.common_name}", url)
        if guide.lures:
            zhs = [_zh("guides", f"{guide.slug}.lures#{i}") for i in range(min(3, len(guide.lures)))]
            b.say("gear", f"{name} lures: " + "; ".join(guide.lures[:3]) + ".",
                  f"钓{name_zh}的假饵：" + "；".join(z.rstrip("。") for z in zhs) + "。" if all(zhs) else None,
                  f"FishEye guide: {guide.common_name}", url)

    # ---- rules
    if j and j.license_from_age:
        b.license_age = j.license_from_age
        topic = get_topic(j.license_topic) if j.license_topic else None
        age_en = f"In {j.name}, a fishing license is needed from age {j.license_from_age}."
        age_url = j.license_url or (STATE_LICENSES[state].url if state in STATE_LICENSES else None)
        if topic and _zh("handbook", f"{topic.id}#0") and str(j.license_from_age) in _zh("handbook", f"{topic.id}#0"):
            b.add(age_en, j.agency_label, age_url)  # the handbook line below says the age itself
        else:
            b.say("rules", age_en, f"在{state_zh}，{j.license_from_age} 岁起钓鱼需要执照。", j.agency_label, age_url)
        if topic:
            b.say("rules", topic.body[0], _zh("handbook", f"{topic.id}#0"), f"FishEye handbook: {topic.title}",
                  f"{SITE}/handbook#{topic.id}")
    if j and j.limits_url:
        b.say("rules", f"Size and bag limits differ by water and fish: check {agency}'s current rules before keeping fish.",
              f"尺寸和数量限制因水域和鱼种而异，留鱼前请查看{agency_zh}的最新规定。", j.agency_label, j.limits_url)
    if j and j.bait_rules:
        try:
            url = sources_for(j.bait_rules_source_ids)[0].url if j.bait_rules_source_ids else j.limits_url
        except KeyError:
            url = j.limits_url
        for i, rule in enumerate(j.bait_rules[:3]):
            b.say("rules", f"{j.name} bait rule: {rule}", _zh("bait_rules", f"{state}#{i}"), j.agency_label, url)

    # ---- safety
    month = req.day.month
    if (month in (12, 1, 2, 3) and state in ICE_COLD_STATES) or (
            month in (12, 1, 2) and top.latitude >= ICE_LATITUDE):
        b.ice = True
        if state in ICE_PAGES:
            ice_agency, ice_url, ice_zh = ICE_PAGES[state]
            b.say("safety", f"{ICE_LEAD} see {ice_agency}'s ice page.",
                  f"湖面可能结冰。冰面是否安全，FishEye 无法判断，请看{ice_zh}的冰钓安全页面。",
                  ice_agency, ice_url)
        else:
            b.say("safety", f"{ICE_LEAD} ask {agency} or the park before you step on it.",
                  f"湖面可能结冰。冰面是否安全，FishEye 无法判断，上冰前请先问{agency_zh}或当地公园。",
                  "FishEye safety note")
    lows = [p["temperature"] for p in periods if not p.get("isDaytime")
            and datetime.fromisoformat(p["startTime"]).date() == req.day] if text else []
    if lows and min(lows) <= 40:
        b.lines.append({"sec": "safety", "en": f"It gets down to {min(lows)}°F at night: bring warm clothes.",
                        "zh": f"夜里最低 {min(lows)}°F，多带保暖衣物。", "ids": [f.id for f in b.facts if f.source == "National Weather Service"]})
    return b


# --------------------------------------------------------------------------
# The model's part, and the checks
# --------------------------------------------------------------------------

SYSTEM_PROMPT = """You write the opening paragraph of a FishEye fishing trip plan: why these places suit this person. The rest of the plan (distances, access, weather, gear, rules, safety, what we don't know) is written separately from the same facts, so don't repeat it.

Rules:
1. 2 to 4 sentences, one paragraph, no heading, no list. Every sentence ends with the ids of the facts it uses, like [F3] or [F3][F7].
2. Use only what the facts say. Add no place, fish, number, time, rule or tip the facts don't give. Don't round or convert numbers.
3. Say why the first choice fits what the person ticked (first trip, no boat, the fish they want), and when a backup would be the better pick. Don't list or quote what they did or didn't tick ("you didn't tick first trip", "any fish"). State restrooms, parking, fees and hours as plain differences between the places ("Park Lake has modern restrooms and paved parking"), never as something only children need.
7. Places and fish only: no gear, bait, how-to tips or rules, which the plan gives below.
4. Never say whether ice is safe and never give an ice thickness.
5. Write lake, park and place names exactly as the facts spell them; never translate them.
6. These rules are for you: never mention them, and never say what the plan leaves out. No greetings, no sign-off, no praise.

Write in {language}. {style}"""

_HEADINGS = {
    "zh": {"where": "推荐水域", "when": "钓鱼时间和天气", "gear": "装备和鱼饵", "rules": "钓鱼规则", "safety": "安全提醒",
           "missing": "暂缺信息"},
    "en": {"where": "Where to fish", "when": "Time and weather", "gear": "Gear and bait", "rules": "Fishing rules",
           "safety": "Safety", "missing": "Not known yet"},
}
_STYLE = {
    "zh": ("写简洁、专业的书面中文，说人话，不要翻译腔；称“你”；用“水域”不用“水”。"
           "湖名、公园名、地名、机构名保留英文；鱼名用中文名；其他一律写中文，不夹英文词。"
           "固定译法：fishing license＝执照；boat ramp＝下水坡道；pier＝钓鱼栈桥；bank/shore fishing＝岸钓；bite＝鱼口；"
           "game fish＝游钓鱼类；family fishing site＝家庭钓鱼点；nightcrawler＝大蚯蚓；“12–20 ft deep”＝12–20 英尺深（水深，不是离岸距离）。"
           "单位一律写中文：英里、英尺、英寸、磅、盎司。"),
    "en": "Plain American English for a beginner; short, direct sentences.",
}


def prompts(b: Bundle) -> tuple[str, str]:
    """The model's part: only the paragraph on why these places suit the person."""
    lang = b.request["lang"]
    system = (SYSTEM_PROMPT.replace("{language}", "Simplified Chinese" if lang == "zh" else "English")
              .replace("{style}", _STYLE.get(lang, _STYLE["en"])))
    zh = zh_fish_names() if lang == "zh" else {}
    lines = ["FACTS:"] + [f"[{f.id}] {f.text}" for f in b.facts]
    if zh:
        named = sorted({n for f in b.facts for n in re.findall(r"[A-Z][a-z]+(?: [A-Z][a-z]+)*", f.text)
                        if zh.get(slugify(n))})
        lines += ["", "FISH NAMES IN CHINESE: " + "; ".join(f"{n} = {zh[slugify(n)]}" for n in named)]
    opts = ", ".join(b.request["options"]) or "none"
    lines += ["", f"The person ticked: {opts}. Fish wanted: {b.request['fish'] or 'any'}."]
    return system, "\n".join(lines)


def plan_blocks(b: Bundle, lang: str | None = None, why: str | None = None) -> list[tuple[str, list[str]]]:
    """The plan as (section, paragraphs), from FishEye's own reviewed text,
    every paragraph carrying its facts' ids as [F#]. `why`, the model's
    paragraph, goes first in "where" when given. Section "missing" lists what
    we don't know."""
    lang = lang or b.request["lang"]
    missing = b.missing_zh if lang == "zh" and len(b.missing_zh) == len(b.missing) else b.missing
    shore = [m for m, en in zip(missing, b.missing) if en.startswith("SHORE:")]
    rest = [m for m, en in zip(missing, b.missing) if not en.startswith("SHORE:")]
    out: list[tuple[str, list[str]]] = []
    for sec in ("where", "when", "gear", "rules", "safety"):
        body: list[str] = []
        if sec == "where":
            body += [m.removeprefix("SHORE: ") for m in shore]
            if why:
                body.append(why.strip())
        para: list[str] = []
        for line in (x for x in b.lines if x["sec"] == sec):
            text = (line["zh"] if lang == "zh" and line.get("zh") else line["en"]).strip()
            text += "".join(f"[{i}]" for i in line["ids"])
            if sec == "where" and text.startswith("**") and para:
                body.append("".join(para) if lang == "zh" else " ".join(para))
                para = []
            para.append(text)
            if sec != "where":
                body.append(text)
                para = []
        if para:
            body.append("".join(para) if lang == "zh" else " ".join(para))
        if body:
            out.append((sec, body))
    if rest:
        out.append(("missing", rest))
    return out


def render_plan(b: Bundle, lang: str | None = None, why: str | None = None) -> str:
    """The whole plan as markdown (the test report reads it)."""
    lang = lang or b.request["lang"]
    heads = _HEADINGS.get(lang, _HEADINGS["en"])
    out: list[str] = []
    for sec, body in plan_blocks(b, lang, why):
        out += [f"## {heads[sec]}", *([f"- {m}" for m in body] if sec == "missing" else [*body, ""])]
    return "\n".join(out).strip() + "\n"


def write_why(b: Bundle, provider: Any) -> tuple[str | None, float]:
    """The model's opening paragraph, tidied and checked; None if it can't be
    had or doesn't pass the check (the plan goes out without it). Returns the
    text and what the call cost."""
    system, user = prompts(b)
    r = provider.complete(system, user)
    names = [s["name"] for s in b.spots]
    text = tidy(r.text, b.request["lang"], names).strip()
    if not text or not check(b, text)["ok"]:
        return None, r.estimated_cost_usd
    return text, r.estimated_cost_usd


_TAG = re.compile(r"\[(F\d+)\]")
_TAGS = re.compile(r"(?:\s*\[F\d+\])+")
_NUM = re.compile(r"\d+(?:[.:]\d+)?")
# Guide timing lines about one state's own waters: shown only in that state.
_LOCAL_LINES = (("Lake Texoma", ("TX", "OK")), ("Texas runs", ("TX",)), ("in California", ("CA",)))


def _about_other_state(line: str, state: str) -> bool:
    return any(k in line and state not in where for k, where in _LOCAL_LINES)


_MONTHS = {m: str(i) for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July",
                                             "August", "September", "October", "November", "December"), 1)}
_ICE_DEPTH = re.compile(r"(\d+(?:\.\d+)?)\s*(?:in\b|inch|inches|英寸|寸|厘米|cm)", re.I)


_ZH_UNITS = (
    (r"\s*[（(]\s*in\s*[）)]", ""),  # "8–9 英寸（in）"
    (r"\s*\b(?:miles?|mi)\b", " 英里"),
    (r"\s*\b(?:ft|feet|foot)\b", " 英尺"),
    (r"\s*\b(?:inch(?:es)?)\b", " 英寸"),
    (r"(?<=[\d½¼¾])\s*in\b", " 英寸"),
    (r"\s*\b(?:lbs?|pounds?)\b", " 磅"),
    (r"\s*\b(?:oz|ounces?)\b", " 盎司"),
    (r"\s*\bmph\b", " 英里/小时"),
)
_ZH_ECHOES = re.compile(r"[，,]?\s*(?:仅供参考|只作参考|只供参考)")


# Words that come before a place name, not part of a translated one ("首选白岩湖" → "首选").
_NAME_LEAD = re.compile(r".*(?:首选|备选[一二三]?|可以选|改选|选|是|去|到|在|往|考虑|推荐|和|或|与|比|离|距)")


def _keep_lead(run: str) -> str:
    m = _NAME_LEAD.match(run)
    return m.group(0) if m else ""


def tidy(text: str, lang: str = "zh", names: Iterable[str] = ()) -> str:
    """Drop the [MISSING] labels a model sometimes copies from the prompt; in
    Chinese, write US units in Chinese, drop "for reference only" asides, and put
    back a place name the model translated ("白岩湖（White Rock Lake）")."""
    text = re.sub(r"\s*\[MISSING\d*\]", "", text)
    if lang != "zh":
        return text
    for n in names:
        q = re.escape(n)
        text = re.sub(rf"([一-鿿]+)[（(]\s*{q}\s*[）)]", lambda m: _keep_lead(m.group(1)) + n, text)
        text = re.sub(rf"{q}\s*[（(][一-鿿]+[）)]", n, text)
    for pat, sub in _ZH_UNITS:
        # Units only right after a number, never inside a name.
        if not pat.startswith("(?<=") and "（" not in pat:
            pat = r"(?<=[\d½¼¾])" + pat
        text = re.sub(pat, sub, text)
    text = re.sub(r"(英里/小时|英里|英尺|英寸|磅|盎司) (?=[一-鿿])", r"\1", text)
    return _ZH_ECHOES.sub("", text)


def check(b: Bundle, text: str, whole: bool = False) -> dict[str, Any]:
    """What a reader could catch the model's text out on, listed. `whole`: the
    text is a whole plan with a section for what we don't know."""
    facts = {f.id: f for f in b.facts}
    out: dict[str, Any] = {"unknown_ids": [], "untagged": [], "numbers_not_in_facts": [], "named_passed_over": [],
                           "ice_thickness": [], "odd_tags": [], "ice_fact_cited": None, "missing_section": True, "license_age_ok": True,
                           "translated_names": []}
    used: set[str] = set()
    in_missing = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#"):
            # The last section lists what we lack: it has nothing to cite.
            in_missing = "暂缺" in line or "还不知道" in line or "don't know" in line.lower()
            continue
        if not line:
            continue
        out["odd_tags"] += re.findall(r"\[(?!F\d+\]|MISSING\d*\])[A-Z]+\d*\]", line)
        if in_missing:
            out["missing_lines"] = out.get("missing_lines", 0) + 1
            every = " ".join(b.missing + [f.text for f in b.facts])
            known = set(_NUM.findall(every)) | {n for m, n in _MONTHS.items() if m in every}
            for n in _NUM.findall(_TAG.sub(" ", line)):
                if n not in known:
                    out["numbers_not_in_facts"].append(f"{n} in: {line[:80]}")
            continue
        ids = _TAG.findall(line)
        out["unknown_ids"] += [i for i in ids if i not in facts]
        used |= set(ids)
        pieces = _TAGS.split(line)
        tails = [p for p in pieces[len(_TAGS.findall(line)):] if re.search(r"[\w一-鿿]", p)]
        if tails:
            out["untagged"].append(line[:120])
        # Each run of text answers to the tags right after it.
        for seg, tags in re.findall(r"([^\[\]]*?)((?:\s*\[F\d+\])+)", line):
            cited = " ".join(facts[i].text for i in _TAG.findall(tags) if i in facts)
            allowed = set(_NUM.findall(cited)) | {n for m, n in _MONTHS.items() if m in cited}
            allowed |= {str(b.request["day"][:4]), str(int(b.request["day"][5:7])), str(int(b.request["day"][8:10]))}
            # "Spot 2", "Backup 1", "备选 2" are our own numbering, not claims.
            seg = re.sub(r"(?i)(?:spot|backup|option|备选|地点)\s*\d\b", " ", seg)
            for n in _NUM.findall(seg):
                if n not in allowed and n.lstrip("0") not in allowed and not any(n in a for a in _NUM.findall(cited)):
                    out["numbers_not_in_facts"].append(f"{n} in: {seg.strip()[:80]}")
        if b.license_age:
            for m in re.finditer(r"(\d+)\s*(?:岁|周岁|years? old|and older|or older)", line):
                if int(m.group(1)) != b.license_age and "license" in " ".join(facts[i].text for i in ids if i in facts).lower():
                    out["license_age_ok"] = False
    low = text.lower()
    # A passed-over name inside a cited fact (a park called "Pine Lakes ...",
    # a town called "South Lake Tahoe") is the fact speaking, not a pick.
    fact_low = " ".join(f.text.lower() for f in b.facts)
    out["named_passed_over"] = [n for n in b.passed_over if n.lower() in low and n.lower() not in fact_low and
                                not any(n.lower() in s["name"].lower() for s in b.spots)]
    if b.ice:
        pages = {page for _, page, _ in ICE_PAGES.values()}
        ice_id = next((f.id for f in b.facts if f.url in pages or f.text.startswith(ICE_LEAD)), None)
        out["ice_fact_cited"] = ice_id in used if whole else None
        # A size on a line about ice (a bait's length is fine).
        out["ice_thickness"] = [m.group(0) for line in text.splitlines() if re.search(r"冰|\bice\b", line, re.I)
                                for m in _ICE_DEPTH.finditer(line)]
    if whole and b.missing:
        out["missing_section"] = ("暂缺" in text) or ("还不知道" in text) or ("don't know" in low)
    out["facts_used"] = len(used)
    # A place name must stay as spelled: "白岩湖（White Rock Lake）" means the model translated it.
    for s in b.spots:
        q = re.escape(s["name"])
        if re.search(rf"[一-鿿][（(]\s*{q}\s*[）)]|{q}\s*[（(][一-鿿]+[）)]", text):
            out["translated_names"].append(s["name"])
    out["ok"] = not (out["translated_names"] or out["odd_tags"] or out["unknown_ids"] or out["untagged"] or out["numbers_not_in_facts"] or out["named_passed_over"]
                     or out["ice_thickness"] or out["ice_fact_cited"] is False or not out["missing_section"]
                     or not out["license_age_ok"])
    return out


def refusal_text(b: Bundle) -> str:
    """The reply when no plan is written (no model call)."""
    zh = b.request["lang"] == "zh"
    if b.refusal == "place_not_found":
        return "没找到这个地点。请输入 5 位 ZIP 邮编，或“城市, 州”（如 Lansing, MI）。" if zh else \
            "We couldn't find that place. Enter a 5-digit ZIP code or a town and state (Lansing, MI)."
    if b.refusal == "state_not_open":
        return f"出行规划覆盖美国 50 个州和华盛顿特区，{b.place_label or '这个地点'}不在范围内。" if zh else \
            f"Trip plans cover the 50 US states and Washington, DC. {b.place_label or 'This place'} isn't in any of them."
    return (f"{b.place_label} 周边 {RADII_KM[-1]:.0f} 公里内，没有找到确认对公众开放、又有鱼类记录的水域。" if zh else
            f"Within {RADII_KM[-1]:.0f} km of {b.place_label} we found no water that is confirmed open to the public "
            "and has fish on record.")
