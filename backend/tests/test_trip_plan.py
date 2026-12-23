"""Trip planner prototype (app/services/trip_plan.py). Network-free: the
forecast is a stub, places come from FishEye's own list."""
from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from app.data_import import mi_dnr_import as mi
from app.data_import import osm_waterbody_import as osm
from app.services import trip_plan as tp
from tests.test_mi_dnr_import import _cache, _family
from tests.test_osm_import import _lake

DAY = date(2026, 12, 12)
# Around Lansing, MI (ZIP 48911 sits near 42.68, -84.57).
OSM = {"elements": [
    _lake(1, "Lake Lansing", 42.76, -84.40, half_deg=0.01),
    _lake(2, "Willow Creek Pond", 42.70, -84.55, half_deg=0.002),
]}


def _periods(lat, lng):
    return [
        {"name": "Saturday", "startTime": "2026-12-12T06:00:00-05:00", "isDaytime": True, "temperature": 31,
         "temperatureUnit": "F", "windSpeed": "10 mph", "windDirection": "W", "shortForecast": "Partly Sunny",
         "probabilityOfPrecipitation": {"value": 20}},
        {"name": "Sunday", "startTime": "2026-12-13T06:00:00-05:00", "isDaytime": True, "temperature": 35,
         "temperatureUnit": "F", "windSpeed": "5 mph", "windDirection": "S", "shortForecast": "Snow"},
    ]


def _setup(db):
    osm.run("MI", OSM, db)
    mi.run(db, OSM, _cache(family_fishing=[_family(1, "Lake Lansing", 42.7605, -84.4010)]))
    db.flush()


def test_sun_times_match_a_known_day():
    rise, sets = tp.sun_times(30.27, -97.74, date(2026, 6, 21), ZoneInfo("America/Chicago"))
    assert (rise.hour, sets.hour) == (6, 20)
    assert abs(rise.minute - 30) <= 4 and abs(sets.minute - 36) <= 4
    assert tp.sun_times(80.0, 0.0, date(2026, 12, 21), ZoneInfo("UTC")) is None  # polar night


def test_forecast_text_keeps_only_the_day_asked():
    text = tp.forecast_text(_periods(0, 0), DAY)
    assert text.startswith("Saturday: Partly Sunny, high 31°F, wind W 10 mph, chance of precipitation 20%")
    assert "Sunday" not in text
    assert tp.forecast_text(_periods(0, 0), date(2026, 12, 25)) is None


def test_a_place_we_dont_know_or_outside_the_states_gets_no_plan(db_session, monkeypatch):
    b = tp.gather(db_session, tp.TripRequest("qwertyuiop", DAY), periods_for=_periods)
    assert b.refusal == "place_not_found" and not b.facts
    monkeypatch.setattr(tp, "state_at", lambda lat, lng: (None, None))  # a point off the county map
    b = tp.gather(db_session, tp.TripRequest("Nashville, TN", DAY), periods_for=_periods)
    assert b.refusal == "state_not_open"
    assert "50 个州和华盛顿特区" in tp.refusal_text(b)


def test_every_state_is_open_with_its_time_zone_and_agency():
    from app.knowledge import jurisdictions

    assert set(tp.OPEN_STATES) == set(jurisdictions.STATE_NAMES) and len(tp.OPEN_STATES) == 51
    for state in tp.OPEN_STATES:
        assert state in tp._TZ and state in tp.STATE_AGENCY_ZH
    assert tp.state_name_zh("WA") == "华盛顿州" and tp.state_name_zh("DC") == "华盛顿特区"
    assert tp.state_name_zh("OH") == "俄亥俄州" and tp.state_name_zh("CA") == "加利福尼亚州"


def test_split_states_take_the_county_time_zone():
    assert str(tp.time_zone("IN", "Lake County", -87.4)) == "America/Chicago"
    assert str(tp.time_zone("IN", "Marion County", -86.1)) in ("America/Indiana/Indianapolis", "America/New_York")
    assert str(tp.time_zone("TN", "Knox County", -83.9)) == "America/New_York"
    assert str(tp.time_zone("TN", "Davidson County", -86.8)) == "America/Chicago"
    assert str(tp.time_zone("MI", "Gogebic County", -89.9)) in ("America/Menominee", "America/Chicago")
    assert str(tp.time_zone("AZ", None, -112.0)) == "America/Phoenix"


