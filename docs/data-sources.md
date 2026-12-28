# Data sources

The register the data-sourcing rules require
(`docs/skills/fisheye-data-sourcing/SKILL.md`, rule 1: no entry here, no
import). For every source: where it is, what its terms say (quoted, with the
URL), its class, what FishEye stores from it, how it is credited, and when it
was last imported. The machine-readable half is `DATASETS` in
`backend/app/data_import/provenance.py`: each dataset there becomes one
`source_records` row carrying its licence class, licence and citation, and
every species fact and lake credit links to it.

What readers see of this register is `/sources` (ADR 0043), built from the
same records.

Classes: **PD** public domain · **OPEN** licence allows commercial use ·
**RESTRICTED** facts + link only · (NC and FORBIDDEN sources are never imported).

Terms read on 2026-10-26. Not legal advice; re-read before each bulk import.

## Lakes

### OpenStreetMap, via Geofabrik extracts — OPEN (ODbL 1.0)

- Data: `https://download.geofabrik.de/north-america/us/<state>-latest.osm.pbf`, 50 states + DC.
- Terms (https://www.geofabrik.de/data/download.html): "All OpenStreetMap
  derived data on the download server is licensed under the Open Database
  License 1.0. You may use the data for any purpose, but you have to
  acknowledge OpenStreetMap as the data source. Derived databases have to
  retain the same license."
- Stored: named lakes, reservoirs and ponds (name, centre, bounding-box size,
  water type, OSM id); slipways, fishing spots and fishing piers inside them.
  Private water left out or flagged as before (ADR 0032). Named water with
  no `water=*` tag only when its name says lake and it passes the filters
  of ADR 0036 (skill `fisheye-osm-lakes`; dry run and samples:
  `reports/untyped-water-rules-2026-10-27.md`).
- Credit: "© OpenStreetMap contributors (ODbL)" on every OpenStreetMap lake's
  Sources tab and on the map. If the combined lake database is ever given to
  others, its OpenStreetMap-derived part must be offered under ODbL.
- Tool: `geofabrik_lakes.py` (download, pyosmium extract, `osm_waterbody_import`).
- Imported 2026-10-26: 64,742 lakes in 51 states (ADR 0035; 66,584 with
  California's lakes added from CDFW's layer).
- Imported 2026-10-27 with untyped named water (ADR 0036): 94,369 lakes in
  51 states (+27,785), SQLite 72.6 MB (`reports/import-2026-10-27.md`).
- Note: Geofabrik's `robots.txt` has `Disallow: *.osm.pbf`. It addresses
  crawlers; the extracts are offered for download "free of charge", and the
  data-sourcing skill names them as the bulk channel. Downloaded once per
  state, one file at a time, with a contact User-Agent. Listed under review.

### OpenStreetMap water shapes: lake outlines and named rivers — OPEN (ODbL 1.0)

- Data: the same Geofabrik extracts as above, read again by
  `water_shapes.py` (ADR 0040). No other download.
- Stored: each imported lake's outline (its OpenStreetMap elements'
  polygons, simplified to 4–30 m); named `waterway=river|stream|canal`
  ways joined into rivers per state (streams under 1 km and unnamed or
  intermittent streams left out), with the `natural=water` +
  `water=river|canal|stream|rapids` (and `waterway=riverbank`) polygons
  their lines run through; an outline from any mapped water for verified
  lakes with no OpenStreetMap twin. Cut into 0.05° pieces, encoded
  polylines. Each river's point per county comes from the Census county
  outlines below (PD).
- Used for: whether a catch is on named water, and where others see a
  river catch. Never shown as a map layer of their own.
- Credit: the map's "© OpenStreetMap contributors"; the shapes are part of
  the OpenStreetMap-derived database (share-alike if it is ever given out).
- Tool: `python -m app.data_import.water_shapes --states all` (extract and
  import); `--import-only` on a server, from `osm_cache/<code>_water.json.gz`.
- Imported 2026-10-30, 51 states: 93,015 lake outlines (of 94,369 lakes),
  134,288 rivers/streams/canals (28,705 rivers, 98,336 streams, 7,247
  canals), 155,000 river-county points, 537,449 pieces; payloads 99 MB
  gzipped; SQLite 79 → 301 MB. Verified lakes outlined from unnamed water:
  Georgia 52 of 80, California 47 of 62, Texas 2 of 3.

### CDFW California Lakes — OPEN (CC BY 4.0)

