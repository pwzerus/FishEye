# Pennsylvania (PA): data sources for the trip planner

Researched 2026-12-18. Phase 1 only: terms, metadata and description pages were read;
nothing was downloaded in bulk, nothing was imported. Row counts come from single
`returnCountOnly` / `returnDistinctValues` queries against the PFBC ArcGIS REST services
(one request at a time, 2 s apart), and one or two sample rows per layer were looked at
to see field formats. GBIF and USGS NAS counts come from `limit=0` / `limit=1` queries.

Local database today (read-only check, `fishpilot_dev.db`): 1,659 PA waterbodies from
OSM (413 lake, 485 pond, 761 reservoir; 1,182 of at least 0.04 km²), 335 OSM access
points on 142 of them (311 boat ramps, 21 bank, 3 piers). No PAD-US, no species, no
stocking for PA yet.

## The terms that decide everything

1. **PFBC GIS data, "Use Constraints"** — the same text on every Pennsylvania Fish and
   Boat Commission (PFBC) layer checked: the ArcGIS item records (`licenseInfo`) and the
   PASDA FGDC metadata (`Use_Constraints`). Read 2026-12-18 from
   - https://www.arcgis.com/sharing/rest/content/items/603b0926f4d94ef08f5e5e38e8a0d51f?f=json (Stocked Trout Water Bodies, polygons)
   - https://www.arcgis.com/sharing/rest/content/items/13d48d0bec7640e289a7a399ff951b04?f=json (Boat Access)
   - https://www.arcgis.com/sharing/rest/content/items/f1ef286cbef946c1a69b7960d7d3ba55?f=json (Warmwater/Coolwater Fisheries – Lakes points)
   - https://www.pasda.psu.edu/uci/FullMetadataDisplay.aspx?file=Access202611.xml
   - https://www.pasda.psu.edu/uci/FullMetadataDisplay.aspx?file=Lakes_Point202411.xml
   - https://www.pasda.psu.edu/uci/FullMetadataDisplay.aspx?file=Stocked_Trout_Waterbodies202608.xml
   - https://www.pasda.psu.edu/uci/FullMetadataDisplay.aspx?file=WWCW_Fisheries_Lakes_pt202411.xml

   Exact text (PASDA `Access_Constraints: None`, then):
   > "Use_Constraints: None provided credit is given to the Pennsylvania Fish and Boat
   > Commission (PFBC) as long as the data is in its original unaltered state. If
   > modifications are made to the data set, users are obligated to describe the types
   > of modifications they have made. Users are not to misrepresent PFBC data sets, nor
   > to imply that changes they (users) have made were approved by the PFBC."

   The ArcGIS items for Access and the WW/CW lakes put a disclaimer in front of it:
   > "****WARNING: THESE MAPS ARE NOT A SUBSTITUTE FOR OR SHOULD NOT BE INTERPRETED AS
   > LAND SURVEYS OR LEGAL DOCUMENTS. **** There may be errors in the maps or data. The
   > maps or data may be outdated, inaccurate, and may omit important information, so it
   > may not be suitable for your use. Do not rely on the available information from this
   > application, nor represent to others that the information obtained from this
   > application is accurate or complete."

   PASDA's metadata adds a `Distribution_Liability` clause beginning "The USER shall
   indemnify, save harmless, and, if requested, defend those parties involved with the
   development and distribution of this data ... arising out of the use of or any defect
   in the FILES" (see review item 2).

   catalog.data.gov's harvested copy of one PFBC layer ("Fisheries All Sections",
   https://catalog.data.gov/dataset/fisheries-all-sections-bb07b) shows
   "https://creativecommons.org/publicdomain/zero/1.0/". That label comes from the
   harvest, not from PFBC; the PFBC text above is the one we follow (review item 1).

   - No restriction on commercial use, no share-alike; conditions are credit, describing
     our changes, and not implying PFBC endorsement.
   - **Proposed class: OPEN (attribution + describe modifications)**, pending the owner's
     reading of "original unaltered state" (review item 1). Credit line: "Data:
     Pennsylvania Fish and Boat Commission (PFBC). FishEye matched these records to
     OpenStreetMap lakes; PFBC has not reviewed or approved this." That sentence is the
     "describe the modifications" and "no implied approval" part.
   - Access channel: PFBC's own ArcGIS Server, https://fbweb.pa.gov/arcgis/rest/services/PFBC_Map_Services
     (46 services, anonymous, `maxRecordCount` 1000–2000), plus PASDA (Penn State's
     official PA spatial data clearinghouse) zip/GeoJSON downloads per dataset,
     https://www.pasda.psu.edu/uci/SearchResults.aspx?originator=Pennsylvania%20Fish%20and%20Boat%20Commission
     (37 PFBC datasets). `fbweb.pa.gov/robots.txt` and `pasda.psu.edu/robots.txt` both
     return 404 (no rules).