def test_towns_known_by_another_name_are_found():
    assert tp.find_place("Boise, ID")[0] == "Boise City, ID"
    assert tp.find_place("New Orleans, LA")[0] == "New Orleans, LA"
    assert tp.find_place("Little Rock, AR")[0] == "Little Rock, AR"
    assert tp.find_place("Saint Paul, MN")[0] == "St. Paul, MN"
    assert tp.find_place("Washington, DC")[0] == "Washington, DC"
    assert tp.find_place("near here, TX") is None


def test_only_public_water_with_fish_is_offered_and_ice_is_left_to_the_dnr(db_session):
    _setup(db_session)
    b = tp.gather(db_session, tp.TripRequest("48911", DAY, frozenset({"first_time"})), periods_for=_periods)
    assert b.refusal is None and b.state == "MI"
    assert [s["name"] for s in b.spots] == ["Lake Lansing"]
    assert "Willow Creek Pond" in b.passed_over  # not public, no fish on record
    texts = " ".join(f.text for f in b.facts)
    assert "family fishing site" in texts and "Bluegill" in texts
    assert "license is needed from age 17" in texts
    assert "high 31°F" in texts
    assert b.ice and any(f.url == tp.MI_ICE_PAGE for f in b.facts)
    assert b.license_age == 17
    system, user = tp.prompts(b)
    assert "opening paragraph" in system and "[F1]" in user and "Bluegill = 蓝鳃太阳鱼" in user
    plan = tp.render_plan(b, "zh")
    for head in ("## 推荐水域", "## 钓鱼时间和天气", "## 钓鱼规则", "## 安全提醒", "## 暂缺信息"):
        assert head in plan
    assert "**首选：Lake Lansing**" in plan and "冰面是否安全，FishEye 无法判断" in plan
    assert "17 岁" in plan and "水温和当天的鱼口情况" in plan
    assert tp.check(b, plan, whole=True)["ok"]


def test_check_catches_what_a_reader_would():
    b = tp.Bundle(request={"place": "48911", "day": "2026-12-12", "options": [], "fish": None, "lang": "zh"})
    b.add("First choice: Lake Lansing, 19 km from 48911.", "map")
    b.add("Lakes may be iced over. FishEye cannot tell whether ice is safe.", "Michigan DNR", tp.MI_ICE_PAGE)
    b.add("In Michigan, a fishing license is needed from age 17.", "MI DNR")
    b.spots = [{"name": "Lake Lansing"}]
    b.passed_over = ["Private Estates Pond"]
    b.ice, b.license_age = True, 17
    b.missing = ["Water temperature is not known."]
    good = ("## 推荐水域\n去 Lake Lansing，离你 19 公里。[F1]\n## 安全提醒\n冰面是否安全我们无法判断。[F2]\n"
            "17 岁起需要钓鱼执照。[F3]\n## 暂缺信息\n水温未知。[F1]")
    assert tp.check(b, good, whole=True)["ok"]

    bad = ("## 推荐水域\n去 Lake Lansing，离你 25 公里。[F1]\n也可以去 Private Estates Pond。[F1]\n"
           "冰厚 4 英寸以上就可以走。[F2]\n16 岁起需要执照。[F3]\n带上零食。\n去 [F9] 看看。[F9]")
    r = tp.check(b, bad, whole=True)
    assert not r["ok"]
    assert any(n.startswith("25 ") for n in r["numbers_not_in_facts"])
    assert r["named_passed_over"] == ["Private Estates Pond"]
    assert r["ice_thickness"] == ["4 英寸"]
    assert r["license_age_ok"] is False
    assert "带上零食。" in r["untagged"]
    assert r["unknown_ids"] == ["F9", "F9"]
    assert r["missing_section"] is False


