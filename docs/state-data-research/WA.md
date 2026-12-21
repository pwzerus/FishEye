# Washington (WA): data sources for the trip planner

Researched 2026-12-18. Only terms pages, robots.txt, dataset metadata, ArcGIS
service/layer descriptions and `returnCountOnly` / one `returnDistinctValues`
query were read. Nothing was downloaded in bulk; no page needing a login was
opened. Local DB (read-only check, 2026-12-18): 2,918 WA lakes from OSM, no
PAD-US, no species, 798 OSM access points (762 boat ramps, 31 bank, 5 piers).

## Important: wdfw.wa.gov itself is off limits

`https://wdfw.wa.gov/robots.txt` (read 2026-12-18) has `User-agent: ClaudeBot`
→ `Disallow: /`, `User-agent: anthropic-ai` → `Disallow: /`, and the same for
GPTBot, CCbot, Google-Extended, PerplexityBot and others. `docs/data-sources.md`
(WDFW piers, 2026-11-18) already decided FishEye's tools don't read this site;
the site footer says "© 2026 All rights reserved." So the stocking report pages
(`/fishing/reports/stocking/trout-plants`), the statewide stocking plan, the
"Fish Washington" lake pages, the warmwater survey PDFs, the water-access-site
pages and the ice-fishing page were **not opened**. Everything below comes from
WDFW's separate GIS server (`geodataservices.wdfw.wa.gov`, robots.txt returns
404, i.e. none) and from data.wa.gov. Linking to wdfw.wa.gov pages from the
app (facts + link) is still fine; fetching them by script is not.

## Source table