2. **pa.gov website (PFBC pages, PDFs and the `fbweb.pa.gov` schedule apps)** — footer
   on every page: "Copyright © 2026 Commonwealth of Pennsylvania. All rights reserved."
   (the stocking apps on fbweb.pa.gov say "Copyright © 2023 Commonwealth of
   Pennsylvania. All Rights Reserved"). The current privacy policy,
   https://www.pa.gov/en/privacy-policy.html, has no content-reuse section. pa.gov
   robots.txt (https://www.pa.gov/robots.txt) disallows only three paths, none under
   `/agencies/fishandboat/`. Already recorded as RESTRICTED in `docs/data-sources.md`.
   - **Class: RESTRICTED (facts + link).**

3. **data.pa.gov** (state open-data portal), https://data.pa.gov/data-policy: "Data sets
   available through data.pa.gov are offered free and without restriction." and "While
   not required, when using data from data.pa.gov in your own work, we ask that proper
   credit be given." Datasets carry the licence "Public Domain U.S. Government". No PFBC
   dataset is on it (catalog search "fish": 5 results, none from PFBC).
   - **Class: PD/OPEN.** Only DCNR State Parks is relevant (row 9).

## Source table

| # | Name | Agency | Access | Class | Licence quote and URL | Useful fields | Coverage | Match to our lakes | Verdict / effort |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **Stocked Trout Water Bodies** (lakes; polygons layer 5, points layer 0; fingerling lakes layer 4) | PFBC | ArcGIS REST `fbweb.pa.gov/.../PFBC_Stocked_Trout_Waters/MapServer/5` (item 603b0926…); PASDA dataset 962 (zip) | OPEN (proposed) | "Use Constraints" text above; item JSON 603b0926…; PASDA `Stocked_Trout_Waterbodies202608.xml` | `GNIS_ID`, `GNIS_NAME`/`WtrName`, `County`, `Latitude`/`Longitude`, polygon, `Year_Round`, `Early_Open`, `Prim_Acc` (main access name), `RFP_WaterID` (PFBC water id), `Ftr_Page` (lake page URL) | 131 polygons / 132 points, current licence year (PFBC's 2026 release: "130 lakes" stocked with adult trout). Item modified 2025-02; PASDA copy 2026-08 | **Polygons + GNIS id + coordinates**: best possible match | **Do, first.** Confirmed "Trout stocked (PFBC, 2026)". Species split (brook/brown/rainbow) is not in the layer; see row 3. ~1 day (copy the MI importer pattern) |
| 2 | **Trout Stocked Streams 2026** (`TroutStockedSections_2026`) | PFBC | ArcGIS REST, 1,031 polylines | OPEN (proposed; service `copyrightText` "Pennsylvania Fish and Boat Commission"; same PASDA terms, dataset 1157) | as above | per section: `StockingYear`, `TotalBrookStocked`, `TotalBrownStocked`, `TotalRainbowStocked`, `TotalGoldenStocked`, `WtrName`, `County`, `Mid_Lat/Mid_Long`, `Mentored_Youth_Wtr` | 1,031 flowing-water sections, 2026 | Streams only; matches our rivers (`rivers`/`river_reaches`) by line, not lakes | **Later**, when the planner takes rivers. Not needed to open lakes |
| 3 | **Adult trout stocking schedule** (`fbweb.pa.gov/TroutStocking`) and **WW/CW current + historical stocking** (`fbweb.pa.gov/wwcwtroutstockings`, `fbweb.pa.gov/wwcwhistoricalstockings`) | PFBC | HTML apps, county/date form per query; no export button, no download | RESTRICTED | "Copyright © 2023 Commonwealth of Pennsylvania. All Rights Reserved" (app footers, opened 2026-12-18) | water, county, date, trout species (adult); WW/CW: water, county, species, year (species list includes walleye, muskellunge, largemouth bass, channel catfish, crappies, yellow perch, striped bass hybrid, northern pike…) | Adult trout: current year. WW/CW: current year (no dates) and prior years by range | Name + county only | **Owner review** (item 3). Valuable (it is the only source of warmwater stocking by lake and of trout species per lake), but needs ~67 counties × form posts of an all-rights-reserved app. Facts + link only. ~2 days |
| 4 | **Fingerling trout stocking PDFs** 2020–2026 | PFBC | PDF per year (links on https://www.pa.gov/agencies/fishandboat/fishing/stocking/trout-stocking) | RESTRICTED | pa.gov footer above | water, county, species | Fingerling plants, 7 years | Name + county | **Don't** for now (PDF parsing; row 1 layer 4 already marks fingerling lakes) |
| 5 | **Warmwater/Coolwater Fisheries – Lakes points** (by species) | PFBC | ArcGIS REST `WWCW_All_by_Species/MapServer/0` (item f1ef286c…); per-species lake layers in `WWCW_FisheriesStatewide/MapServer` (23 lake layers); PASDA dataset 1067 | OPEN (proposed) | item JSON f1ef286c… ; PASDA `WWCW_Fisheries_Lakes_pt202411.xml` (both: Use Constraints above). PASDA abstract: lakes "that contain known warmwater/coolwater species fishing opportunities", picked by PFBC fishery biologists "based upon fish population assessments" | `WtrName`, `County`, `WtrLatDD/WtrLonDD`, `AreaAcres`, `RFP_WaterID`, `GIS_Key`, `Comname` (species), `Species_Reg_Name/Link` | ~1,340 lake–species rows over 23 species (largemouth bass 201, bluegill 190, black crappie 158, yellow perch 145, pumpkinseed 136, walleye 68, white crappie 63, smallmouth bass 60, chain pickerel 60, channel catfish 53, …); probably 200–300 distinct lakes. 2024-06 / PASDA 2024-11 | Point + `RFP_WaterID` (joins to row 6) | **Do, second.** This is PA's "which fish are in this lake", from biologists: store as confirmed agency evidence ("PFBC lists this lake for Walleye"). ~1 day |
| 6 | **PFBC Database Lakes** (`Lakes_Point`, 4 layers by owner: other 347, PFBC-owned 47, state parks 58, USACE 13) | PFBC | ArcGIS REST `Lakes_Point/MapServer/0-3`; PASDA 1104 (points) / 1103 (polygons) | OPEN (proposed) | PASDA `Lakes_Point202411.xml`: Use Constraints above. Abstract: lakes "currently or have previously been stocked, regulated or sampled" | `RFP_WaterID`, `COMID` (NHD), `GNIS_ID`, `WtrName`, `AreaAcres`, `Owner`, `State_Park`, `Prim_Acc`, `Ftr_Page` (lake feature page), `BSR_Link`, `Best_Fishing_Wtr`, `Mentored_Youth_Wtr` | 465 lakes, 2024-11 | **NHD COMID + GNIS + point (polygon version exists)**: the key table that ties rows 1, 5, 7, 8, 10 together | **Do, with row 5** (it is the crosswalk). Marks a lake `verified` (stocked/regulated/sampled by PFBC). The owner field (PFBC / state park / USACE) is also an access hint. ~0.5 day |
| 7 | **Fishing and Boating Access Points** (`Access/MapServer/0`; also `County_Guide_SQL_MSL/MapServer/0`, item 13d48d0b… "Boat Access") | PFBC | ArcGIS REST (1,309 points, 2 pages); PASDA dataset 984 (zip/GeoJSON, 2026-11) | OPEN (proposed) | item JSON 13d48d0b…; PASDA `Access202611.xml` (Use Constraints above) | `ACC_NAME`, `WATERBODY`, `COUNTY`, `Lat/Long_`, `OWNERSHIP` (PFBC, State Parks, PGC, USACE, county/municipal, also "Private"…), `PFBC_Verified`, `SHORE_FISH` (Y on 955), `PIER` (Y on 125), `RAMP` (Y on 748), `PARKING` (L/S/R/Y/N, `Parking_FullDesc` e.g. "10 spaces or more"), `FEE`, `HP`/`HP_FullDesc` (motor limit, e.g. "Electric Motors Only"), `ACCESSABLE`, `ADA_D`, `Ftr_Page` | 1,309 sites, lakes and rivers, updated "As needed" (PASDA 2026-11). **No restroom field, no opening-hours field.** | Point + water name; distance to our lake polygons (as MI launches) | **Do, third.** Confirmed public access, shore fishing and pier flags = exactly what `_shore_access` needs. Leave out `OWNERSHIP` Private/Unknown rows or mark them semi-public (review item 4). ~1 day |
| 8 | **Ice Fishing Destinations** (`Ice_Destinations/MapServer/0`; web map item 2639258744824fc1a362c67437f2193c "Ice / Winter Fishing") | PFBC | ArcGIS REST, 152 points | OPEN (proposed; the web map item carries the same disclaimer/Use Constraints; the layer itself has no item, review item 5) | web map item licence; no PASDA entry | `Name`, `County`, species flags (`LargeMouth`, `SmallMouth`, `StkTrout`, `WildTrout`, `PanFish`, `Musky`, `Walleye`, `Pike`, `Pickerel`, `Channel_Catfish`), **`FamFishing` (Y on 76)**, `Ice_Winter`, `Prim_Acc`, `RFP_WaterID`, `Ftr_Page`. `Description` is PFBC prose: never stored | 152 lakes; 76 flagged family fishing | `RFP_WaterID` → row 6; point | **Do, with row 7.** Closest PA thing to Michigan's family fishing sites; species flags as confirmed evidence; winter ice page link (row 15). ~0.5 day |
| 9 | **State Parks** (data.pa.gov `7wkw-sb9y`) | PA DCNR | Socrata API / CSV | PD | data.pa.gov licence "Public Domain U.S. Government" (https://www.usa.gov/government-works); data policy above | 125 park points: `Fishing`, `Ice Fishing`, `Boat Launches`, `Boat Rentals`, `ADA Fishing Pier`, `WW Lake`, `CW Lake`, `Park Web Link`. (`Manager`, `Email`, `Phone` exist: never fetched.) | 125 state parks | Point only (no park boundary); a lake within the park's PAD-US polygon | **Optional.** PAD-US already gives park land; useful only for "ADA fishing pier" and "boat rental". ~0.5 day |
| 10 | **Biologist Reports** (list pages per management area, e.g. https://www.pa.gov/agencies/fishandboat/fishing/where-to-fish/biologist-reports/biologist-reports-area-6) + the `Biologist_Report_Listing_OnLineShared` layer (318 points) | PFBC | HTML lists of PDF reports; layer gives `Wtrname`, `County`, `RFP_WaterID`, `LatestReportYear` (2000–2026) | Pages/PDFs RESTRICTED; the layer has no item licence (owner review, item 6) | pa.gov footer; the hosted items d78ec526… / 8c7df5cf… have empty `licenseInfo` | survey year and species in the link text ("2023 Musky", "2022 Bass"); report PDFs | ~318 waters with a report; area 6 alone ~28 entries | `RFP_WaterID` → row 6. **The layer's coordinates are not reliable** (sample: Bradys Run Lake, Beaver County, plotted at 41.16, −75.52, i.e. NE PA). Use the ID, not the point | **Later / owner review.** Facts + link ("PFBC's 2023 survey report covers Muskellunge here") from the link text only; no PDF text. ~1–2 days |
| 11 | **PFBC lake feature pages** (`Ftr_Page` URLs, e.g. https://www.pa.gov/agencies/fishandboat/about-us/pfbc-lakes/kaercher-creek-dam) | PFBC | HTML, 47 PFBC-owned lakes | RESTRICTED | pa.gov footer | acres, stocked species, launch ramps, boat motor rules, swimming ban | 47 lakes | Linked from rows 1/6/7 | **Link only** (the URL is already in the layers' `Ftr_Page`; show it as "PFBC lake page"). No scraping |
| 12 | **Tackle Loan Locations** (`Tackle_Loaner_Locations_OnLineShared`, web map a5dd988b… / experience 2296d0a6…) | PFBC | ArcGIS REST, 126 sites | OPEN (proposed; web map item licence = Use Constraints text) | item search result, licence begins "None provided credit is given to the Pennsylvania Fish and…" | `Loaner_Site_Location`, address, `Season_Hours_Of_Operation`, `Sponsor`. **`Contact_Name`, `Email`, `Phone_Number` are personal data: never fetch (rule 8)** | 126 (libraries, parks, PFBC offices) | Point (near the lake, not on it) | **Optional, nice for beginners** ("borrow a rod free here"). outFields must exclude the contact columns. ~0.5 day |
| 13 | **PAD-US 4.1 Public Access** | USGS GAP | ArcGIS FeatureServer (already used, `padus_import.py`) | PD | already in `docs/data-sources.md` | open/restricted, area name, manager | PA has large public land: ~2.2 M acres of State Forest, ~1.5 M acres of State Game Lands, Allegheny National Forest, 120+ state parks, USACE lakes. Estimate: 30–45 % of our 1,659 PA lakes fall in an open PAD-US unit (to be measured by the import; not measured here) | Polygon overlay (existing code) | **Do, first** (zero new code, just run the importer for PA). Note: State Game Lands are open to the public but many lakes there are small ponds; the planner's "public basis" text works as is |
| 14 | **USGS NAS** (fishes, PA) | USGS | API (already used) | PD | already in `docs/data-sources.md` | species, year, coordinates, HUC | Between 16,000 and 20,000 PA fish records (probe by offset: a record exists at offset 16,000, none at 20,000). Non-native species only, much of it stocked trout and other introductions in rivers | Point-in-polygon (existing code) | **Do** (existing importer, `state=PA`). "Reported" only |
| 15 | **GBIF** (CC0 / CC BY only) — and inside it **MARIS – Fish** (dataset e0ae862b-d456-4cb2-900b-c4928b75a1f8) | GBIF; MARIS is a USGS-hosted legacy dataset of state agency sampling | API (existing importer, licence-filtered) | OPEN (CC BY 4.0 per record) / NC records excluded | dataset licence "http://creativecommons.org/licenses/by/4.0/legalcode" (https://api.gbif.org/v1/dataset/e0ae862b-d456-4cb2-900b-c4928b75a1f8); description: "MARIS data is owned and provided by participating state natural resource management agencies." | species, year, coordinates; `recordedBy` = "PFBC" | PA, all of MARIS: 330,832 records, 330,473 recorded by PFBC, years 1976–2007. Per species in PA (all datasets, with coordinates): largemouth bass 35,512 (35,466 CC BY), bluegill 33,446 (1,164 NC), brown trout 44,051, yellow perch 22,920. Almost all of it is MARIS | Point-in-polygon (existing code); many records are stream sites | **Do** (existing importer). Big boost to "reported" fish, but old (≤2007) and mostly streams; how many of our lakes it reaches is unknown until imported. Review item 7 on the licence chain |
| 16 | **Child life jacket rule** | PFBC | fact + link | RESTRICTED (facts + link) | https://www.pa.gov/agencies/fishandboat/boating/basics/equipment/life-jackets (opened 2026-12-18) | Children **12 and under** must wear a life jacket while underway on boats **20 ft or less** and on all canoes, kayaks and paddleboards. **Cold-weather rule: Nov 1 – Apr 30**, everyone on boats **under 16 ft** and on any canoe, kayak or paddleboard must wear one (the page links a "Cold Weather Life Jacket" regulation page; search results cite 58 Pa. Code § 97.1(h) and (i), not opened) | statewide | — | **Do** (one entry in the planner's safety block, like CA/TX/GA). Minutes |
| 17 | **Ice fishing / ice safety page** | PFBC | link only | RESTRICTED | https://www.pa.gov/agencies/fishandboat/fishing/basics/ice-fishing.html (opened; has an ice thickness chart and safety tips). Interactive ice destinations map: https://experience.arcgis.com/experience/0d1f5655c7974b25a883a35d8bbeaaa2 | — | statewide | — | **Do** (link in Dec–Mar, like `MI_ICE_PAGE`). Minutes |
| — | PFBC Fish Species Occurrence Database (PASDA 83, 1975–1995 stream samples) | PFBC | PASDA | not checked in depth | — | streams, 1998 snapshot | old, streams | — | **Don't** (MARIS covers the same era with a clearer licence) |
| — | FishBoatPA app, "Fishing Hotspots" | PFBC | app | — | not a source | — | the layers' `Fishing_Hotspots_Wtr` flag is empty on every lake checked | — | Don't |

## 需要人工审核

1. **PFBC GIS 数据算不算 OPEN。** 原文："None provided credit is given to the Pennsylvania Fish and Boat Commission (PFBC) as long as the data is in its original unaltered state. If modifications are made to the data set, users are obligated to describe the types of modifications they have made. Users are not to misrepresent PFBC data sets, nor to imply that changes they (users) have made were approved by the PFBC."（PASDA `Access202611.xml` 等，见上）。我的理解：对商用没有限制，条件是署名、说明我们做了哪些改动、不暗示 PFBC 认可。疑点在“as long as the data is in its original unaltered state”：我们会挑字段、把点匹配到 OSM 湖，这算不算“改动”？按原文，改动了就要“describe the types of modifications”，我建议署名行写明“FishEye 把这些记录匹配到了 OpenStreetMap 湖泊，PFBC 未审核”。另外 catalog.data.gov 上 PFBC 图层标的是 CC0（https://catalog.data.gov/dataset/fisheries-all-sections-bb07b），这是收录时套的默认值，不是 PFBC 自己写的，不建议依赖。请老板确认能否按 OPEN（署名 + 说明改动）处理。
2. **PASDA 的免责/赔偿条款。** PASDA 元数据的 `Distribution_Liability` 写着 "The USER shall indemnify, save harmless, and, if requested, defend those parties involved with the development and distribution of this data ..."。如果从 PASDA 下载 zip，这一条会跟着来；直接用 PFBC 自己的 ArcGIS 服务（fbweb.pa.gov）时，物品元数据里没有这一句。建议走 fbweb.pa.gov 的 REST 服务，但请老板知道有这条。
3. **放流时间表和暖水鱼放流（fbweb.pa.gov/TroutStocking、wwcwtroutstockings、wwcwhistoricalstockings）。** 页脚 "Copyright © 2023 Commonwealth of Pennsylvania. All Rights Reserved"，没有下载、没有导出按钮，robots.txt 不存在（404）。这是唯一能知道“哪个湖放了大口黑鲈 / 鼓眼鱼 / 狗鱼、哪一年”和“湖里放的是哪种鳟鱼”的地方。要拿到就得按县逐个提交表单（约 67 个县 × 年份范围），按规则 3 只存事实加链接。这算不算“爬取全部保留权利的网页”，请老板决定；不做的话，宾州湖泊的鳟鱼只能写“放流了鳟鱼”，不分品种，暖水鱼靠第 5 行的生物学家名单。
4. **入口里的私人和“semi-public”点。** PFBC 说这些入口是“public or semi-public”，`OWNERSHIP` 里有 "Private"、"Private - DCNR Grant"、"Private - BFG"、"PFBC/Private"、"Unknown"，还有 New Jersey 的点（"NJDFW"、"NJ State Parks"）。建议：Private / Unknown 只当“有记录的入口”而不当“确认公共”，州外的点剔除。请确认。
5. **冰钓点图层（Ice_Destinations）没有自己的 ArcGIS 物品。** 它的许可只能从网页地图物品 2639258744824fc1a362c67437f2193c（"Ice / Winter Fishing"）的 licenseInfo 推出来（同样的免责 + Use Constraints），PASDA 上也没有。家庭钓鱼标记（FamFishing，76 个湖）就靠它。请确认可以按第 1 条同样处理。
6. **生物学家报告列表图层（Biologist_Report_Listing）的托管物品 licenseInfo 是空的**（物品 d78ec52683444b1e9aa8f995f0ff9b8a、8c7df5cf0b6a4d80b95b7cb4b9fd9bbf），fbweb 上的同名服务也没有版权字段；报告本身是 pa.gov 上的 PDF（全部保留权利）。建议：只按 RESTRICTED 用“哪年调查了哪种鱼 + 报告链接”，取自列表页的链接文字，不读 PDF 正文。另外这个图层的坐标有错（样本：Beaver 县的 Bradys Run Lake 被放在宾州东北部），只能用 RFP_WaterID 对。
7. **GBIF 里的 MARIS 数据集。** GBIF 上许可证是 CC BY 4.0，由 USGS 托管，但描述写着 "MARIS data is owned and provided by participating state natural resource management agencies."，宾州部分 99.9% 是 PFBC 1976–2007 年的采样记录。按我们的 GBIF 规则（只看每条记录的许可证）它可以用；请老板知道它实际是州政府数据，许可证是 USGS/GBIF 层面标的。

## 结论（中文）

**宾州能开放出行规划，而且数据比密歇根之外的大多数州都好。** 两个门槛都能过：

- **① 能不能去**：PFBC 的入口图层（1,309 个，带岸钓 955 个、栈桥 125 个、坡道 748 个、停车、收费、马达限制）+ PAD-US（宾州公共土地很多）。缺的是**厕所和开放时间**——PFBC 入口图层没有这两个字段，州立公园数据（data.pa.gov，公有领域）也只有设施有/无，没有时间。规划里“厕所 / 开放时间”只能写“未知，请看 PFBC 湖泊页面”。
- **② 湖里有什么鱼**：
  - 确认有：PFBC 放流鳟鱼的湖（131 个，带 GNIS 编号和湖面多边形，最容易对上）、生物学家挑出的暖/冷水鱼钓点（约 1,340 条“湖–鱼种”记录，大约 200–300 个湖）、冰钓点的鱼种标记（152 个湖）。
  - 报告过：GBIF 里的 MARIS（PFBC 1976–2007 年采样，CC BY 4.0，三十多万条，但偏河流、偏老）和 USGS NAS（1.6–2 万条）。
- **带孩子 / 新手**：没有 Michigan 那样的“家庭钓鱼点”数据集，但冰钓点图层有 FamFishing 标记（76 个湖），湖泊图层有 Mentored_Youth_Wtr（导师青少年鳟鱼日的水域），还有 126 个免费借钓具点（只取地点和开放时间，不取联系人）。儿童救生衣规定：12 岁及以下，20 英尺及以下的船和所有独木舟 / 皮划艇 / 桨板，航行时必须穿；另外 11 月 1 日至 4 月 30 日，16 英尺以下的船和所有独木舟 / 皮划艇 / 桨板上每个人都必须穿。冰钓安全页面已有官方链接。

**缺什么：** ① 暖水鱼放流和鳟鱼分品种只在全部保留权利的查询网页里（审核第 3 条）；② 厕所、开放时间没有结构化数据；③ PFBC 数据的许可证需要老板确认能按 OPEN 处理（审核第 1、2 条），这是整件事的前提。

**建议导入顺序：**
1. PAD-US（已有程序，跑 PA 即可）+ USGS NAS + GBIF（已有程序；MARIS 会自动进来）；
2. PFBC 湖泊表（Lakes_Point，465 个湖，作为 RFP_WaterID ↔ NHD/GNIS 的对照表）+ 放流鳟鱼湖（131 个）→ 标记 verified、确认有鳟鱼；
3. 暖/冷水鱼钓点（按鱼种）→ 确认鱼种；
4. PFBC 入口（1,309 个）+ 冰钓点（含家庭钓鱼标记）→ 确认公共入口、岸钓、栈桥；
5. 规划里加宾州的救生衣规定、冬季冰钓链接、时区（America/New_York）；
6. 可选：借钓具点、州立公园、生物学家报告（事实加链接）、放流时间表（等审核第 3 条）。

第 2–4 步写成一个 `pa_pfbc_import.py`（照 `mi_dnr_import.py`，数据源是 fbweb.pa.gov 的 ArcGIS REST，每层 1–2 页），估计 2–3 天，含小样本和不联网的测试。