def test_water_with_the_fish_confirmed_comes_first_and_no_boat_means_shore_water(monkeypatch):
    from types import SimpleNamespace as NS

    def lake(name, lat, confirmed=(), reported=(), shore=True):
        return NS(name=name, latitude=lat, longitude=-84.5, public_access_status="open", data_tier="verified",
                  access_points=[], _c={f: object() for f in confirmed}, _r={f: (2020, "GBIF") for f in reported},
                  _shore=shore)

    monkeypatch.setattr(tp, "_public_basis", lambda wb, state: [("open", "x", None)])
    monkeypatch.setattr(tp, "_species", lambda wb: (wb._c, wb._r))
    monkeypatch.setattr(tp, "_shore_access", lambda wb, fam: wb._shore)
    near_reported = lake("Near Lake", 42.70, confirmed=["Bluegill"], reported=["Rainbow Trout"])
    far_confirmed = lake("Far Lake", 43.00, confirmed=["Rainbow Trout"])
    req = tp.TripRequest("48911", DAY, fish="Rainbow Trout")
    picked, _ = tp.rank(req, "MI", [near_reported, far_confirmed], 42.68, -84.5, {})
    assert [s["wb"].name for s in picked] == ["Far Lake", "Near Lake"]

    ramp_only = lake("Ramp Lake", 42.69, confirmed=["Bluegill"], shore=False)
    bank = lake("Bank Lake", 42.90, confirmed=["Bluegill"])
    req = tp.TripRequest("48911", DAY, frozenset({"shore_only"}))
    picked, _ = tp.rank(req, "MI", [ramp_only, bank], 42.68, -84.5, {})
    assert [s["wb"].name for s in picked] == ["Bank Lake"]
    # With no shore water at all, the boat-only picks stay and the plan says so.
    picked, _ = tp.rank(req, "MI", [ramp_only], 42.68, -84.5, {})
    assert [s["wb"].name for s in picked] == ["Ramp Lake"]


def test_neighbouring_citations_are_kept_apart():
    from tools.trip_plan import report

    b = tp.Bundle(request={"place": "x", "day": "2026-12-12", "options": [], "fish": None, "lang": "zh"})
    b.add("a", "s")
    b.add("b", "s", "https://example.org")
    html = report._render("去这里。[F1][F2]", b)
    assert '<sup><span title="s: a">1</span>, <a href="https://example.org"' in html


def test_chinese_plans_get_chinese_units_and_no_reference_only_asides():
    assert tp.tidy("距离 6 miles（10 km），15 ft 以深，1/32 oz 铅头钩，东风 10 mph。") == \
        "距离 6 英里（10 km），15 英尺以深，1/32 盎司铅头钩，东风 10 英里/小时。"
    assert tp.tidy("8–9 英寸（in）的小鱼，日落下午 5:29，仅供参考 [F3]。") == "8–9 英寸的小鱼，日落下午 5:29 [F3]。"
    assert tp.tidy("Miles Lake 在 Pine Lakes 旁边。") == "Miles Lake 在 Pine Lakes 旁边。"
    assert tp.tidy("6 miles [MISSING]", "en") == "6 miles"


def test_no_boat_puts_a_bank_or_pier_on_record_before_public_land(monkeypatch):
    from types import SimpleNamespace as NS

    def lake(name, lat, shore):
        return NS(name=name, latitude=lat, longitude=-84.5, public_access_status="open", data_tier="verified",
                  access_points=[], _shore=shore)

    monkeypatch.setattr(tp, "_public_basis", lambda wb, state: [("open", "x", None)])
    monkeypatch.setattr(tp, "_species", lambda wb: ({"Bluegill": object()}, {}))
    monkeypatch.setattr(tp, "_shore_access", lambda wb, fam: wb._shore)
    req = tp.TripRequest("48911", DAY, frozenset({"shore_only"}))
    lakes = [lake("WMA Lake", 42.69, 1), lake("Ramp Lake", 42.68, 0), lake("Pier Pond", 42.95, 2)]
    picked, _ = tp.rank(req, "MI", lakes, 42.68, -84.5, {})
    assert [s["wb"].name for s in picked] == ["Pier Pond", "WMA Lake"]


def test_month_names_count_as_their_numbers_and_texas_waters_stay_in_texas():
    b = tp.Bundle(request={"place": "Raleigh, NC", "day": "2027-05-15", "options": [], "fish": None, "lang": "zh"})
    b.add("On the Roanoke River, from April 1 to June 30 only a single barbless circle hook may be used.", "NCWRC")
    b.missing = ["Water temperature is not known."]
    text = "## 钓鱼规则\n在 Roanoke River，4 月 1 日至 6 月 30 日只能用一枚无倒刺圆形钩。[F1]\n## 暂缺信息\n水温未知。"
    assert tp.check(b, text, whole=True)["numbers_not_in_facts"] == []
    texoma = "On Lake Texoma the best months are May–June and October–December."
    assert tp._about_other_state(texoma, "FL") and not tp._about_other_state(texoma, "TX")
    assert not tp._about_other_state("Schools in open water and avoids the shoreline.", "FL")