- Data: `https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/CA_Lakes_wm/FeatureServer/0`
  (CDFW's current "California Lakes" layer). The hub item named in the task
  (`4d7024209b3d4b7796d4dd4119764d3e`) is marked deprecated by CDFW and its
  GeoJSON download now returns HTTP 400; its description points to this one.
- Terms (item licence, both versions): "License: This work is licensed under
  Creative Commons Attribution 4.0 International License
  (https://creativecommons.org/licenses/by/4.0/). Using the citation standards
  recommended for BIOS datasets (https://www.wildlife.ca.gov/Data/BIOS/Citing-BIOS)
  satisfies the attribution requirements of this license."
- Stored: DFGWATERID, official name, county, centre, surface acres, bounding box.
- Credit: dataset title, CDFW, CC BY 4.0, BIOS citation, on the lake's Sources tab.
- Tool: `cdfw_import.py`. Imported 2026-10-26: 27,506 features read; 2,428
  matched to OpenStreetMap lakes, 1,842 named lakes added; 377 lakes verified
  (stocked); 2,644 species facts from ds778/ds102, the schedule and the plan.
  Re-run 2026-10-27: 525 lakes added earlier are now on OpenStreetMap and
  were merged into those rows; 378 lakes verified.

### OpenFreeMap — the plain basemap — OPEN (OpenStreetMap data, ODbL 1.0)

- Service: https://openfreemap.org/ — hosted vector map tiles and styles;
  the maps draw its Liberty style
  (`https://tiles.openfreemap.org/styles/liberty`) by default, MapTiler's
  billed satellite style only when someone presses the map's satellite
  button (`lib/map/basemapChoice.ts`).
- Terms read 2026-11-12 (home page and https://openfreemap.org/tos/): its
  FAQ answers "Is commercial usage allowed?" with "Yes."; no registration,
  API keys or cookies, no limit on views or requests; attribution required,
  added automatically by MapLibre from the style ("OpenFreeMap ©
  OpenMapTiles Data from OpenStreetMap"). No SLA: it is run on donations
  and "may discontinue it at any time without notice".
- Stored: nothing; tiles are fetched by each visitor's browser.
- Credit: the style's own attribution, shown in the map's corner.
- If it fails, BaseMap falls back to the MapTiler style, then to raster.

## Public access

### PAD-US Public Access (USGS GAP) — PD

- Data: `https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/PADUS_Public_Access/FeatureServer/0`
  (owned by USGS, updated 2026-07). ScienceBase's per-state downloads of
  PAD-US 4.1 need a JavaScript page to sign each link, so the service is used.
- Terms (ScienceBase item, https://www.sciencebase.gov/catalog/item/6759abcfd34edfeb8710a004):
  "Public Domain." Citation asked: "U.S. Geological Survey (USGS) Gap Analysis
  Project (GAP), 2024, Protected Areas Database of the United States (PAD-US)
  4.1: U.S. Geological Survey data release, https://doi.org/10.5066/P96WBCHS."
- Stored per lake: open / restricted, the area's name and manager (facts).
- Shown as "It lies in <area>, land open to the public (PAD-US)", never as a
  confirmed entrance.
- Tool: `padus_import.py`. Imported 2026-10-26: CA 1,418 open + 1,925
  restricted (mostly wilderness, which needs permits); GA 237 + 33; TX 358 + 71.
  Re-fetched and imported 2026-10-27 for the new lakes: CA 1,477 + 1,926;
  GA 299 + 50; TX 443 + 106.
- Imported 2026-12-21 for the 41 states and DC that had none (all but CA,
  GA, TX and the six agency states): 10,782 lakes open, 8,294 restricted.
  Log kept locally in `F:/tmp/national/run.log`.

## Near the water

### OpenStreetMap: bait and tackle shops — OPEN (ODbL 1.0)

- Data: the same Geofabrik state extracts as the lakes (`geofabrik_cache/`,
  nothing downloaded again), filtered offline with pyosmium.
- Terms: as for the lakes above (ODbL 1.0, credit OpenStreetMap).
- Stored: named shops tagged `shop=fishing` or `shop=bait`; outdoor, sports
  and hunting shops tagged `fishing=yes|bait` or `sport=fishing`, or named
  for fishing; any shop whose name says bait or tackle; the stores of Bass
  Pro Shops, Cabela's and Academy Sports + Outdoors by their `brand` tag. Name,
  point, kind (bait / tackle / store), address, phone, website, opening hours
  and the OSM element, all as mapped. Business details only, no people.
- Shown: on the exploring map from zoom 8, in the state being explored, with
  "© OpenStreetMap contributors · check hours before you go" and a link to the
  element. "Directions" is a plain link out to a maps app; nothing from
  Google is fetched or stored.
- Tool: `tackle_shops.py` (ADR 0037). Imported 2026-10-27 into the local
  database: 1,292 shops in 51 states (324 bait, 536 tackle, 432 stores; TX
  158, FL 92, CA 74). The payload a server imports is
  `osm_cache/tackle_shops.json`.

## On the coast: piers, jetties and shore spots, 2026-11-18

The owner asked for the public piers, jetties, seawalls and shore access of
every coastal state, Alaska and Hawaii included, on the map (ADR 0062).

### OpenStreetMap: saltwater piers, jetties, fishing spots, boat ramps — OPEN (ODbL 1.0)

- Data: Geofabrik extracts of the 23 coastal states, each downloaded, read
  with pyosmium and deleted again (the owner: "用完之后你帮我删掉"). What
  stays is `osm_cache/coastal_spots.json`.
- Terms: as for the lakes above (ODbL 1.0, credit OpenStreetMap).
- Stored: `man_made=pier` marked for fishing or named for it, or a named
  pier or wharf that is not a ferry, navy, marina or numbered harbour berth;
  breakwaters and groynes marked for fishing or named a jetty (and piers
  named a jetty); `leisure=fishing`; parks named a fishing pier or a jetty;
  bridges, walls and beaches marked `fishing=yes`; `leisure=slipway` as boat
  ramps. Private ones (`access=private|no|customers|permit`, `fishing=no`)
  and businesses (charters, guides, lodges) are left out. Kept when mapped:
  name, point, fee, hours, lights, operator, website, the OSM element.
- Coastal: any part within about a kilometre of `natural=coastline`, which
  OSM draws along the sea and bays but not the Great Lakes. The state is the
  one whose Census county (1:500k, ~100 m) holds a point of the spot: an
  extract reaches past its border, and the 1:10M outline can't tell which
  side of the Hudson a pier is on. A spot wholly at sea counts within 1.5 km
  of the state's outline, except on the few foreign shores that close.
- One pier mapped twice (two ways, or a way and a fishing node on it) is one
  spot.
- Tool: `coastal_spots.py` (extract), `coastal_spots_db.py` (import).
  Extracted 2026-11-18 (all 23 extracts deleted afterwards): 4,360 elements;
  imported into the local database with CDFW's piers as 3,624 spots: 546
  piers, 106 jetties, 114 other fishing spots and 2,858 boat ramps. The first
  pass, counted the same way, had 384 piers and jetties.

### CDFW Public Piers and Jetties, BIOS ds3090 — OPEN (CC BY 4.0)

- Data: https://data-cdfw.opendata.arcgis.com/datasets/CDFW::public-piers-and-jetties-r7-cdfw-ds3090
  (GeoJSON, 38 KB, fetched once into `cdfw_cache/ds3090.geojson`).
- Terms (dataset metadata, https://filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/metadata/DS3090.html):
  "This work is licensed under Creative Commons Attribution 4.0
  International License". Citation as BIOS asks
  (https://www.wildlife.ca.gov/Data/BIOS/Citing-BIOS).
- What it is: the public piers, jetties and breakwaters of 14 CCR 1.88, on
  which no fishing license is needed (all other rules apply). CDFW's notes
  say where next to one a license is needed again (the rock wall where a
  jetty meets the shore, a breakwater, a footbridge).
- Stored: name, point, pier or jetty (from the name), the note as a code the
  app words in each language. A pier also in OpenStreetMap is one spot with
  CDFW's name and OSM's position, hours, fee and lights.
- Shown: "No fishing license needed here" and the note, "Data: California
  Department of Fish and Wildlife" linking to the dataset, and the OSM credit
  when the pier is mapped there too.
- Imported 2026-11-18: 130 (97 piers, 33 jetties and breakwaters), 18 with a
  note; 55 matched to an OpenStreetMap spot, the rest at CDFW's point.

### NOAA Fisheries Public Fishing Access Site Register — PD, not used yet

- What: about 5,300 public fishing sites on the Atlantic and Gulf coasts,
  Puerto Rico and Hawai'i (piers, jetties, beaches, ramps), with coordinates,
  kept for the MRIP survey (InPort item 21158).
- Terms: NOAA Fisheries' Policies & Disclaimer: information on its sites "is
  considered public information and may be distributed or copied"; work of
  the US government is not under copyright. Credit "NOAA Fisheries".
- Access: only through the Site Register app's "Guest Login" and its CSV
  export (InPort: "Site Register data is publicly accessible via the 'Guest
  Login' feature"). The login page carries the US government system banner
  ("use of this system ... constitutes consent to monitoring"). Waiting for
  the owner's go-ahead before clicking through it (Needs human review 18).

### WDFW public fishing piers (Puget Sound) — not used

- https://wdfw.wa.gov/places-to-go/fishing-piers lists 60+ public piers from
  Tacoma to Bellingham, loaded by script, with no download; the site says
  "All rights reserved". Its robots.txt (read 2026-11-18) has
  `Disallow: /` for ClaudeBot, anthropic-ai, GPTBot and other AI agents, so
  FishEye's tools don't read it. Washington's piers come from OSM only.

## Places

### US Census Bureau county boundaries (cb_2024_us_county_500k) — PD

- Data: https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_500k.zip
  (cartographic boundary file, counties, 1:500,000), downloaded once on
  2026-10-28 into `backend/census_cache/` (gitignored).
- Terms: a US federal government work, public domain; credit "Data: US
  Census Bureau".
- Stored: per county its GEOID, name ("Harris County", "Orleans Parish"),
  state and outline, simplified to ~100 m (`app/data/us_counties.json.gz`,
  2.3 MB, shipped with the code). A catch's state and county are looked up
  from it when the catch is saved, for browsing catches by state, county and
  lake (ADR 0037). Nothing else of the file is kept.
- Tool: `app/data_import/census_counties.py` (standard library only).
- Also built from it (2026-12-27): the sea's shore, as 86,034 cells of 0.01
  degree (`frontend/public/geo/sea-shore.json`, 258 KB, 68 KB gzipped), where
  a coastal state's county has no county on its other side; the Great Lakes
  and the borders with Canada and Mexico are left out. The map uses it to keep
  "No lakes in this view" quiet by the sea. Tool:
  `app/data_import/sea_shore.py`.

## Fish photo check

### BioCLIP 2.5 Huge (imageomics/bioclip-2.5-vith14) — OPEN (MIT): the model shipped since 2026-11-21

- Model: https://huggingface.co/imageomics/bioclip-2.5-vith14 at commit
  `6e3d04e3d6522012c88181085c5ae666e14c45cd`; the model card declares
  "License: MIT" (read 2026-11-21). A CLIP ViT-H/14, built into
  `models/fish-id/` by `tools/fish_id_b25/` (ADR 0066): its own text vectors,
  no classifier head. Only the gate and one number (the logit scale) are
  fitted, on the Open Images and Commons photos below; no iNaturalist photo.
- What Imageomics trained it on, as its cards say: an updated TreeOfLife-200M
  (GBIF, which includes iNaturalist, EOL, BIOSCAN-5M and FathomNet; the
  dataset card says its images carry "a variety of licensing restrictions",
  FathomNet's CC BY-NC-ND and the GBIF snapshot CC BY-NC) on top of a CLIP
  pre-trained on LAION-2B. That is their research training, released under
  MIT; BioCLIP 2, shipped before it, was trained on TreeOfLife-200M too.
  Whether a model trained on such images may be used commercially downstream
  is not settled law; switching between the two changes nothing there.

### BioCLIP 2 (imageomics/bioclip-2) — OPEN (MIT): shipped until 2026-11-21

- Model: https://huggingface.co/imageomics/bioclip-2 at commit
  `2957b322090f9cb17ae72c71981c7218a28d81e0`; the model card declares MIT.
  Gu et al. 2025, "BioCLIP 2: Emergent Properties from Scaling Hierarchical
  Contrastive Learning". A CLIP ViT-L/14. Built into `models/fish-id/` by
  `build_fish_id_model.py --model bioclip-2`, which refuses any licence but
  MIT or Apache-2.0 and loads only the weights, from the safetensors file
  (no code from the repo runs).

### BioCLIP (imageomics/bioclip) — OPEN (MIT): the lighter fallback

- Model: https://huggingface.co/imageomics/bioclip at commit
  `ce901ab3c6a913f9e9ef94ce6d27761069f4f01c`; the model card declares MIT.
  Stevens et al. 2024, "BioCLIP: A Vision Foundation Model for the Tree of
  Life" (CVPR). A CLIP ViT-B/16, built the same way (`--model bioclip`) for a
  server too small for BioCLIP 2 (ADR 0037 has both measured).

### iNaturalist photos via GBIF — CC0 1.0 and CC BY 4.0 only

- Data: GBIF occurrence search, dataset `50c9509d-…` (iNaturalist
  research-grade), `license=CC0_1_0,CC_BY_4_0`, US; each photo's own licence
  checked again. One photo per observation, iNaturalist's 500 px size. The
  data-sourcing skill: iNaturalist only through GBIF, licence-filtered.
- Test set (`fishid_cache/`, 2024 on, after BioCLIP's training data):
  measuring only, never shipped or shown.
- Training set (`fishid_cache/train/`, 2015–2023, other observations): the
  classifier head (`models/fish-id/head.npz`) is fitted on it, so it ships as
  an adaptation of those photos; every creator, licence and observation is in
  `models/fish-id/TRAINING_CREDITS.json`, which ships with it. No photo ships.
- Fetched 2026-10-27: 1,315 test photos and 3,439 training photos (50 fish
  classes; as few as 19 spotted bass and 21 threadfin shad are openly
  licensed). The head shipped is fitted on all 3,439.
- Tools: `fish_id_photos.py`, `fish_id_train.py`, `fish_id_eval.py` (ADR 0037).
- Fetched again 2026-11-06 for the 22 classes added then (salmon, sturgeon,
  burbot, whitefish…) and the six fish that got guides; same filters.
- Fetched again 2026-11-18 (`fish_id_photos.py --train --world`): training
  photos from any country, 2008–2023, same licences, for the 207 classes added
  then (23 freshwater fish, 184 of the sea, Alaska and Hawaii included) and
  more for the rest; 25,661 training photos, 5,237 test photos (US, 2024 on).
  The head shipped is fitted on 25,567 of them (ADR 0063); all 25,661 creators
  are credited between `TRAINING_CREDITS.json` and `GATE_CREDITS.json`.
- **Since 2026-11-21 nothing that ships is fitted on them** (ADR 0066, and
  "Needs human review" 0): BioCLIP 2.5 has no head, and its gate learned
  from none of them. The test photos are still measured on.

### Open Images V7 fish photos, for the gate (2026-11-19) — images CC BY 2.0, labels CC BY 4.0

- Data: the human-verified image labels (`oidv6-train-annotations-human-imagelabels.csv`
  and the validation and test files, https://storage.googleapis.com/openimages/),
  confidence 1 for Fish, Goldfish, Shark or Seahorse: 9,430 photos, all CC BY
  2.0 in the image lists. The first 4,000 in a fixed hash order were fetched
  from the dataset's own S3 mirror (`open-images-dataset.s3.amazonaws.com`),
  one a second, 640 px; 3,539 were there. Nothing came from Flickr's servers.
  Tool: `tools/fish_id_b25/oi_fish.py`. The label files (5 GB) were deleted
  after use.
- Used: as the gate's fish (ADR 0066). Mostly aquariums, reefs, markets and
  catches. 61 photos of the shipped gate's not-fish set carry a verified fish
  label (many of anglers holding their catch); the new gate counts the 60 it
  has as fish.
- Credits: each photo's author, licence and Flickr page, in
  `models/fish-id/GATE_CREDITS.json`. As item 9 of "Needs human review" says,
  the licence is the one Google lists.

### Wikimedia Commons aquatic animals, for the gate (2026-11-19) — public domain, CC0 and CC BY only

- Data: the MediaWiki API, 35 searches (Latin names of turtles, dolphins,
  seals, jellyfish, crabs, frogs and the like, `tools/fish_id_b25/queries_t3.json`),
  up to 8 files each, licences checked by `fish_id_commons.licence_ok`. 229
  files, 500 px thumbnails, 5 s apart with FishEye's User-Agent (the first
  try, 2.2 s apart, met HTTP 429 and was stopped).
- Checked by eye: 18 show or may show a fish (a turtle among small fish, a
  kelp forest with fish) and are left out (`has_fish_t3.json`); 193 others
  are the gate's not-fish photos. Credits in `GATE_CREDITS.json`.

### Wikimedia Commons photos — public domain, CC0 and CC BY only

- Data: the MediaWiki API (`commons.wikimedia.org/w/api.php`), each file's
  `LicenseShortName` read from its own metadata and checked by
  `fish_id_commons.licence_ok`: public domain ("Public domain", "No
  restrictions", PD-…), CC0, CC BY of any version. Refused: CC BY-SA (a
  fitted head is an adaptation, and share-alike would bind it), NC, ND,
  GFDL, anything unstated. Commons' own terms: each file is under the
  licence on its page (https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia).
- **Steelhead** (training and test): files whose title or description says
  steelhead; most are US Fish and Wildlife Service or NOAA photos (public
  domain). Split by creator, a third to test. Steelhead is the sea-run form
  of rainbow trout, so no species search finds it.
- **Steelhead, checked by eye**: of 177 files a "steelhead" search found,
  30 are a photo of one (the rest: Steelhead Falls, rivers, trail signs,
  maps, dishes, engravings); only those were kept. 4 of 17 iNaturalist
  observations tagged steelhead (GBIF full-text, CC0 / CC BY) were adults
  and kept, the others juveniles or unclear.
- **Second test set** (`fishid_cache/commons/`): up to 15 files from each
  fish class's species category; then about half, chosen by photographer
  (`--share`), moved to training, so web-style photos are learned from and
  the half left is still never fitted on. A Lake Erie "walleye" series that
  is plainly a freshwater drum was dropped from both.
- Young fish, eggs, dams, gear, drawings, dishes and specimens are left out
  by the words in the title and description.
- Fetched 2026-11-06. Tool: `fish_id_commons.py`. Creators of any photo the
  head is fitted on are in `TRAINING_CREDITS.json`, like iNaturalist's.

## Place names for the search box, 2026-11-21

### US Census Bureau Gazetteer files (2025) and ACS 5-year population (2020–2024) — PD

- Data: `2025_Gaz_place_national.zip`, `2025_Gaz_counties_national.zip`,
  `2025_Gaz_cousubs_national.zip` and `2025_Gaz_zcta_national.zip` from
  https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/
  (names and internal points), and `acsdt5y2024-b01003.dat` (table B01003,
  total population, every geography) from
  https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/.
  Works of the US government, public domain. Fetched 2026-11-21 into
  `census_cache/` (git-ignored), 1 to 2 s apart, FishEye's User-Agent.
- Kept: 69,737 names with their points and populations (ADR 0065): every
  place and census-designated place, county, New England town and ZIP code in
  the 50 states and DC, in `app/data/us_places.tsv.gz`, built by
  `python -m app.cli.us_places`. Population only orders names typed alike.
- Shown: as suggestions under the search box, "Austin, TX" or
  "78701 (Austin, TX)". Credit: the Census Bureau on `/sources`.

## Fish in a lake

### CDFW Recent Stocked Waters, BIOS ds778 — OPEN (CC BY 4.0)

- Data: https://filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/Public_Datasets/700_799/ds778.zip
  (File Geodatabase, EPSG:3310, converted to WGS84 with pyproj).
- Terms (dataset metadata, `useLimit`): "License: This work is licensed under
  Creative Commons Attribution 4.0 International License … Using the citation
  standards recommended for BIOS datasets … satisfies the attribution
  requirements of this license."
- Citation used: "Recent Stocked Waters - California [ds778]. California
  Department of Fish and Wildlife, GIS Service Center. Published 2014-10-20."
- Stored: which DFGWATERIDs CDFW stocked, last year stocked. A stocked lake
  becomes verified.

### CDFW Fish Planting Schedule — PD (CDFW Conditions of Use)

- Data: https://nrm.dfg.ca.gov/FishPlants/PublicPlantSearch, the page's own
  Export button (`?Params.PlantTimeFrame=1&submit=Export`, CSV), once.
- Terms (https://wildlife.ca.gov/Conditions-of-Use): "In general, information
  presented on this web site, unless otherwise indicated, is considered in the
  public domain. It may be distributed or copied as permitted by law. However,
  the State does make use of copyrighted data (e.g., photographs) which may
  require additional permissions prior to your use."
- Stored: DfgWaterId, week, kind of fish ("Trout" or "Catfish": the schedule
  names no species, and FishEye doesn't guess one).

### CDFW 2026 Provisional Stocking Document — PD (CDFW Conditions of Use)

- Data: https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=74004&inline (PDF).
- Stored: water, county, species from its tables. Its descriptive text is
  not stored.

### CDFW High Mountain Lakes fish, BIOS ds102 — OPEN (CC BY 4.0)

- Data: https://filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/Public_Datasets/100_199/ds102.zip
- Terms: same CC BY 4.0 statement as ds778 (dataset metadata).
- Citation used: "Fish - High Mountain Lakes [ds102]. California Department
  of Fish and Wildlife (CDFW). Published 2026-07-20."
- Stored: species and latest survey year per CaLakesID. Rows marked
  `FishNotPresent = Y` are never evidence.

### USGS Nonindigenous Aquatic Species — PD

- Data: https://nas.er.usgs.gov/api/v2/occurrence/search (state=CA, group=Fishes).
- Terms: U.S. federal data. Citation asked (site footer): "U.S. Geological
  Survey. [2026]. Nonindigenous Aquatic Species Database. Gainesville,
  Florida. Accessed [10/26/2026]."
- Stored: species, year, coordinates, record type and NAS key, as "reported"
  records (like GBIF), each linking to its NAS specimen page.
- Imported 2026-10-26: 5,694 California fish records read; 1,167 in 313 lakes.
  Re-run 2026-10-27: 1,166 in 315 lakes.
- Imported 2026-12-21 for every other state and DC (`usgs_nas_import --state
  XX --fetch`), TX and GA included: 41 states and DC put 90,074 records on
  5,669 lakes; TX 4,154 on 260 lakes, GA 1,463 on 55. Most are older than
  2015, so they are stored but not shown (below).

### State records and ShareLunker — RESTRICTED (facts + link)

Used only as evidence that a species lives in a lake. Stored: lake, species,
year, link. Never: angler names, weights, baits, photos, or the pages' text;
the fetchers drop those before writing anything to disk. No "big fish" feature.

- **TPWD Water Body Records**, https://tpwd.texas.gov/fishboat/fish/programs/fishrecords/recordsearch.phtml
  (one page per lake, `waterecords.php?WB_code=…`, 5 s apart).
  TPWD copyright policy (https://tpwd.texas.gov/site/policies/copyright-policy):
  "No part of this work may be copied, reproduced, or translated in any form
  or medium without the prior written consent of Texas Parks Wildlife
  Department except where specifically noted."
- **Toyota ShareLunker archives**, https://texassharelunker.com/archives/ —
  its own "Download CSV data for all ShareLunker Records" link. No licence
  stated (TPWD program). The CSV includes angler names and home towns; they
  were removed at download. All entries are largemouth bass.
- **Georgia WRD State Record Freshwater Fish**, https://georgiawildlife.com/fishing/recordprogram
  (the HTML table, newer than the PDF copies on gadnrle.org). No licence stated.
- **CDFW angling records**, https://wildlife.ca.gov/Fishing/Records (freshwater
  rows). CDFW Conditions of Use as above; stored as facts + link all the same.
- Imported 2026-10-26: TPWD 1,413 facts (216 water bodies), ShareLunker 134
  lakes (5,819 of 6,060 entries), Georgia 17 of 46, California 23 of 42.
  Every unmatched record is listed by the importer.
- Re-run 2026-10-27 against the larger lake set: TPWD 1,430 facts (219
  water bodies), ShareLunker 5,825 entries, Georgia 19, California 23. Names
  of qualifiers only ("Upper Lake") and "<X> Lake Park" read as "<X> Park
  Lake" are no longer matched.

### TPWD lake pages and survey reports — RESTRICTED (facts + link)

- Terms: TPWD copyright policy, quoted above.
- Since ADR 0034: species evidence is FishEye's sentence ("TPWD's 2022 survey
  report for this lake records Blue Catfish.") with the report link; TPWD's
  description of each lake's location is no longer stored; its species list
  is stored as FishEye's own sorted list of fish names. Kept as facts: surface
  acres, depth, year impounded, ratings, ramp locations. Credited "Data: Texas
  Parks and Wildlife Department". `python -m app.cli.facts_only --check`
  confirms no stored text shares 8 consecutive words with a cached TPWD,
  Georgia WRD or record page.

### Georgia WRD access sites and attractors — RESTRICTED (facts + link)

- Terms: no licence stated on the ArcGIS layers (ADR 0033).
- Facts only (where, what kind, which species, when placed); credited "Data:
  Georgia DNR Wildlife Resources Division".

### Michigan DNR stocking, family fishing sites, boat launches, Fish Atlas — OPEN (public record), 2026-12-08

Four layers on the State of Michigan's ArcGIS organisation (`Jdnp1TjADvSDxMAX`),
each read from its item record (`arcgis.com/sharing/rest/content/items/<id>`),
since michigan.gov pages refuse scripts (403):

- Fish Stocking Report, https://www.arcgis.com/home/item.html?id=fc7739be5f5247e7bf7f2c6bc9471140
  ("fish stocking events recorded by the Department of Natural Resources from
  January 1979 to present"; it feeds the DNR Fish Stocking Database).
- Family Friendly Fishing Points, https://www.arcgis.com/home/item.html?id=2207c2473c1b4bd0ab9f553480a1c0cf
- DNR State Sponsored Developed Boating Access Sites, https://www.arcgis.com/home/item.html?id=b51a7d25c79044d7a022b40ec8f2d01d
- Michigan Fish Atlas, https://www.arcgis.com/home/item.html?id=dbcc7a023f644875ad0fc9dea08ae80b

Terms, the same on all four items (licenseInfo, read 2026-12-08): "This
dataset is a public record and, as more fully described below, there are no
restrictions on the use, reproduction, or distribution of this dataset."
(the boating item says "information" for "dataset"). The same text: "These
terms do not apply to other materials or content, including maps or logos,
that may be located on the site or portal containing this dataset." The DNR
website terms (michigan.gov/dnrpolicies, "personal and non-commercial use",
as quoted by search results; the page itself refuses scripts) cover the
website, not these datasets. Credit: "Data: Michigan Department of Natural
Resources".

- Stored: stocking 2016 on (water, county, species, year; private plants
  under permit left out); family sites and launches as confirmed public
  access points with the species DNR lists. Never fetched: the layers'
  editor names, phone numbers and photos.
- Fish Atlas: checked, not imported. Of its 12,270 records since 2000, 9
  are from inland lakes (8,867 Great Lakes, 3,394 streams); a lake's box
  would credit stream fish to Lake Michigan. Its `Source` column names
  people (rule 8).
- Importer: `python -m app.data_import.mi_dnr_import --fetch` (cache
  `backend/mi_dnr_cache/`, git-ignored).

### New York, Pennsylvania, Florida, North Carolina, Wisconsin agency data, 2026-12-18

Researched 2026-12-18 (docs/state-data-research/<ST>.md, SUMMARY.md); the
owner approved these five states that day, with the conditions below.
Importer: `backend/app/data_import/state_agency_import.py` (cache
`backend/state_agency_cache/`, gitignored). Only facts are kept: where a
site is and what kind, parking yes/no, which fish an agency lists or
stocked and the year. No agency text, photos or staff names (each layer is
fetched with a short field list).

- **New York — OPEN.** data.ny.gov datasets under the OPEN-NY Terms of Use
  (https://data.ny.gov/download/77gx-ii52/application/pdf), which welcome
  reuse including in apps and ask no attribution; the State may withdraw
  the terms (owner 2026-12-18: if so, take the data down). Datasets:
  Recommended Fishing Lakes and Ponds (mw8j-wduf), Boat Launch Sites by
  Waterbody (icvg-v8xr), Boat Launch Sites by State Parks or Marine Facility
  (2gcg-hikh), Points of Interest on DEC Lands, fishing assets only
  (yvkb-z58x), Fish Stocking Lists (Actual) since 2016 (e52k-ymww; streams
  left out, lakes matched by name within the county). Not used: DEC's own
  web pages ("commercial use requires written permission",
  https://dec.ny.gov/about/website-usage-and-policies/website-content-usage)
  and the DECinfo Locator services ("You may not reuse the contents for
  commercial purposes." — NC).
- **Pennsylvania — OPEN (with credit and a note of changes).** PFBC map
  services, every layer's Use Constraints: "None provided credit is given to
  the Pennsylvania Fish and Boat Commission (PFBC) as long as the data is in
  its original unaltered state. If modifications are made to the data set,
  users are obligated to describe the types of modifications they have
  made." (item 603b0926f4d94ef08f5e5e38e8a0d51f). Our citation says what we
  kept and that we matched it to OpenStreetMap lakes (owner 2026-12-18).
  Layers: Stocked Trout Water Bodies (points; no species named, so the lake
  is verified without one), Warmwater/Coolwater Fisheries lake layers, one
  per species (WWCW_FisheriesStatewide; the joined layer fails to query),
  Fishing and Boating Access Points (private and unknown owners left out).
  Not used: PASDA downloads (they add a user indemnity clause), the trout
  and warmwater stocking query pages (all rights reserved).
- **Florida — OPEN (public domain, FWC-FWRI credited).** Fish Management
  Areas (layer `/metadata`: "This data set is in the public domain, and the
  recipient may not assert any proprietary rights thereto"; "FWC-FWRI must
  be credited") and the FWC Florida Boat Ramp Inventory (same; freshwater
  ramps "Open for Business" only). A lake whose centre lies inside an FMA is
  verified and open. Not used for now: the stocking summary PDFs and the
  fishing-forecast pages on myfwc.com (its robots.txt disallows ClaudeBot
  and sets `ai-train=no, use=reference`; the owner may download the PDFs by
  hand later); the bathymetry layer ("Any other use is prohibited"); the
  token-only stocking locator (FORBIDDEN); the fishing pier layer (no
  licence).
- **North Carolina — OPEN.** NCWRC Public Fishing Areas and Boating Access
  Areas, item licenseInfo: "This data was developed and is maintained by the
  North Carolina Wildlife Resources Commission (NCWRC) for free and
  unrestricted use." The NCWRC website terms say "All rights reserved"; the
  dataset's own licence is the more specific and is followed (owner
  2026-12-18). Public Mountain Trout Waters impoundments: RESTRICTED (facts +
  link; citation as the item asks). Not used: the trout stocking schedules
  on ncpaws.org (robots.txt disallows ClaudeBot), the Survey123 stocking
  form (internal).
- **Wisconsin — RESTRICTED (facts + link).** WI DNR map services; items say
  only "This data is for informational purposes only … By using this
  product for any purpose user agrees to be bound by all disclaimers found
  here: https://dnr.wisconsin.gov/legal". The DNR web site's Acceptable Use
  ("The material is for the noncommercial use of the general public.")
  covers the site's material; we keep facts only, as for Texas and Georgia
  (owner 2026-12-18, no letter to DNR). Layers: Annual Stocking Records –
  Lakes (DNR hatcheries and ponds only, 2016 on; private, tribal and
  federal plants left out), Public Boat Access Sites (abandoned left out),
  Shore Fishing Sites. Not used: Lake Pages, survey PDFs, regulations and
  classification layers.

Not imported, and why: Minnesota (DNR's General Data & Software License
says data "may not be resold, distributed or displayed for commercial
purposes", and commercial users must apply,
https://www.dnr.state.mn.us/aboutdnr/data-requests-commercial-use.html; the
owner decided 2026-12-18 not to apply), Ohio (stocking needs a hand export
from data.ohio.gov, which refuses scripts), Colorado, Washington, Missouri
(researched, not started).

### GBIF — per-record licence

Unchanged (ADR 0012): CC0 and CC BY records only in a commercial build
(`GBIF_EXCLUDE_NONCOMMERCIAL`).

Only records from 2015 on, since 2026-12-21. The owner: "2015年之前的记录都不看了，
我们关注新的". `REPORTED_SINCE_YEAR` in `app/services/reported_species.py`
drops older and undated GBIF and NAS records from the lake panel, the map's
species counts, recommendations, Ask's lake facts and the trip planner, and
the GBIF importer now fetches only 2015 on. Agency stocking and survey
records are not affected.

Imported 2026-12-21 for 41 states and DC (lake boxes from each state's OSM
lakes where the importer has no fixed box; AK added): 38,820 records saved on
5,127 lakes before the licence filter, of which 29,067 are CC BY-NC and are
left out of a commercial build. In Minnesota, MARIS (state agency survey data)
is left out while the state's agency data is on hold; no MARIS record there
is from 2015 on, so none was dropped.

Trip planner reach after this import (lakes with a public basis and species,
local count): the nine open states have 33 (FL) to 484 (CA); states with only
national data have 0 (ME, RI) to 74 (CO). On 2026-12-22 the planner opened in
every state and DC (the product owner: open it everywhere we can). With one
town per state tried, 42 got a plan; near Little Rock, Honolulu, Bangor,
Columbia (MO), Jackson (MS), Fargo, Providence, Spokane and Casper nothing
qualified, so the reply says no public water with fish on record was found. In
those states most public water has no species record yet: state stocking or
survey data is what would fill them.

Time zones for split states come from the National Weather Service (public
domain): `/points` asked once for a point inside each county of AK, AZ, FL, ID,
IN, KS, KY, MI, ND, NE, NV, OR, SD, TN and TX, saved as
`backend/app/data/county_tz.json`.

GBIF and NAS records matched by lake outline, 2026-12-22: a record now goes to
a lake only if it is on the lake's water or within 150 m of its outline (the
outlines `water_shapes.py` stored, ADR 0040); a lake with no outline is still
matched by its box. Before, the box alone decided, and Lake Michigan's box,
which reaches far inland, took the records of Michigan ponds when Indiana was
imported first (13 Michigan lakes lost their only records on the live site).
Re-imported locally from the 2026-12-21 caches (GBIF twice, so records a
neighbour state held by mistake reach their own lake): planner lakes 3,036 to
3,019; Michigan 364 to 374; Florida 33 to 26 (Lake Apopka's one usable record
is 2.7 km off its water; Lake Monroe's and Newnans Lake's are 180–190 m off).

## Rules: who sets them, and their pages

### Every state's fish and wildlife agency — links only

- What: each agency's name and the address of its fishing regulations page
  and fishing licence page, for the 48 jurisdictions FishEye hasn't written
  rules for (`knowledge/jurisdictions.py` `_AGENCIES`). Shown where FishEye
  says "check the agency": Ask's other-state answer, the limits note, OSM
  lake summaries.
- Licence class: not imported content. A name and a URL are facts (rule 3);
  nothing from the pages is copied or shown.
- How collected (2026-10-29): candidate addresses opened one at a time, a
  second apart, with a User-Agent naming FishEye and its contact address;
  pages that refuse scripts (Cloudflare and similar) opened in an ordinary
  browser; a CAPTCHA was never answered. Wrong or moved pages replaced with
  the agency's own page found by search, then opened again.
- Open: Idaho's two pages (idfg.idaho.gov showed a site-wide maintenance
  notice that night); South Carolina links its fishing page, which links the
  rules, because no statewide rules page loaded.
- Refresh: agencies move pages; re-check the list yearly, or when a report
  says a link is dead.

### Bait rules for 43 more states and DC — RESTRICTED (facts + link)

(The last five states followed on 2026-11-16; see the next section.)

- What: each state's rules on what may be used as bait in fresh water (live
  fish, game fish, crayfish, moving bait between waters, releasing it), 2 to
  4 short sentences per state (`knowledge/jurisdictions.py`
  `STATE_BAIT_RULES`), each citing the page read (`species_guides.SOURCES`,
  ids `bait-<code>`). Shown on the bait-rules card and in Ask, only to
  someone who picked or named that state.
- Sources: the agency's own pages (myfwc.com, mdc.mo.gov, maine.gov,
  in.gov, mass.gov, dnr.state.mn.us, dnr.wisconsin.gov, gf.nd.gov,
  wildlife.utah.gov, doee.dc.gov, agfc.com), the state's administrative code
  (Kentucky 301 KAR 1:130, Washington WAC 220-310-070), and for the rest the
  state's official regulations guide on eRegulations (published for the
  agency). Agency and state-code pages are treated as RESTRICTED, like
  TPWD's: facts paraphrased in FishEye's own words, never copied, with the
  link.
- How collected (2026-11-01): one page at a time in a browser, reading only
  the bait passages; nothing stored but the paraphrase and the URL. Search
  results were used only to find pages, never as the source.
- Not written then: Alaska, Delaware, Hawaii (rules found only in PDFs or not
  at all), Montana (2026 regulations PDF too large to read), South Dakota
  (handbook link returns 404). All five were added on 2026-11-16 (below).
- Refresh: bait rules change most years (invasive species, VHS); re-read
  each state's page before each season, and when a state's page says it
  changed.

### Bait rules for the last five states, 2026-11-16 — RESTRICTED (facts + link)

- What: 3 or 4 sentences each for Alaska, Delaware, Hawaii, Montana and South
  Dakota, so every state and DC now has its bait rules. Same rules as above:
  facts in FishEye's own words, each with its page.
- Sources, all official:
  - Alaska: the Alaska Administrative Code on akleg.gov, 5 AAC 75.026 (fish as
    bait; no live fish as bait in fresh water) and 75.055 (live fish), plus
    ADF&G's 2026 Southcentral regional regulations, which restate them "unless
    area regulations state otherwise" (`bait-ak`, `bait-ak-area`).
  - Delaware: 7 DE Admin. Code 3300, Non-Tidal Finfish (3303 hook and line
    only, 3304 restricted trout streams, 3308 stocking and banned species,
    3309 Lake Como), checked against DNREC's current trout page and, for Lake
    Como, the code as LII serves it (`bait-de`, `bait-de-trout`). The archive
    page says it was last updated 2021; the 2023 amendment changed trout-water
    boundaries, not these rules.
  - Hawaii: DAR has no statewide bait rule; the three public fishing areas
    each set theirs (Wahiawā HAR 13-62, Wailua Reservoir 13-65, Kōke‘e 13-64),
    from DAR's own area pages (`bait-hi`, `bait-hi-wailua`, `bait-hi-kokee`).
  - Montana: FWP's 2026 fishing regulations booklet, pages 21-22 (Western),
    47-48 (Central) and 73-74 (Eastern) (`bait-mt`). The eRegulations copy is
    the 2023 booklet and differs (the Western District now bans live
    amphibians, reptiles and crayfish as bait), so it isn't cited.
  - South Dakota: GFP's Non-Commercial Bait Regulations page (`bait-sd`),
    which now opens.
- How collected: HTML pages read one at a time in a browser; the two PDFs
  (Montana's booklet, ADF&G's regional page) read in memory with pypdf, one
  request each, nothing saved. Every sentence was checked against its page's
  text before writing. Chinese added to `zh_bait_rules.json`.
- Alaska and Montana join the states whose bait rules come with every bait
  question (`_LIVE_FISH_LIMITED`): both forbid live fish as bait in most waters.

## Guides, handbook and license rules added 2026-11-01

### State agency fishing pages — RESTRICTED (facts + link)

- What: nine more fish guides (walleye, northern pike, yellow perch, brook,
  brown, golden and cutthroat trout, kokanee, bullheads), handbook topics on
  rigs and jigs, knots, ways to fish, the seasons and ice safety, and who needs
  a fishing license in 42 more states and DC (`knowledge/species_guides.py`,
  `angling_handbook.py`, `state_licenses.py`). Each names its pages in
  `SOURCES`, and each is shown with them.
- Licence class: RESTRICTED. Minnesota DNR ("© 2026 Minnesota DNR"), Missouri
  ("Copyright ©2026 Conservation Commission of Missouri. All Rights Reserved."),
  Pennsylvania ("Copyright © 2026 Commonwealth of Pennsylvania. All rights
  reserved."), Washington ("© 2026 All rights reserved."), Wisconsin DNR, New
  York DEC, and each state's license page. CDFW's `Fishing/Inland` pages are
  under its site terms, as elsewhere in this register.
- Stored: facts and numbers in FishEye's own sentences, with a link. No
  agency's sentences, tables or photos; MDC marks its photos "restricted to MDC
  only" and none is used.
- How collected: pages opened one at a time on 2026-11-01. Where an agency's
  license page couldn't be read (AZ, AR, ID, IL, KS, LA, ME, MI, NC, OH, RI, TN,
  among others), its eRegulations guide was read instead, and some of those pages
  are dated 2022–2025: **re-check these before relying on them**. Prices and dated
  free-fishing days were left out because they go stale.
- Left out because no page could be read: license ages for Massachusetts,
  Minnesota, Nebraska, New Hampshire and New Jersey (added 2026-11-06, see
  below); bait rules for Alaska,
  Delaware, Hawaii, Montana and South Dakota (added 2026-11-16, above). Also left out for want of an agency source: the Carolina rig, the uni
  and FG knots, and fish finders.

### Checked again 2026-11-06: every state's license and bait rules

- Every link in the rules (168 URLs: limits, license and bait pages) was
  fetched once: all answer. Eleven refuse scripts (Michigan, Massachusetts,
  New Hampshire, Kansas, Arizona, Nebraska: 403; Idaho: 503) and open in a
  browser, where they were read.
- Each license age was checked against the text of its cited page. Fixed:
  Colorado's Habitat Stamp is for ages 18 to 64; Hawaii's license starts at 9
  (a minors' rate to 15), seniors free; New Mexico's 70-and-older residents
  get a free license, not no license; Alabama's home-county exemption is for
  ordinary hook and line from the bank; Wyoming's and Utah's notes now say
  only what their page says. Where the agency page carries no age (Alaska,
  Oregon, Utah, West Virginia, Wyoming, Alabama), the source is now the page
  that states it (ADF&G's sport fishing license page, or the state's
  eRegulations license page).
- Added, from pages that now state the age: Massachusetts (15), Minnesota
  (16; non-residents under 16 only with a licensed parent; residents 90+
  exempt), Nebraska (16), New Hampshire (16), New Jersey (16, trout stamp).
  Every state and DC now has a license rule.
- Bait rules: every number and distinctive word in each state's sentences was
  looked for on its source page; the misses were read in context. Fixed:
  Rhode Island's "seines up to 8 ft by 4 ft" is not on its page and was
  removed (the page says nets may take only baitfish, and bans cast nets).
  North Carolina's gear sizes and 200-a-day limit are on its nongame page,
  now cited too (`bait-nc-nongame`). Maine's 16 baitfish species, Kentucky's
  seine and cast-net sizes, Oklahoma's closed lakes and Massachusetts's list
  were confirmed word for word.

## Gear photos, 2026-11-06

### Wikimedia Commons — public domain, CC0 and CC BY only

- What: one photo for 46 of the 52 items on /gear (rods, reels, line, hooks,
  weights, floats, lures, bait, tools), `knowledge/gear_photos.py`. Only the
  file name, a Wikimedia thumbnail URL, the author and the licence are
  stored; the picture is hot-linked with its credit, like the fish photos.
- Licence check: `fish_id_commons.licence_ok` on each file's own
  `LicenseShortName` (public domain, CC0, CC BY; no share-alike, NC or ND), so
  every photo is also usable for training later. Google Images was not used:
  its results carry no licence a commercial product can rely on.
- How chosen: up to 16 search results per item (`gear_cache/`, git-ignored),
  looked at by eye on contact sheets, one picked per item
  (`gear_cache/picks.tsv`, then `python -m app.cli.gear_photos`). Most
  results were wrong (old book scans, maps, cats for "calico"), so nothing is
  picked automatically. One file named no author ("own work"); its uploader
  is credited.
- No open photo found: circle hooks, wire leaders, soft plastic worms,
  lipless crankbaits, a tackle box, a bait bucket. The text still says what
  to look for.

### US Fish and Wildlife Service, US EPA — PD

- What: Clean, Drain, Dry steps (`fws.gov/story/clean-drain-dry`), and who issues
  fish advisories and how to find them (`epa.gov/choose-fish-and-shellfish-wisely`).
  Federal works; credited anyway. Stop Aquatic Hitchhikers (a campaign site, no
  licence stated) is used for facts + link only.

### More gear photos, 2026-11-10

Every item on `/gear` now has its own photo, and no photo is used twice
(`tests/test_gear.py`). Commons had no good picture of some things. Each photo
was looked at by eye against its card; shop and catalogue photos were not used,
because they are the seller's copyright.

Flickr, CC BY 2.0 (licence read from the photo's page, title and author shown
beside the photo). Resized; `leader-wire` was turned upright. Kept in
`frontend/public/gear-photos/`:

- `leader-wire`: "wobbler med tafs" by Fiske 2012, https://www.flickr.com/photos/sportfiskeakademin2012/8028982344/
- `line-mono`: "Shur Strike fishing line" by Mark Morgan Trinidad, https://www.flickr.com/photos/markmorgantrinidad/5126907049/
- `bobber`: "Fishing Bobber in Concrete" by Steve Snodgrass, https://www.flickr.com/photos/stevensnodgrass/5490362799/
- `tool-tackle-box`: "Lure Selection" by Podknox, https://www.flickr.com/photos/wapster/2540046676/
- `tool-bucket`: "Alive or Dead?" by jo9ce4line0, https://www.flickr.com/photos/jo9ce4line0/3281395956/
- `tool-stringer`: "Stringer of Fish" by Richard Elzey, https://www.flickr.com/photos/elzey/6556540231/
- `swivel`: "Swivels and bomb" by zimpenfish, https://www.flickr.com/photos/zimpenfish/3288356589/

Close crops of whole Commons photos, kept in the same folder:

- `hook-treble`: from `File:Ein goldener Blinker.jpg`, CC0, Danndorfer1914.
- `sinker-egg`: from `File:Fishing weights smaller sizes.jpg`, CC0.
- `bait-cut`: from `File:Preparing bait for salmon trolling.jpg`, public domain,
  NOAA Photo Library (Historic Fisheries Collection, fish5726).

Added from Commons and hot-linked: `File:Circle-hook.jpg`, `File:ストレートワーム.jpg`,
`File:バイブレーション.jpg` (public domain), `File:Shimano Corsair CS 400 fishing reel
20200613 001.jpg` and `File:Zwei Twister.jpg` (CC0).

### Gear photos kept by FishEye, 2026-11-16

The Commons photos were hot-linked from Wikimedia until the owner saw blank
tiles on /gear on a phone. All 52 now live in `frontend/public/gear-photos/`
with a 500px copy in `/500`: `python -m app.cli.gear_photos --fetch`
downloaded the 42 Commons files' 960px thumbnails (or the original where it
is smaller) once, one request a second with FishEye's User-Agent. The two
PNGs were saved as JPEG on white. Licences allow copying with credit (public
domain, CC0, CC BY); each photo keeps its author, licence and link to its
Commons page beside it. The fish photos are still hot-linked (ADR 0015).

## Fish photo gate: training photos, 2026-11-10

`models/fish-id/gate.npz` (ADR 0053) was fitted on the fish training photos
below, on photos with no fish already collected for the gear camera (Open
Images, PD12M, YFCC100M, CommonCatalog and Commons, listed under the next
heading), and on about 1,000 more photos with no fish and 31 of people with
their catch, found for this gate on Wikimedia Commons and on Flickr through
Openverse. All are PD, CC0 or CC BY. Their creators are in
`models/fish-id/GATE_CREDITS.json`. It also used screenshots of FishEye and
synthetic screens made by `tools/fish_gate/make_screens.py` from FishEye's own
text. Only the weights ship. Another 431 open-licence photos from Commons and
31 more catches were used only to test it, and are not kept in the repository.
Refitted 2026-11-19 with the same photos with no fish and every fish training
photo of 2026-11-18, sea fish included (ADR 0063).

Since 2026-11-21 the gate shipped is BioCLIP 2.5's (ADR 0066), fitted on the
Open Images fish and the Commons photos above, the Commons catches, and the
same photos with no fish, less two sets. The 61 Open Images photos verified as
showing a fish no longer count as not-fish. And the 101 Flickr photos found
through Openverse (47 catches, 54 with no fish) are not fitted on: they were
fetched from Flickr's own servers by a script, which Flickr's terms forbid
(see "Not used"). They are only measured on. 7 gear photos whose credit could
not be found again are left out too. `GATE_CREDITS.json` lists everyone whose
photo it was fitted on: 4,039 fish photos and 5,314 with no fish.

## Gear photo recognition: training photos, 2026-11-06

Photos used only to fit and test a gear recogniser (no photo is shown in the
app or kept in the repo; all sit in `backend/gear_cache/`, git-ignored). The
credit for each one is kept beside it, for a training-credits file shipped
with any model fitted on them (as `models/fish-id/TRAINING_CREDITS.json`).

### Open Images V7 (Google) — annotations CC BY 4.0, images CC BY 2.0

- Terms (storage.googleapis.com/openimages/web/factsfigures_v7.html):
  annotations "licensed by Google LLC under CC BY 4.0"; the images "are
  listed as having a CC BY 2.0 license", and Google asks users to "verify the
  license for each image yourself".
- What: photos with a gear label (Fishing rod, reel, lure, hook, float,
  sinker, bait, spoon lure, surface lure, spinnerbait, tackle box, tackle,
  fly fishing): human-verified yes, or a machine label of 0.8 or more; photos
  humans checked and found no gear in (hard negatives); and a sample of
  validation/test photos with no gear label (plain negatives).
- How: the label files and the image lists are read from the dataset's own
  bucket (the 2.5 GB train list is streamed, never saved); only rows whose
  `License` is exactly CC BY 2.0 are kept, with author, Flickr page and
  rotation (`gear_cache/oi/meta.csv`). Photos come from the dataset's public
  mirror on S3 (the one its downloader uses), one at a time, 1 s apart,
  shrunk to 640 px. Nothing is fetched from Flickr, so the photos the
  mirror lacks (it holds the 1.9M with boxes, not all 9M: about a third of
  those wanted) are left out.
- Labels checked by eye on 122 test photos (2026-11-07): the yeses from the
  Crowdsource app (`crowdsource-verification`) were wrong 35 times in 35 for
  Fishing rod (horses, a bus, a conference), so they are not used; the
  raters' `verification` and machine labels of 0.8 or more were right.
  `/m/02wg8` "Tackle" is the sports tackle (40 in 40 were football or rugby):
  those photos count as not gear. What is left of Open Images is mostly
  rods (about 280 trusted gear photos) and several thousand not-gear photos.

### Wikimedia Commons categories — public domain, CC0 and CC BY only

- What: files in Commons' gear categories (Fishing lure, reels, rods,
  floats, hooks, line, weights, bait, ice fishing equipment, swivels) and
  their direct subcategories, skipping heraldry, archaeology and museums.
- Licence check: `fish_id_commons.licence_ok` on each file (no SA, NC, ND).
  500 px thumbnails through the API, 1 s apart (`gear_cache/commons_cat/`).
- 1,136 files kept of 1,951 listed. Left out of training: museum stone
  weights, glass net floats, longlines, knot diagrams and shacks (by
  category), and drawings, engravings and catch shots (by a two-model photo
  check, ADR 0048).

### More gear photos found by their text, 2026-11-07

Four open catalogues were searched by their titles, tags and captions only
(`backend/tools/gear_id/scan_catalogs.py`, the names in `keywords.py`: 52
items, about 2,600 names in 13 languages, ambiguous words counted only next
to a fishing word). The photos found were downloaded at 640 px and every one
checked by eye before training (`fetch_candidates.py`, `handcheck.py`); a
first look at 299 of them found most text matches were not gear (a French
"ambassadeur", a dance called the jitterbug, "bobber" motorcycles), which is
why nothing is used on its text alone.

- **PD12M** (Spawning, `huggingface.co/datasets/Spawning/PD12M`, images on
  AWS `s3://pd12m`) — PD / CC0. The dataset is CDLA-Permissive-2.0; every
  image is listed as carrying a Public Domain Mark or CC0, sources include
  Wikimedia Commons, Smithsonian and Europeana; the maintainers ask users to
  verify licensing for their use. The 2.3 GB caption parquet was read; no
  copy kept.
- **YFCC100M, the OpenAI CLIP subset's metadata**
  (`huggingface.co/datasets/dalle-mini/YFCC100M_OpenAI_subset`), images from
  the AWS Open Data copy `s3://multimedia-commons/data/images/` — only rows
  whose licence is "Attribution License" (CC BY 2.0): about 15% of the
  subset. Non-commercial, ShareAlike and NoDerivs rows were counted, not used.
- **CommonCatalog CC-BY** (`huggingface.co/datasets/common-canvas/commoncatalog-cc-by`,
  card: cc-by-4.0; every row's own licence "Attribution License", CC BY 2.0):
  every CC BY photo of YFCC100M (14.6M) with the image inside the parquet.
  Only the text columns were read (about 6 GB); a found photo's bytes are
  read straight out of its page (`cc_images.py`, about 1 MB each).
- **Smithsonian Open Access** (`registry.opendata.aws/smithsonian-open-access`,
  CC0) — NMAH, NMAI, NMNH Anthropology, Cooper Hewitt, Postal: objects whose
  image's `usage.access` is CC0. Images from `ids.si.edu`, one a second. Most
  matching objects (10,000 of 10,100) have no CC0 image.

Each photo keeps its licence, author and page in
`gear_cache/open2/candidates.json`, for the model's training credits. See
"Needs human review" 12.

### What the model was fitted on, and its credits

`models/gear-id/TRAINING_CREDITS.json` lists all 1,982 training photos
(Open Images and Commons) with author, licence and page; it ships with the
model, like the fish model's. The camera reads a visitor's photo and keeps
nothing (privacy page). The model itself is Meta's PE-Core (Apache 2.0,
`timm/PE-Core-L-14-336` at a fixed revision, in `SOURCE.json`).

## Beginner questions from forums (QUESTIONS ONLY), 2026-11-08

Since 2026-11-08 the data-sourcing skill has a QUESTIONS ONLY class (the
user's decision): forum posts may be read to learn which questions beginners
ask. Only a paraphrase of each question is stored, as a test question for
Ask; never a post's words, answers, photos, user names or links. Answers come
from the guides. Claude reads one page at a time with the app's browser and
stops wherever robots.txt, a bot check or the tool says no. Each forum was
checked on 2026-11-08 as follows:

| Forum | robots.txt / access | Terms | Claude may read |
|---|---|---|---|
| BD Outdoors (Bloodydecks) forums, bdoutdoors.com/forums | `User-agent: *` disallows only cron and admin paths | https://www.bdoutdoors.com/forums/help/terms/: posters grant the site a licence "to use, publish, or re-publish your Content in connection with the Service" and "retain copyright"; nothing on crawling or AI | Yes: questions only |
| Reddit | the app's browser and the fetch tool both refuse reddit.com and redditinc.com | not read (blocked) | No; the user may read by hand and send questions |
| Texas Fishing Forum, GON forum (Georgia), Lake-Link, IceShanty | Cloudflare-managed: `Content-Signal: search=yes,ai-train=no,use=reference`; ClaudeBot, anthropic-ai and Claude-Web disallowed | not read | No (they turn away Anthropic's agents); by hand only |
| 2Cool Fishing, Ohio Game Fishing, Walleye Central | robots.txt sends AI agents to TollBit (pay per crawl) | not read | No; by hand only |
| BassResource forums | Cloudflare bot check (403, "Just a moment...") | not read | No (no bypassing bot checks); by hand only |
| The Great Outdoors Stack Exchange | posts CC BY-SA (help/licensing); robots.txt answers the app's browser with HTTP 418 and `Disallow: /` | Stack Overflow Public Network Terms, updated 2025-11-13; the data dump needs an account and a box ticked that it won't be used for LLM training | No by tool; the user may download the dump (questions only) |
| Xiaohongshu (小红书), Zhihu (知乎) | `User-agent: *` / `Disallow: /` | not read | No, by tool or by hand |
| Baidu Tieba (百度贴吧) | no rule for `*` (named search engines only) | https://tieba.baidu.com/tb/eula.html 8.2: without Baidu's consent its content and data may not be rewritten for publication or used for any commercial purpose | No, not even by hand (commercial use forbidden) |
| Douban groups (豆瓣小组) | `*` disallows search and /forum/, not group topics | https://accounts.douban.com/passport/agreement (updated 2026-07-02): no clause on crawling found; groups may switch on anti-copying, many need a login | Not tried; a group that needs a login is out |
| 钓鱼人 diaoyur.com, 钓鱼之家 diaoyu123.com | allowed | article sites (the site's own writing, all rights reserved), not forums | Not a forum: nothing to take |
| Yahoo! Chiebukuro (Japan) | ClaudeBot disallowed `/` | not read | No |
| Naver KnowledgeiN (Korea) | the app's browser refuses kin.naver.com | not read | No |
| 인낚 innak.kr (Korean sea fishing) | no rule for `*` | https://www.innak.kr/bbs/page.php?hid=provision article 7: a post's copyright belongs to its poster | Yes: questions only (sea fishing; little overlap) |
| Fishraider (now community.deckee.com), Maggotdrowning (UK) | Cloudflare-managed; ClaudeBot, anthropic-ai, Claude-Web disallowed | not read | No; by hand only |
| Ausfish (Australia) | Cloudflare bot check (403) | not read | No; by hand only |
| Anglerboard (Germany) | `*` allowed except posts/attachments/account paths | https://www.anglerboard.de/help/terms/: posts belong to their authors, the site gets a licence; nothing on crawling or AI | Yes: questions only (German waters and rules; technique questions overlap) |

BD Outdoors' sections lean to California saltwater; the bass club and the
CDFW Q&A board hold some beginner and California rule questions, roughly a
few per page of 25 threads (looked at once, 2026-11-08).

Read on 2026-11-08, one page at a time: BD Outdoors Fishing Tips p.1, Bass
Fishing Club p.1–2, CDFW Q&A p.1 and the first post of three threads;
Anglerboard "Angeln Allgemein" p.1 and "Raubfischangeln" p.1 (thread titles
only). Kept: 18 questions, each paraphrased (three of them are in
`eval/rag_cases.BEGINNER_CASES`, marked "paraphrased from a forum"). No
post's words, user name, link or photo is stored (docs/adr/0049).

Second pass, later on 2026-11-08 (robots.txt read again first: unchanged
on both forums). Read one page at a time, 5 s apart, thread titles only:
BD Outdoors Fishing Tips p.2–4, Bass Fishing Club p.3–5, CDFW Q&A p.2–3,
Kayak Fishing p.1, Fly Fishing p.1, Fishing and Hunting Cooking Recipes p.1,
Fishing Reels p.1, Fishing Reel Repair Tutorials p.1, Fishing Chit Chat p.1
(13 pages); Anglerboard Junganglerfragen (young and new anglers' questions)
p.1–3, Forellenangeln p.1, Montagen (Friedfisch) p.1, Rezepte p.1, Angeln
Allgemein p.2 (8 pages). Kept: 70 questions, each paraphrased in our own
words as a US freshwater beginner would ask it; saltwater trips,
tournaments, boats, hunting and German law were skipped. 14 of them are in
`BEGINNER_CASES` ("paraphrased from a forum"). What they found missing was
written from the booklets above and from the US Food and Drug
Administration's "Selecting and serving fresh and frozen seafood safely"
(`fda-seafood`, a federal work, PD): telling fresh fish from spoiled, and
what to wear (docs/adr/0049, addendum).

### Beginner topics, 2026-11-08 — RESTRICTED (facts + link) and PD

- What: the handbook cards on bites and hooksets, playing and landing a
  fish, a swallowed hook, no bites, stolen bait, snags, line twist, manners,
  kids, lightning, heat and cold water, and rod length
  (`knowledge/angling_handbook.py`, docs/adr/0049). Sources in
  `species_guides.SOURCES`: `mdc-tips`, `mdc-ethics`, `mdc-rigging`,
  `mdc-gear` (Missouri Department of Conservation), `utah-learn` (Utah DWR
  blog, 2023), `nydec-kids` (New York DEC), `pfbc-start` (Pennsylvania Fish &
  Boat Commission): state agencies, RESTRICTED, used as facts in our own
  words with a link. `nws-lightning`, `nws-heat`, `nws-coldwater` (National
  Weather Service) and `usfws-tips` (USFWS Northeast, on Medium): federal
  works, PD, credited anyway.
- Limits cards: one per state, `rule-limits-xx`, citing the agency's own
  size and bag limits page (`Jurisdiction.limits_url`; source ids
  `tpwd-limits`, `garegs-limits`, `cdfw-limits` and `limits-xx`). Only where
  the numbers are is stated, never the numbers.
- Not usable this time: Take Me Fishing answered the browser with 403;
  Idaho Fish and Game's site was down for maintenance; the agency guides on
  reel care and line replacement found were PDFs, not opened. Those topics
  stay unwritten. (Written later the same day from the booklets below.)

## Fishing-education booklets (PDF), 2026-11-08 — RESTRICTED (facts + link)

At the product owner's request, free learn-to-fish booklets published by
state fish and wildlife agencies were downloaded and read, to fill what the
beginner questions found missing (docs/adr/0050). Only official agency
copies were fetched, never a third-party mirror (Scribd, infobooks.org).
`robots.txt` was read on every host first: none disallows these files, and
none names Claude's crawlers or carries a Content-Signal line. One request
at a time, 5 s apart, User-Agent `FishEye-learning/1.0` with the project's
contact address.

The files are kept in `docs/learn-material/` (git-ignored, never committed:
they are the agencies' copyright), with `sources.tsv` there listing each
file's URL, retrieval date, size and SHA-256. 26 PDFs, about 106 MB.

| Source id | Booklet | Terms on the document |
|---|---|---|
| `tpwd-gear-care` | TPWD Angler Education: Fishing gear maintenance and repair | none stated; TPWD is RESTRICTED (above) |
| `tpwd-tips-beginners` | TPWD: Fishing tips for beginners (2020) | "© 2020 TPWD" |
| `tpwd-trout-tips` | TPWD: Winter trout stocking program, angling tips (2010) | "© 2010 TPWD" |
| `tpwd-ae-guide` | TPWD: Angler Education instructor guide (June 2022) | TPWD |
| `nydec-guide` | NYSDEC: I FISH NY Beginners' Guide to Freshwater Fishing (88 pp.) | none stated; its black-spot box is "Reprinted with permission of the New York State Department of Health" |
| `nydec-trout-synthetic` | NYSDEC: I FISH NY Guide to Trout Fishing with Synthetic Bait | none stated |
| `mndnr-minnaqua-safety`, `-tackle`, `-eating` | Minnesota DNR, MinnAqua Leader's Guide, lessons 6:1, 5:4 and 6:5 | "Copyright ©2010, State of Minnesota, Department of Natural Resources" |
| `odwc-fits` | Oklahoma DWC: Fishing in the Schools manual (2025) | "Copyright ©2026 by the Oklahoma Department of Wildlife Conservation. Reproduction in whole or part without permission is prohibited." |

- Downloaded, searched for the missing topics and skimmed, but not cited:
  the rest of the TPWD set (beginner's guide in English and Spanish, fly
  fishing for students), NYSDEC's basics sheet, panfish and stream-trout
  sheets, MinnAqua lessons 5:1, 5:2, 5:5, 6:3, the chapter introductions
  and glossary, and Wisconsin DNR's "Fishing for Dinner" instructor guide:
  what they cover the handbook already had, or it is about teaching a class
  rather than fishing. They are not read cover to cover.
- Kentucky's "Basic Fishing" (fw.ky.gov, the 2010 "state free" edition also
  posted by New Jersey) was read but **not cited**: it says "This material
  is intended to be used by not-for-profit organizations." Every fact taken
  from it is in one of the booklets above as well, and cited from there
  (Needs human review 15).
- What was written (`knowledge/angling_handbook.py`, docs/adr/0050): looking
  after a rod, reel and tackle; changing line; a push-button reel that won't
  cast; a hook in your skin; black spots in a fillet; lead sinkers; trimming
  a fillet; stocked rainbow trout; and a sentence each in Snags, Line twist,
  Keeping your catch, Rod power, Setting the drag, Is it a bite and Best
  time of day. Facts in our own words, never the booklets' sentences, tables
  or drawings; numbers only where a booklet gives them (line weights, a
  ⅛ oz sinker, 100 yards), never a figure that didn't survive text
  extraction (New York's lead-sinker weight).
- Still unwritten: why some fish taste muddy. No booklet says, and the
  sources found on it are about farmed fish.

## Question library, 2026-11-09

494 questions with English and Chinese answers, in
`backend/app/knowledge/qa_library.json` (docs/adr/0051). What each rests on:

- **The questions** are new wording, written from theme-level reading of an
  archive of two Reddit communities the product owner supplied (QUESTIONS
  ONLY): r/Fishing_Gear, 2015-04 to 2022-12, and r/FishingForBeginners,
  2015-07 to 2022-12. No post text, user name or link to a post is stored.
- **The answers** were written without opening those posts, and no answer's
  English shares more than 7 words in a row with any of the 111,056 archived
  submissions, or with the PDFs read for it. Each has a `basis`: `guide`
  (FishEye's guides and handbook), `official`, `maker`, or `general`.
- **`general` (230 answers)** is general fishing knowledge with no published
  source checked. The product owner decided on 2026-11-09 that these may be
  included. They are labelled on the page and in Ask.
- **Forum answers are not a source.** No forum is cited or named here, and no
  post text is kept. 35 answers also draw on forum and article-site reading,
  done through search summaries. On 2026-11-10 the product owner decided that
  the objective rules among those points (how gear works, how to test, fix or
  use it) are general knowledge, so they are written in FishEye's own words.
  Preferences, and claims about one brand that could not be confirmed, were
  left out.
- **Pages cited** are in `backend/app/knowledge/qa_sources.json` and on
  `/sources#questions`. State agency pages and tackle makers' pages are
  RESTRICTED: facts in our own words, with the link.

Booklets read for it, as facts + link (the files are not in this repository):

| Source | URL | Class and basis |
|---|---|---|
| Handling Your Catch, Cornell / New York Sea Grant, 1986 | https://repository.library.noaa.gov/view/noaa/35462/noaa_35462_DS1.pdf | PD: the NOAA library page says "Public Domain"; no notice in the file |
| Fishing Is Fun for Everyone, USFWS | https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=28814&inline | Federal publication; its photos are credited and not used |
| After the Catch, CDFW | https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=28754&inline | PD under CDFW's Conditions of Use |
| Fishing exam catalogue, Sachsen-Anhalt | https://fischerpruefung.sachsen-anhalt.de/api/exam/question/export | Questions reusable under § 5 Abs. 2 UrhG, unaltered and with the source; only facts are used |
| Beginner's Guide to Fishing, South Carolina DNR | https://www.dnr.sc.gov/aquaticed/pdf/FishingGuide.pdf | RESTRICTED: site footer "All rights reserved" |
| Beginner's Guide to Saltwater Fishing, South Carolina DNR | https://www.dnr.sc.gov/fish/pdf/BeginnerguidetoSWfishing.pdf | RESTRICTED: as above |
| Lure, Shore, Bass and Pike Angling in Ireland, Inland Fisheries Ireland | https://www.fisheriesireland.ie/ | RESTRICTED: notice in each file; maps and photos not used |
| Getting Hooked, Inland Fisheries Ireland | https://www.fisheriesireland.ie/sites/default/files/2021-11/getting-hooked-fishing-handbook.pdf | RESTRICTED: no statement in the file |
| Fishing Is Simple Handbook, Future Fisherman Foundation | https://nrm.dfg.ca.gov/FileHandler.ashx?DocumentID=28748&inline | RESTRICTED: third-party work on CDFW's site, no statement in the file |
| CARE workbook, Connecticut DEEP | https://portal.ct.gov/-/media/deep/fishing/care/care2015workbookpdf.pdf | RESTRICTED: no statement in the file |
| CATCH student workbook, North Carolina WRC | https://ncwildlife.gov/catch-student-handbook/download | RESTRICTED: no statement in the file |
| Knot-Tying Guide, Illinois DNR | https://dnr.illinois.gov/content/dam/soi/en/web/dnr/publications/documents/00000150.pdf | RESTRICTED: no statement in the file |
| Sportfishing manual, University of Wyoming 4-H | https://4-h.ksu.edu/projects/natural-resources/sport-fishing/docs/sportfishing%20manual.pdf | RESTRICTED: no statement in the file |

## Snags and tying back on, 2026-11-17 — PD and RESTRICTED (facts + link)

The owner asked how to tell what a hook is caught on, what to do, when to
cut the line, and how to tie back on, with drawings. The handbook's snag
card was rewritten and a card on tying back on added
(`knowledge/angling_handbook.py`: `trouble-snags`, `trouble-retie`). Every
page below was opened once, its terms and `robots.txt` read first; facts are
in our own words, with the link in `SOURCES`.

| Source id | Page | Class and basis |
|---|---|---|
| `usfs-wildlife-hook` | US Forest Service, Umpqua NF, "Let wildlife off the hook" (updated 2025-03-14) | PD: a federal work. Break the line by pulling, rod pointed at the snag, rather than cutting it at the reel: it parts near the snag and leaves less line behind. |
| `noaa-fishing-responsibly` | NOAA Marine Debris Program blog, "Enjoy fishing, responsibly!" (2017) | PD: a federal work; the program's disclaimer says its information "may be distributed or copied". If you must cut, cut as close to the snag as you can. |
| `butler-eagle-snags` | Butler Eagle, Jeff Knapp, "Preventing lures from snagging equates to fine fishing" (2015-11-28) | RESTRICTED: "© The Butler Eagle", no terms page; `robots.txt` allows the article. Light pressure tells a fish from a snag; plucking the line between the reel and the first guide. |
| `mndnr-minnaqua-casting` | Minnesota DNR, MinnAqua lesson 5:2 (PDF, in `docs/learn-material/`) | RESTRICTED, as the other MinnAqua lessons above: the same steps work on rocks, logs and water plants. |
| `tpwd-beginning-angler` | TPWD, "A basic guide for the beginning angler" (PDF, in `docs/learn-material/`) | RESTRICTED (TPWD, above): jiggle the line back and forth and side to side. Downloaded 2026-11-08 and first cited now. |

Also cited, already in the register: `mdc-tips`, `mndnr-minnaqua-safety`,
`mndnr-minnaqua-tackle`, `nydec-guide`, `nydec-kids`, `usfws-tips`,
`zebco-knots`, `pfbc-knots`.

Not used, and why (the facts on telling weeds from rock by feel were in
none of the usable pages, so the card says the same steps work for all):

- **MeatEater** ("Snag solutions"): its terms forbid any "robot" or "spider"
  and commercial use without consent. FORBIDDEN. The article was opened
  once before its terms were checked; nothing from it is used.
- **Outdoor Life** (Recurrent Ventures) and **Sports Illustrated** (Minute
  Media): terms forbid robots and crawlers. Not opened.
- **FishUSA**: terms say no commercial use "of any of the information" on
  the site. NC; not used.
- **Discover Boating** (NMMA): no terms of its own; NMMA's legal page limits
  use to "personal, non-commercial informational purposes". Not used
  (Needs human review if it is ever wanted).
- **Wired2Fish**, **NSW DPI**, **Kayak Angler**, **Nebraska Game and Parks
  magazine**: refused automated access (403). Not used.

## Weather on catches, 2026-11-19

### National Weather Service API (api.weather.gov) — PD

Used for: the weather when a catch was made (ADR 0064,
`services/catch_weather.py`), from the hourly reports of the airport station
nearest the catch, and the station list itself
(`tools/weather/nws_stations.py` -> `app/data/nws_stations.json`: 2,694
stations, ids and positions only). The map's forecast already used the same
API (`services/weather_adapter.py`).

- Terms: "All of the information presented via the API is intended to be
  open data, free to use for any purpose." and "As a public service of the
  United States Government, we do not charge any fees for the usage of this
  service, although there are reasonable rate limits in place"
  (https://www.weather.gov/documentation/services-web-api, read 2026-11-19).
  "The information on National Weather Service (NWS) Web pages are in the
  public domain, unless specifically noted otherwise"
  (https://www.weather.gov/disclaimer).
- Retention: "only 7 days of observations are retained for weather
  stations" (same page). Checked: 6 days back answered, 8 days back didn't.
- Client: one request at a time, a User-Agent with the contact address. A
  lookup sends a station id and a time window, never the catch's spot (the
  nearest station is found on FishEye's server).
- Credit: "National Weather Service" beside a looked-up report on the
  catch's page, and in the analysis page's notes.

### NOAA NCEI global hourly (ISD) and GHCNh — PD, not used

Checked 2026-11-19 for catches older than 7 days: NCEI's data service
(`access/services/data/v1?dataset=global-hourly`) returned no 2026 reports
for any station tried; GHCNh (`oa/global-historical-climatology-network/hourly`)
is current but one file per station per year (32 MB for Austin Camp Mabry).
Not used; the place to start if older catches should get weather too.

## Not used

- **Open-Meteo**: "You may only use the free API services for
  non-commercial purposes." (https://open-meteo.com/en/terms, read
  2026-11-19, when looking for weather on catches).
- **Flickr API**: no longer free for this use; Open Images already holds the
  Flickr photos that were CC BY, with their credits.
- **Flickr itself, for training photos** (2026-11-21): its Terms of Service
  forbid "scraping or otherwise using any data mining, robots or similar data
  gathering or extraction methods on or in connection with the Services"
  (https://www.flickr.com/help/terms). Logging in changes nothing. Openverse,
  which indexes Flickr's open-licence photos, says "You must not scrape the
  content in the Openverse catalog" and asks users to respect "the terms and
  conditions of platforms hosting CC-licensed works"
  (https://docs.openverse.org/terms_of_service.html); its anonymous limits
  are 200 searches and 1,000 thumbnails a day. Flickr photos come only through
  datasets that hold their own copies (Open Images, YFCC100M on AWS,
  CommonCatalog on Hugging Face).
- **The Census Bureau's Data API**: since at least 2026-11-21 every call
  needs a registered key (a request without one is sent to `missing_key.html`).
  Its downloadable files are used instead.
- **ImageNet**: its terms allow non-commercial research only.
- **Objects365, V3Det**: the annotations are CC BY 4.0, but the images keep
  their original Flickr terms and no per-image licence is given.
- **Google, Baidu and Bing image search; Taobao, JD, Xiaohongshu and Amazon
  product photos**: no licence a commercial product can rely on, and most of
  those sites' terms forbid scraping.
- **CDFW BIOS ds583 and ds2880**: marked "CDFW staff only". FORBIDDEN.
- **dbw.parks.ca.gov** (California boating facilities): its terms forbid
  spiders and commercial use. FORBIDDEN.
- **Commercial fishing books** ("Fishing for Dummies", "The Complete Idiot's
  Guide to Fishing Basics" and the like, which the New York guide
  recommends): not free, and a free PDF of one online is a pirated copy. Not
  downloaded.

## Needs human review

0. **iNaturalist's Terms of Use and the fish photos fetched through GBIF**
   **(what ships, resolved 2026-11-21: ADR 0066 fits nothing on them; still
   open: measuring on them, and the iNaturalist photos in BioCLIP's own
   training, released by Imageomics under MIT)**
   (raised 2026-11-19). The Terms, as a forum moderator quotes them:
   "Prohibited Use for Commercial AI Training. Users may not use any
   iNaturalist data for training artificial intelligence, machine learning
   models, large language models, or similar networks, algorithms, or
   systems for commercial purposes."
   (https://forum.inaturalist.org/t/can-i-use-inaturalist-aws-open-data-to-train-commercial-ai-model/77663,
   2026-04-11; the Terms page itself is behind a bot check). Each photo's own
   licence (CC0, CC BY) allows commercial use, and ours came through GBIF
   from iNaturalist's AWS open-data bucket; whether the Terms reach data
   obtained that way is disputed in that thread, and staff hadn't answered
   the asker after a month of emails. The shipped fish head and gate were
   fitted on 25,567 such photos (above). Until iNaturalist answers in
   writing or a lawyer has read it: no more iNaturalist photos for training.
   Measured the same day: BioCLIP 2.5 with no head (its own text vectors,
   nothing learned from these photos) named the fish on 2,706 test photos
   uploaded from March 2026 better than the shipped check (83.5% vs 77.3%;
   guide species 84.7% vs 81.4%), so a check without them is in reach.
1. **Geofabrik `robots.txt`** disallows `*.osm.pbf`, while the site offers the
   files for free download and states "You may use the data for any purpose".
   Read as a crawler rule; confirm.
2. **CDFW California Lakes**: the skill's catalogue calls it "CDFW site terms:
   public domain"; the dataset itself says CC BY 4.0. Treated as CC BY 4.0
   (the stricter reading), credited as BIOS asks.
3. **TPWD and Georgia WRD**: facts + link is the conservative reading of an
   all-rights-reserved policy. Before charging for the app, ask both agencies
   in writing (TPWD: Communications Division, per its copyright policy).
4. **ShareLunker CSV**: the export carries angler names; FishEye never stores
   them, but the raw export is personal data. Confirm that downloading it at
   all (then discarding the names) is acceptable.
5. **PAD-US via the feature service** rather than the ScienceBase download:
   same publisher and licence; the service's version is not stated (updated
   2026-07, consistent with 4.1).
6. **TPWD water bodies 0312 "Gordon" and 2038 "Bullfrog Pond"**: since the
   2026-10-27 import two Texas lakes carry each name, and the records give no
   county, so they are unmatched (9 facts). Which water TPWD means needs a
   person (`reports/import-2026-10-27.md`).
7. **The photo check's classifier head is fitted on CC BY 4.0 photos.** CC
   BY allows commercial adaptation with credit; the credit is
   `models/fish-id/TRAINING_CREDITS.json`, shipped with the model. Confirm that
   a credits file (and, before launch, a credits page linking it) is the
   attribution the licence asks for, or refit on the CC0 photos alone.
8. **Fishbrain** (named by the product owner as the model for catches) is
   FORBIDDEN as a source: nothing of it is used, only the idea of pinning a
   catch with a photo.
9. **Open Images photos are CC BY 2.0 as listed, not as checked one by one.**
   Google lists each photo's licence but asks users to verify it; checking
   on Flickr would need its API. A model fitted on them ships their credits.
   Confirm that the listed licence plus a credits file is enough.
10. **Roboflow Universe "CC BY 4.0" fishing sets**: whoever uploaded them
    chose the licence, and nothing shows they held the rights to the photos;
    most are screenshots from fishing video games. Not used.
11. **Not used yet, look open**: COCO/LVIS photos whose own licence is CC BY,
    "no known copyright restrictions" or a US government work (LVIS has a
    fishing-rod class). Check each before use. (Smithsonian Open Access is
    used since 2026-11-07, above.)
12. **YFCC100M's metadata terms were not read.** Both Flickr sources above
    are built on YFCC100M, whose metadata Yahoo released under its Webscope
    agreement; the Webscope site no longer answers (2026-11-07), and the
    dataset's own page says use is "subject to the relevant Webscope License
    Agreement" without quoting it. The photos themselves are each CC BY 2.0
    as chosen by their authors, and only those are used, with credits.
    Confirm before shipping a model fitted on them.
13. **Not used, for their terms**: Unsplash Lite (training allowed for
    "internal business purposes" only; whether a public app counts is
    unclear), Pexels API (forbids building ML datasets), Pixabay API (forbids
    systematic mass downloads), Amazon Berkeley Objects (CC BY-NC), JD
    Products-10K and Alibaba AliProducts (research only), Wukong and other
    web-scraped Chinese image-text sets (no image rights), CSDN/GitHub
    "fishing" datasets (paid, and of anglers, not gear).
14. **Reddit's own terms were not read** (2026-11-08): both tools refuse its
    domains. Under QUESTIONS ONLY nothing of Reddit's is stored but a
    question in our words, and only a person reads it; confirm that this
    reading of its User Agreement is acceptable before launch.
15. **The state fishing booklets are used as facts + link** (2026-11-08).
    Oklahoma's manual says reproduction without permission is prohibited,
    and Minnesota's guide is copyright the State; nothing is reproduced,
    only facts in our own words, as for any RESTRICTED source. Kentucky's
    "Basic Fishing" says it is "intended to be used by not-for-profit
    organizations"; read as being about handing out the booklet, but to be
    safe it is not cited and nothing rests on it alone. Confirm both
    readings before charging for the app.
16. **The question library's questions come from a Reddit archive** the
    product owner supplied. Only new wording is stored, as under QUESTIONS
    ONLY, but the archive's licence was never confirmed and Reddit's terms
    remain unread (see 14). Confirm this before charging for the app.
17. **230 answers in the question library are general knowledge** that no
    expert has reviewed. They are labelled; review them, safety-related ones
    first. 33 of them include points first met in forum reading.
18. **NOAA's Public Fishing Access Site Register** (2026-11-18): public
    information by NOAA Fisheries' own policy, but reachable only through the
    Site Register app's "Guest Login", whose page carries the US government
    system-use banner (using it is consent to monitoring). Using the guest
    login and its CSV export needs the owner's go-ahead.