| # | Name | Agency | URL opened | Access | Class | Licence / terms (quote + URL) | Useful fields | Coverage | Match to our lakes | Updates | Verdict | Effort |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **WDFW-Fish Plants** (stocking) | WDFW, on data.wa.gov (Socrata id `6fex-3r7d`) | https://data.wa.gov/api/views/6fex-3r7d.json ; https://catalog.data.gov/dataset/wdfw-fish-plants | Official download / Socrata API (CSV, JSON; robots.txt asks `Crawl-delay: 1`) | RESTRICTED (no licence stated) → owner review | Dataset metadata: no `license` field; description only "Fish Plant data". data.gov copy: no license field. Portal: WaTech says open data is "offered free of charge, without restrictive licenses" (https://watech.wa.gov/strategy/programs/open-data). data.wa.gov footer has no Terms link (https://data.wa.gov/). Sibling WDFW datasets on the same portal are labelled "Public Domain" (WDFW-Hatcheries `hjdc-v2n4`, Creel Fishery Closure `6zm6-iep6`; seen via https://api.us.socrata.com/api/catalog/v1?domains=data.wa.gov&q=WDFW) | Agency, Facility, Release Year/Month, Start/End Date, Release Location, County, Species Type, Species, Run, Lifestage, Number Released, Fish per Pound, Origin, Stock, mark/tag codes (25 columns) | 109,699 rows, "1995-Present", all WDFW releases (lakes **and** salmon/steelhead into rivers). WDFW points to it for "historical stocking data for all stocked high and lowland lakes" (search-result snippet of a wdfw.wa.gov page, not opened) | Name + county only, no coordinates or water id. Name format not checked (would need a sample) | Nightly ("Posting Frequency: Nightly"; rows updated 2026-12-18) | **Do** as facts + link (species, year, water), once owner accepts the class; keep only lake releases 2016+ (drop river/marine salmon runs) | Medium: name normalisation to OSM lakes; Lifestage filter (catchable vs fry) |
| 2 | **Fish Washington lakes** (`FishWA_2014_AllLakes_PROD`): Lowland Lakes, 15 per-species layers, High Lakes, Getting Started Lakes, Stocked Lakes | WDFW | https://geodataservices.wdfw.wa.gov/arcgis/rest/services/ApplicationServices/FishWA_2014_AllLakes_PROD/MapServer?f=pjson ; …/MapServer/info/iteminfo?f=pjson ; layers 2, 4, 22, 24 `?f=pjson` | ArcGIS REST MapServer (query, 2,000/page) | RESTRICTED (no licence) | iteminfo: title "FishWA_2014_AllLakes_PROD", snippet "Fish Washington", `licenseInfo` empty, `description` empty, `copyrightText` empty | Lowland: LakeName, CountyName, SurfaceAcres, ELEV, PublicManagementType (Trout / Warmwater / Mixed emphasis), **ShorelineAccess (Good/None)**, **BoatRampAvailable (Yes/No)**, WebsiteURL (link to the WDFW lake page). Species = which layer a lake is in (Rainbow, Brown, Brook, Tiger Trout, Coastal Cutthroat, Kokanee, LM/SM Bass, Walleye, Tiger Muskie, Brown Bullhead, Yellow Perch, Black Crappie, Pumpkinseed, Bluegill). High lakes: SpeciesList, TRS, Lat/Long, GeoAreaName | 653 lowland lakes (510 in the Rainbow Trout layer); 1,080 high lakes | Points with coordinates → nearest OSM polygon + name. Good | Unknown. Name says 2014; no edit date in the layer JSON → **freshness to confirm** | **Do** (best single WA source: species "confirmed" by WDFW, shore access, ramp flag), facts + link to WebsiteURL | Small–medium: 16 layer queries, spatial match |
| 3 | **WDFW Water Access Sites** (label points + boundaries) | WDFW Wildlife Program | https://geodataservices.wdfw.wa.gov/arcgis/rest/services/WP_RealEstate/WaterAccessSites/MapServer/info/iteminfo?f=pjson ; …/MapServer/1?f=pjson ; ArcGIS item https://www.arcgis.com/sharing/rest/content/items/a4b259fec5b24392ab11b4ef6e961ee7?f=json | ArcGIS REST (JSON/GeoJSON, 2,000/page) | RESTRICTED (no licence) | iteminfo `licenseInfo` "" (empty); `accessInformation` "Washington Department of Fish and Wildlife"; ArcGIS item a4b259fe…: `licenseInfo` null, access "public", modified 2026-02-06 | WaterAccessSiteName, County, ManagingEntity, ClosureType, OpenDates, ParkingLots, ADAParkingStalls, BoatRamps, HandLaunches, FishingPlatforms, Restrooms, ADARestrooms, CampingAllowed, Notes; polygons in layer 0 | 472 sites (lakes, rivers, marine) | Coordinates → within ~300 m of an OSM lake | Item modified 2026-02-06 | **Do**: confirmed public access, parking, restrooms, hours (OpenDates) — exactly what `_public_basis` and the MI branch use | Small |
| 4 | **WDFW Water Access Sites, locator layer** (`LocatorsWM/10`) | WDFW Wildlife Program | https://geodataservices.wdfw.wa.gov/arcgis/rest/services/MapServices/LocatorsWM/MapServer/10/iteminfo?f=pjson ; …/10?f=pjson | ArcGIS REST | RESTRICTED | `licenseInfo` is a closure note, not a licence: "Not all WDFW Water Access Sites (boat launches) are open throughout the year. Some sites are open only during hunting and fishing seasons. … Please contact the nearest Regional Office for more information on scheduled closures." | FacilityName, CommonName, OpenDates, Motorized, HorsePowerLimit, Restrooms, Launch, LaunchType, ADA*, WebReady, CountyName. Also `CreatedWDFWUserID`, `ModifiedWDFWUserID`, `Comments` (staff data: **never fetch**, rule 8) | 696 points | Coordinates | Unknown | **Owner review / optional**: only adds motor/horsepower limits over #3; request only the public fields, `WebReady` = yes | Small |
| 5 | **WDFW Shore Fishing Sites** | WDFW Fish Program, Science Division | https://geodataservices.wdfw.wa.gov/arcgis/rest/services/FP_FishMaps/ShoreFishingSites/MapServer/info/iteminfo?f=pjson ; …/MapServer/0?f=pjson | ArcGIS REST | RESTRICTED | `licenseInfo` "" (empty); snippet "This is a point database best used as a way to locate shoreline fishing access sites sites by lake name."; description "Places where there is pedestrian access to water shorelines for recreational fishing." | AccessSiteID, LakeName, County, Latitude, Longitude, Description (WDFW text: **don't store**, rule 3) | 731 points | Lat/long + LakeName → good | Unknown | **Do**: makes `_shore_access` = 2 ("bank" access points) for beginners without a boat | Small |
| 6 | Juvenile-only waters (kids ponds) in WAC 220-312 | WA Legislature (WDFW rules) | https://app.leg.wa.gov/WAC/default.aspx?cite=220-312 ; https://app.leg.wa.gov/WAC/default.aspx?cite=220-312-050 | HTML (one page per region, 5 regions) | RESTRICTED (facts + link; law itself has no copyright, but the RCW page footer says "Copyright 2025. All Rights Reserved.") | see left | Water name, county, "juvenile anglers only" (some also seniors / disability companion card) | Eastside section alone: ≥17 such waters (page read only to 100k of 160k chars) | Name + county | Rule changes yearly | **Low priority** (owner said "带孩子" is not a feature to stress). If wanted: facts + link | Small |
| 7 | WA child life-jacket law | WA Legislature | https://app.leg.wa.gov/RCW/default.aspx?cite=79A.60.160 | HTML | Fact + link | Page: "Copyright 2025. All Rights Reserved." | RCW 79A.60.160(4): children **12 and under** must wear a properly sized, approved PFD on boats **under 19 ft** while underway, on an open deck/cockpit; exceptions: below deck/enclosed cabin, USCG-inspected passenger vessel, no reasonable drowning risk. Infraction, primary enforcement | Statewide | n/a | — | **Do** (one fact + link in `jurisdictions`) | Tiny |
| 8 | Ice fishing safety (eastern WA) | WDFW | **Not opened** (robots.txt). Search result points to https://wdfw.wa.gov/node/116859 | — | — | — | — | — | — | — | **Owner review**: owner opens it by hand and confirms the link; no WA-specific text, use our handbook's ice-safety card | Tiny |
| 9 | WDFW trout plant reports, statewide stocking plan, "Fish Washington" lake pages, warmwater survey PDFs, piers page | WDFW (wdfw.wa.gov) | robots.txt only: https://wdfw.wa.gov/robots.txt | HTML/PDF | **FORBIDDEN for our tools** (robots.txt `Disallow: /` for ClaudeBot and anthropic-ai; site "© 2026 All rights reserved.") | see left | — | — | — | — | **Don't** fetch. Use #1/#2; link to these pages only | — |
| 10 | PAD-US Public Access (national) | USGS GAP | (checked before, `docs/data-sources.md`) | ArcGIS FeatureServer | PD | "Public Domain." (ScienceBase item, already recorded) | open/restricted, unit name | Not measured for WA. Estimate: high for mountain/high lakes (national forests, parks), low for Puget Sound lowland lakes (private shorelines; there WDFW access sites #3 carry it) | Per lake geometry | — | **Do** (existing importer, `padus_import.py WA`) | Tiny |
| 11 | USGS NAS (national) | USGS | API refused our fetch tool (403) this time, so **not measured** | API | PD | (recorded before) | non-native species records | WA has many introduced game fish (bass, walleye, perch), so likely a few hundred lakes; not measured | Coordinates | — | **Do** (existing importer) | Tiny |
| 12 | GBIF (national) | GBIF | https://api.gbif.org/v1/occurrence/search?gadmGid=USA.48_1&… (counts only) | API | per record (CC0 / CC BY only) | (recorded before) | species, year, coordinates | Sample counts in WA: Largemouth Bass 506 (504 CC0, 2 CC BY); Rainbow Trout 1,712 (1,176 CC0/CC BY, 536 CC BY-NC); Yellow Perch 503 (337 usable, 166 NC). Many rainbow records are steelhead in rivers. Expect a few hundred lakes with "reported" fish | Coordinates | — | **Do** (existing importer, NC filter on) | Tiny |

Also seen, not pursued: WDFW-Hatcheries on data.wa.gov ("Public Domain", hatchery list
only), WA DNR open data (https://dnr.wa.gov/node/405 has no licence statement;
portal https://data-wadnr.opendata.arcgis.com/ not checked), WA State Parks
(not checked), WDFW public piers (marine, already "not used").

## 需要人工审核

1. **data.wa.gov「WDFW-Fish Plants」没有许可证字段。** 数据集元数据只有 "Fish Plant data"，没有 license；data.gov 的副本也没有。WaTech 的开放数据页面说开放数据 "offered free of charge, without restrictive licenses"（https://watech.wa.gov/strategy/programs/open-data），同一门户上 WDFW 的另外两个数据集标了 "Public Domain"。按规则 2 先归为 RESTRICTED，只存事实（水域、鱼种、年份、数量）加链接。要不要升为 OPEN，或者写信问 opendata@wa.gov / WDFW 给它补上许可证，请老板定。
2. **WDFW GIS 服务器上的图层都没有许可证**（Fish Washington 湖泊、Water Access Sites、Shore Fishing Sites 的 licenseInfo 都是空的）。WDFW 自己在 ArcGIS Online 上的其他图层写的是 "Any products derived from these data should reference Washington Department of Fish and Wildlife as the source."（https://www.arcgis.com/sharing/rest/content/items/2259cc832d7a4c2eaa557b7b478e3288?f=json），说明他们一般只要求注明来源，但这几个图层没写。按 RESTRICTED 处理：只存位置、名字、鱼种、面积、有无停车/厕所/坡道这些事实，加 "Data: Washington Department of Fish and Wildlife" 和链接。WDFW 写的 Description / Directions / PublicNotes 文字不存。
3. **wdfw.wa.gov 的 robots.txt 禁止 ClaudeBot、anthropic-ai 等 AI 抓取**（https://wdfw.wa.gov/robots.txt）。GIS 子域名 geodataservices.wdfw.wa.gov 没有 robots.txt（404）。我的理解：主站不碰，GIS 服务可以按规则 5 礼貌地读。这个区分请老板确认。
4. **Fish Washington 图层叫「2014」**，图层元数据里没有修改日期，不知道鱼种名单是不是还在更新。导入前请老板手动打开一个湖的 WDFW 页面，对一下鱼种是否一致；或者只把它当「WDFW 列出」而不是「最近调查」。
5. **LocatorsWM 图层带员工 ID 字段**（CreatedWDFWUserID、ModifiedWDFWUserID、Comments）。如果用，只请求公开字段，并只取 WebReady 为是的点。
6. **冰钓安全页面没打开**（robots.txt）。搜索结果指向 https://wdfw.wa.gov/node/116859，需要老板手动确认是不是正式页面。
7. **WAC / RCW 页面写着 "Copyright 2025. All Rights Reserved."** 法律条文本身在美国不受版权保护，但按保守做法只存事实（几岁、几英尺、哪些水域只许少年钓）加链接。

## 结论

**华盛顿州可以开放出行规划，而且条件比较好。** 两条硬条件都能满足：

- ① 能不能去：WDFW 的 472 个官方水域入口（带停车、厕所、开放日期）、731 个岸钓点、Fish Washington 湖泊图层里的「岸边可钓 Good/None」「有无坡道」，再加 PAD-US 和现有的 798 个 OSM 入口。
- ② 有什么鱼：Fish Washington 的 653 个低地湖按鱼种分层（官方「确认」）、1,080 个高山湖的鱼种名单、data.wa.gov 上 1995 年至今的放流记录（每晚更新）；GBIF / USGS NAS 补「有人报告过」。

**缺什么 / 风险：**

- 所有 WDFW 数据都没有写明许可证，只能按 RESTRICTED（事实 + 链接）用。这和得州、佐治亚的做法一样，能用，但比密歇根（明确公开记录）弱一档。
- wdfw.wa.gov 主站禁止 AI 抓取，所以拿不到每周放流报告页面、湖泊调查 PDF；只能靠 GIS 服务和 data.wa.gov。
- 放流数据只有水域名和县，没有坐标，名字要跟 OSM 湖对；Fish Washington 图层可能停在 2014 年左右。
- 普吉特湾一带的低地湖岸边多是私人土地，PAD-US 帮不上，要靠 WDFW 入口。

**建议导入顺序：**

1. WDFW Water Access Sites（#3）+ Shore Fishing Sites（#5）：确认公共入口和岸钓，工作量小。
2. Fish Washington 湖泊图层（#2）：鱼种「确认」、岸钓、坡道，带坐标好匹配。
3. data.wa.gov Fish Plants（#1）：只取 2016 年以后的湖泊放流，按名字 + 县匹配，对不上的列出来。
4. PAD-US、USGS NAS、GBIF：跑现有导入程序。
5. 救生衣规定（RCW 79A.60.160，12 岁及以下、19 英尺以下的船）写进 jurisdictions；冰钓链接等老板确认。
6. 少年专用水域（WAC 220-312）：老板说「带孩子」不强调，排最后或不做。