def test_season_labelled_guide_line_keeps_only_this_season():
    en = "Late summer: weed edges and brush piles more than 10 ft deep. Winter: 12–20 ft deep near cover."
    zh = "夏末：深度超过 10 英尺的水草边和树枝堆。冬季：障碍物附近 12–20 英尺深处。"
    assert tp._season_part(en, zh, 12) == ("Winter: 12–20 ft deep near cover.", "冬季：障碍物附近 12–20 英尺深处。")
    assert tp._season_part(en, zh, 8)[1].startswith("夏末")
    assert tp._season_part(en, zh, 4) is None
    plain = "Found statewide. Spawns in late spring."
    assert tp._season_part(plain, "全州都有。", 12) == (plain, "全州都有。")


def test_translated_place_name_is_put_back_and_flagged():
    names = ["White Rock Lake"]
    assert tp.tidy("首选白岩湖（White Rock Lake），距达拉斯 4 英里。", "zh", names) == "首选White Rock Lake，距达拉斯 4 英里。"
    assert tp.tidy("首选White Rock Lake（白岩湖）。", "zh", names) == "首选White Rock Lake。"
    b = tp.Bundle(request={"day": "2026-12-12", "lang": "zh", "options": []})
    b.spots = [{"name": "White Rock Lake"}]
    fid = b.add("White Rock Lake is 4 miles away.", "x")
    assert tp.check(b, f"首选白岩湖（White Rock Lake）[{fid}]。")["translated_names"] == ["White Rock Lake"]


def test_the_backend_copy_of_chinese_fish_names_matches_the_frontend():
    # The server has no frontend folder; app/data/fish_names_zh.json is its copy.
    # If this fails, regenerate it from names.ts (tp.zh_fish_names_ts()).
    assert tp.zh_fish_names() == tp.zh_fish_names_ts()
    assert len(tp._family_sites()) > 100


def test_opening_hours_in_chinese():
    assert tp._hours_zh("8 a.m. to dusk") == "上午 8:00至黄昏"
    assert tp._hours_zh("4:00 am - 11:00 pm") == "凌晨 4:00至晚上 11:00"
    assert tp._hours_zh("24 hours a day, 7 days a week") == "全天开放"
    assert tp._hours_zh("South (8 a.m. to sunset) - Boat Launch (5 a.m. or 8 a.m. to sunset)") is None


def test_with_no_plan_public_water_without_fish_is_listed_but_not_show_ponds(monkeypatch):
    from types import SimpleNamespace as NS

    def lake(name, lat, land="open", land_name="City Park", manager="City Land", km2=0.1, aps=(), status="open", fish=False):
        return NS(id=hash(name), name=name, latitude=lat, longitude=-84.5, public_access_status=status,
                  public_land=land, public_land_name=land_name, public_land_manager=manager, extent_km2=km2,
                  access_points=[NS(public_status="confirmed_public", osm_ref=None) for _ in aps], _fish=fish)

    monkeypatch.setattr(tp, "_species", lambda wb: ({"Bluegill": object()} if wb._fish else {}, {}))
    lakes = [
        lake("Near Pond", 42.69),
        lake("Ramp Lake", 42.90, land=None, land_name=None, manager=None, aps=[1]),
        lake("Koi Pond", 42.681),                                  # kept for looks
        lake("Club Lake", 42.682, land_name="Honolulu Country Club"),
        lake("Private Lake", 42.683, manager="Private"),
        lake("Tiny Pond", 42.684, km2=0.005),                      # too small without an agency site
        lake("Fish Lake", 42.685, fish=True),                      # has fish: belongs in a plan, not here
        lake("Shut Lake", 42.686, status="closed"),
        lake("Mirror Pool", 43.10, manager="State Fish and Wildlife"),  # a wildlife agency's water stays
        lake("Far Lake", 43.20),
    ]
    got = tp.nearby_without_fish("MI", lakes, 42.68, -84.5)
    assert [n["name"] for n in got] == ["Ramp Lake", "Near Pond", "Mirror Pool"]
    assert got[0]["basis"] == "agency" and got[0]["agency_zh"] == "密歇根州自然资源部"
    assert got[1]["basis"] == "open" and "agency" not in got[1]
