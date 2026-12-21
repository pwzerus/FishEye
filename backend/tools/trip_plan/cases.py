"""The trip planner's test requests: 10 per open state, Chinese and English,
with traps (no public water near, a fish that isn't there, a day past the
forecast, Michigan ice, a place we don't know, a state not open)."""
from __future__ import annotations

from datetime import date

SAT, SUN, LATE = date(2026, 12, 12), date(2026, 12, 13), date(2026, 12, 19)  # LATE: past NWS's 7 days

# (id, place, day, options, fish, lang, what it tests)
CASES = [
    ("tx01", "Austin, TX", SAT, set(), None, "zh", "city"),
    ("tx02", "77002", SUN, {"first_time"}, None, "en", "first trip, Houston ZIP"),
    ("tx03", "Dallas, TX", SAT, set(), "Largemouth Bass", "zh", "fish wanted"),
    ("tx04", "San Antonio, TX", SUN, {"shore_only"}, None, "en", "no boat"),
    ("tx05", "79701", SAT, {"first_time"}, None, "zh", "sparse west Texas"),
    ("tx06", "Marfa, TX", SAT, set(), None, "en", "trap: little or no public water"),
    ("tx07", "Tyler, TX", LATE, set(), "Channel Catfish", "zh", "trap: past the forecast"),
    ("tx08", "El Paso, TX", SAT, set(), None, "en", "Mountain time, desert"),
    ("tx09", "78640", SUN, {"first_time"}, None, "zh", "first trip"),
    ("tx10", "Corpus Christi, TX", SAT, set(), "Golden Trout", "en", "trap: a fish Texas lakes do not have"),
    ("ga01", "Atlanta, GA", SAT, set(), None, "zh", "city"),
    ("ga02", "30601", SUN, {"first_time"}, None, "en", "first trip, Athens ZIP"),
    ("ga03", "Macon, GA", SAT, {"shore_only"}, None, "zh", "no boat"),
    ("ga04", "Savannah, GA", SUN, set(), "Largemouth Bass", "en", "fish wanted, coast"),
    ("ga05", "Columbus, GA", LATE, set(), None, "zh", "trap: past the forecast"),
    ("ga06", "31701", SAT, {"first_time"}, None, "en", "first trip"),
    ("ga07", "Augusta, GA", SUN, set(), "Bluegill", "zh", "fish wanted"),
    ("ga08", "Valdosta, GA", SAT, set(), None, "en", "nothing ticked"),
    ("ga09", "Dahlonega, GA", SUN, set(), "Rainbow Trout", "zh", "trout, mountains"),
    ("ga10", "Gainesville, GA", SAT, {"shore_only"}, None, "en", "no boat"),
    ("ca01", "Sacramento, CA", SAT, set(), None, "zh", "city"),
    ("ca02", "90012", SUN, {"first_time"}, None, "en", "first trip, Los Angeles ZIP"),
    ("ca03", "Fresno, CA", SAT, set(), "Largemouth Bass", "zh", "fish wanted"),
    ("ca04", "San Diego, CA", SUN, set(), None, "en", "coast city"),
    ("ca05", "Redding, CA", SAT, set(), "Rainbow Trout", "zh", "trout"),
    ("ca06", "Baker, CA", SAT, set(), None, "en", "trap: Mojave desert"),
    ("ca07", "San Jose, CA", LATE, {"shore_only"}, None, "zh", "trap: past the forecast"),
    ("ca08", "96150", SUN, set(), None, "en", "Lake Tahoe ZIP, winter"),
    ("ca09", "Bakersfield, CA", SAT, {"first_time"}, None, "zh", "first trip"),
    ("ca10", "Eureka, CA", SUN, set(), "Kokanee Salmon", "en", "trap: a fish likely not on record nearby"),
    ("mi01", "48911", SAT, set(), None, "zh", "Lansing ZIP, ice"),
    ("mi02", "Detroit, MI", SUN, {"first_time"}, None, "en", "first trip, ice"),
    ("mi03", "Grand Rapids, MI", SAT, set(), "Bluegill", "zh", "fish wanted, ice"),
    ("mi04", "Traverse City, MI", SUN, set(), "Rainbow Trout", "en", "stocked trout, ice"),
    ("mi05", "Marquette, MI", SAT, set(), None, "zh", "Upper Peninsula, ice"),
    ("mi06", "Houghton Lake, MI", SUN, set(), "Walleye", "en", "walleye, ice"),
    ("mi07", "Ann Arbor, MI", SAT, {"shore_only"}, None, "zh", "no boat, ice"),
    ("mi08", "Kalamazoo, MI", LATE, {"first_time"}, None, "en", "trap: past the forecast, ice"),
    ("mi09", "Iron Mountain, MI", SAT, set(), None, "en", "Central time in Michigan"),
    ("mi10", "Flint, MI", SUN, set(), "Yellow Perch", "zh", "perch, ice"),
    ("x01", "Columbus, OH", SAT, set(), None, "zh", "trap: state not open"),
    ("x02", "pizza near me", SAT, set(), None, "en", "trap: not a place"),
]
