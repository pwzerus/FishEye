# Missouri (MO): data sources for the trip planner

Researched 2026-12-18. Phase 1 only: terms, metadata and description pages were
read; nothing was downloaded or imported. Counts below come from ArcGIS
`returnCountOnly` / statistics queries (one request at a time, 5 s apart, with a
FishEye User-Agent and contact address), never from fetching records in bulk.
Three sample rows were read from two MDC layers only to learn what the fields
mean (that is how the staff-name problem below was found).

## What FishEye already has for MO (local SQLite, read-only check)

| Data | MO now |
|---|---|
| OSM lakes | 1,923 (1,666 of them ≥ 0.02 km²) |
| OSM access points | 948 boat ramps, 106 bank, 8 piers |
| PAD-US on lakes | not imported (`public_land` empty on all 1,923) |
| Species links / occurrences | 0 / 0 |
| Child life-jacket rule | missing |

## Important: mdc.mo.gov robots.txt blocks Anthropic agents

`https://mdc.mo.gov/robots.txt` (opened 2026-12-18) says:

```
User-agent: anthropic-ai
Disallow: /

User-agent: Claude-Web
Disallow: /
...
User-agent: *
Crawl-delay: 10
...
# All query parameters
Disallow: /*?*
```

So for this report **no mdc.mo.gov HTML page was opened** (prospect reports,
terms of use, ice fishing, trout and urban fishing pages). Their URLs below
come from web search results and are marked "not opened". The owner should
open them in an ordinary browser. MDC's GIS server `gisblue.mdc.mo.gov` is a
different host with no robots.txt (`/robots.txt` returns 404), and its service
metadata was read.

For a future importer: FishEye's own User-Agent is not named in the robots
file, but the `*` rules apply (10 s crawl delay, no URLs with `?`). Using Claude
or any AI agent to fetch mdc.mo.gov pages would go against the file. Deciding
whether to fetch mdc.mo.gov HTML at all is in the review list below.

## Source table

| # | Name | Agency | URL opened | Access | Class | Licence / terms (exact quote + URL) | Useful fields | Coverage | Match to our lakes | Update | Verdict | Effort |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **MDC Managed Public Waterbody** (layer 5 polygons; layer 11 same as points) in *MO Fishing Interactive Map Layers* | Missouri Department of Conservation (MDC) | https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/5 ; item info https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/info/iteminfo?f=json | ArcGIS REST MapServer, Query enabled, maxRecordCount 1000 | RESTRICTED (no licence stated) | licenseInfo: "Although all data in this data set have been compiled by the Missouri Department of Conservation, no warranty, expressed or implied, is made by the department as to the accuracy of the data and related materials. The act of distribution shall not constitute any such warranty, and no responsibility is assumed by the department in the use of this data or related materials." copyrightText: "Missouri Department of Conservation (MDC)". Layer description: "Water body detail information is stored and managed by the Missouri Department of Conservation database." | `Wt_Body_Name`, `Area_Name`, `Area_ID`, `Region`, `Spec_Mgmt` (YES 545 / NO 484 / null 45), `GIS_Acres`, `PK_UI`, polygon. **`HCOLLTEXT` and `Contact` hold MDC staff names: never store (rule 8).** No species. | 1,074 waters (459 ≥ 5 acres), all regions | **Polygons**: overlap/centroid match to OSM lakes, plus name | Unknown (live service) | **Do** (facts: "MDC manages fishing here" → `verified`, `public_access_status=open`) | Low–medium: 1 importer, polygon match |
| 2 | **Trout Lakes** (layer 6, winter trout program) | MDC | https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/6 | ArcGIS REST | RESTRICTED | Same licenseInfo as #1 | `lake_name`, `Assoc_area` (e.g. a city parks department), `url` (MDC special-regulations page for that lake), point | 40 points; layer text says MDC stocks rainbow trout in 31 urban-area lakes from Nov. 1 | Point + name | Yearly (winter program) | **Do**: the only machine-readable stocking evidence found (rainbow trout, confirmed, link = `url`) | Low |
| 3 | **MDC Managed Boat Ramp/Access** (layer 0), **Dock** (2), **Fishing Jetty** (3), Fish Cleaning Station (4) | MDC | https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/0 , /2 , /3 | ArcGIS REST | RESTRICTED | Same licenseInfo as #1 | `Area_ID`, `Area_Name`, `ADA`, point. Docks/jetties also have `HCOLLTEXT` (staff name: drop) | 556 ramps, 206 docks, 151 jetties | Point → nearest lake / inside polygon of #1 | Unknown | **Do**: `confirmed_public` access points (boat_ramp, pier); jetties and docks give shore access = 2 in `_shore_access` | Low |
| 4 | **Area Feature Layers** (Discover Nature): Boat Ramps 17, Fishing Docks 19, Fishing Jetty 20, **Privies 21**, **Parking Lots 26**, Entry Points 9 | MDC | https://gisblue.mdc.mo.gov/arcgis/rest/services/Discover_Nature/Area_Feature_Layers/MapServer?f=pjson ; item info https://gisblue.mdc.mo.gov/arcgis/rest/services/Discover_Nature/Area_Feature_Layers/MapServer/info/iteminfo?f=pjson | ArcGIS REST (MapServer + FeatureServer) | RESTRICTED | licenseinfo: identical text to #1. accessinformation: "Missouri Department of Conservation". Description: "This data service provides a set of layers representing publicly accessible features managed on conservation areas and for use in public facing Discover Nature application." | Privies: `Area_ID`, `ADA`; Parking: `Surface`, `Allows_Trailers`, `ADA`; all keyed by `Area_ID` | 553 ramps, 203 docks, 150 jetties, 463 privies, 3,067 parking lots, 1,076 entry points | Point; join by `Area_ID` to the area and its lakes | Unknown | **Do** for restroom/parking flags (use #3 or #4 for ramps, not both) | Low |
| 5 | **Conservation Area Boundaries / Centroids** (layers 5 / 4), MRAP Lands (1) | MDC | https://gisblue.mdc.mo.gov/arcgis/rest/services/Discover_Nature/MDC_Administrative_Areas/MapServer ; metadata https://gisblue.mdc.mo.gov/arcgis/rest/services/Discover_Nature/MDC_Administrative_Areas/MapServer/5/metadata ; item info …/MapServer/info/iteminfo?f=json | ArcGIS REST | RESTRICTED | Service: "boundary and point location data for Missouri Department of Conservation administered areas designated for display to the public." Metadata `useLimit` (pubDate 2017-09-15): "Although all data in this data set have been compiled by the Missouri Department of Conservation, no warranty, expressed or implied, is made by the department as to the accuracy of the data and related materials. The act of distribution shall not constitute any such warranty, and no responsibility is assumed by the department in the use of these data or related materials." No other constraint tags. | `Area_ID`, `Area_Name`, `County`, `Acreage`, `Public_Site`, `Sum_Link`, `Map_Link`, `Brochure_Link`, `Reg_Link` (per-area regulations page, where hours are posted) | 1,048 areas; MRAP 36 private tracts open to the public | Polygon: lake inside an area → public land | Unknown | **Do** (public land + area link). MRAP: owner review (private land, yearly enrolment) | Low |
| 6 | **Rod & Reel Loaner Location** (layer 10) | MDC | https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/10 | ArcGIS REST | RESTRICTED | Same licenseInfo as #1 | `Address`, `City`, `Telephone`, `Partner` (organisations, e.g. libraries/parks), `County`, point | 141 sites | Point (not a lake; "borrow a rod near you") | Unknown | **Owner review**: great for beginners, but it's not a lake fact; check that `Partner`/`Telephone` are organisations only | Low |
| 7 | **Fishing Prospects** (annual reports per lake, e.g. Truman, Table Rock, Stockton, Lake of the Ozarks, Mark Twain, Little Dixie, Long Branch; plus "St. Louis Urban Fishing Program Lakes") | MDC | **Not opened** (robots.txt). From search: https://mdc.mo.gov/fishing/fishing-prospects/reports/truman-lake-prospect-report , https://mdc.mo.gov/fishing/fishing-prospects/areas/truman-lake , https://mdc.mo.gov/fishing/fishing-prospects/areas/st-louis-urban-fishing-program-lakes | HTML pages only | RESTRICTED | Site: "Copyright ©2026 Conservation Commission of Missouri. All Rights Reserved." (already recorded in docs/data-sources.md, read 2026-11-01). Terms of use page https://mdc.mo.gov/terms-use **not opened**; search snippet paraphrases it as forbidding reproduction of the site's text, images or videos without written permission | Lake, species named in the forecast, year (facts only) | Big reservoirs + some small lakes; total number unknown | Name only (+ area page) | Yearly (spring) | **Owner review**: best "confirmed species" source for big lakes, but needs mdc.mo.gov HTML | Medium (HTML, ~10 s per page) |
| 8 | Stocking records (statewide, by lake) | MDC | Not found | — | — | No dataset, table or export found. Stocking appears only in news releases, hotlines and the Trout Lakes layer (#2). A private-hatchery list (Missouri Fish Producers PDF) is not MDC stocking. | — | — | — | — | **Don't** (nothing to import beyond #2) | — |
| 9 | CAP (Community Assistance Program) lakes list | MDC | Not found as a list; search shows a "MDC and Community Assistance Program (CAP) Lakes" heading on https://mdc.mo.gov/fishing/where-fish/urban-fishing (not opened) | — | RESTRICTED | as #7 | — | MDC annual review (per search) gives CAP lakes 10,548 acres | Probably inside #1 (partner lakes MDC manages) — **unverified** | — | **Owner review**: check in a browser whether CAP lakes are in layer 5 | — |
| 10 | mo.gov / data.mo.gov data policy | State of Missouri (Office of Administration) | https://mo.gov/data-policy | — | n/a for MDC | "By using data made available through this site, the user agrees to all the conditions stated in the following paragraphs"; "The data made available here has been modified for use from its original source, which is the State of Missouri."; footer "© 2026 State of Missouri. All rights reserved." | — | No MDC fishing dataset found on data.mo.gov | — | — | Not a source; noted because it doesn't grant an open licence either | — |
| 11 | **PAD-US 4.1 Public Access** | USGS GAP | https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/PADUS_Public_Access/FeatureServer/0 (counts only) | ArcGIS REST (as for CA/TX/GA/MI) | PD | Already recorded in docs/data-sources.md: "Public Domain." | open / restricted, area name, manager | MO bounding box (includes slivers of neighbouring states): 4,660 OA, 885 RA, 1,674 XA. **MDC conservation areas are mostly coded RA with manager "Unknown"** (351 units named "…Conservation Area" are RA; only 8 are OA) | Polygon | ~yearly | **Do**, but it under-counts MDC land as "restricted"; #5 must override | Low (existing `padus_import.py`) |
| 12 | **USGS NAS** | USGS | https://nas.er.usgs.gov/api/v2/occurrence/search?state=MO&group=Fishes&limit=1 | API | PD | Already recorded: federal data, citation in footer | species, year, coords | MO records exist (first hit: Bighead Carp, Missouri River). Total not counted; mostly non-native carps and river records, few lakes | Coordinates | Continuous | **Do** (cheap, existing importer) but expect few lake hits | Low |
| 13 | **GBIF** (CC0 + CC BY only) | GBIF | https://api.gbif.org/v1/occurrence/search?gadmGid=USA.26_1&taxonKey=… (counts only) | API | OPEN (per record) | Already recorded (ADR 0012) | species, year, coords | Sample, MO with coordinates: largemouth bass 634 (626 CC0/CC BY), bluegill 1,589 (910 CC0/CC BY, 679 NC), channel catfish 641 (400 CC0/CC BY). Many are stream samples | Coordinates | Continuous | **Do** ("reported" species); guess: a few hundred lakes get ≥1 sport fish | Low (existing importer) |
| 14 | **Child life-jacket law**: RSMo 306.220 | Missouri General Assembly (Revisor of Statutes) | https://revisor.mo.gov/main/OneSection.aspx?section=306.220 | HTML | RESTRICTED (page: "©Missouri Legislature, all rights reserved."; the law itself is a fact) | — | Fact: children **under 7** on any watercraft on Missouri waters must wear a USCG-approved PFD, except in a fully enclosed part of the boat; class C misdemeanor. Version effective Aug. 28, 1989. Bills to raise it to under 12 ("Hannah's Law", e.g. SB 1216 in 2026) found in search only in committee, not law | statewide | — | Rarely | **Do** (fact + link, our own words) | Trivial |
| 15 | **Ice safety page** | Missouri Division of Fire Safety (Dept. of Public Safety) | https://dfs.dps.mo.gov/safetytips/water-ice.php | HTML | link only | Footer: no copyright line, only Privacy Policy / Accessibility / Contact Us | — | statewide | — | — | **Do** (link only). MDC's page https://mdc.mo.gov/fishing/get-started-fishing/ice-fishing found by search, **not opened**: owner to check | Trivial |
| 16 | RIDB / Recreation.gov (Corps of Engineers lakes: Truman, Table Rock, Stockton, Mark Twain, Smithville…) | Recreation.gov (federal) | https://recreation.gov/use-our-data | API (needs an API key: account creation, so owner) | OPEN? (owner review) | "there's no need to contact us before incorporating Recreation.gov data into your system"; asks to "provide a link to Recreation.gov and acknowledge credit"; no licence named. Search says data.gov lists it as CC BY 4.0 (page returned 404, not verified) | facilities, ramps, campgrounds on federal lakes | National | Coordinates | Continuous | **Owner review** (optional; the big Corps lakes also have OSM ramps) | Medium |

Not sources (per the rules): forums, Reddit, Fishbrain, Navionics, Google Maps.
`gisbluetest.mdc.mo.gov` (a test server that showed up in search) was not used:
production only.

## 需要人工审核

1. **MDC 的 GIS 图层没有许可证，只有免责声明。** gisblue.mdc.mo.gov 上所有图层的 licenseInfo 都是同一句："Although all data in this data set have been compiled by the Missouri Department of Conservation, no warranty, expressed or implied, is made by the department as to the accuracy of the data and related materials. The act of distribution shall not constitute any such warranty, and no responsibility is assumed by the department in the use of this data or related materials."（https://gisblue.mdc.mo.gov/arcgis/rest/services/Aquatic/MO_Fishing_Interactive_Map/MapServer/info/iteminfo?f=json）。按规则 2 这是“没写许可证”→ RESTRICTED，只存事实（位置、名字、有无厕所/停车）加链接，和 TPWD 下水坡道、佐治亚 WRD 的做法一样。请确认。
2. **mdc.mo.gov 的 robots.txt 点名禁止 `anthropic-ai` 和 `Claude-Web`**（https://mdc.mo.gov/robots.txt），对其他程序要求间隔 10 秒、不抓带 `?` 的网址。是否允许 FishEye 自己的程序（不是 AI 代理）抓 mdc.mo.gov 的钓鱼预测、区域规定页面？还是只由人在浏览器里看、手工记事实？这决定第 7 项能不能做。
3. **MDC 网站条款没能打开。** https://mdc.mo.gov/terms-use 因为上面的 robots.txt 没打开；搜索摘要说它禁止未经书面许可复制网站的文字、图片、视频。请在浏览器里读一遍原文，确认“只存事实 + 链接”没有问题。
4. **图层里有员工姓名。** `HCOLLTEXT`（如样本行里的负责生物学家）和 `Contact` 字段是 MDC 员工名字。导入时必须不取这两个字段（规则 8）。
5. **钓竿借用点（第 6 项）**：字段有地址、电话、合作单位。看样本应是图书馆、公园等机构，但没逐条看；导入前确认没有个人电话或姓名。另外这不是“湖”的数据，要不要在出行规划里用由老板定。
6. **MRAP 私人土地**（36 块，私人地主拿补贴开放给公众，每年续约）：算不算“对公众开放”？建议显示为“通过 MDC 的 MRAP 项目开放”，并提示看当年状态。
7. **PAD-US 把密苏里的保护区大多标成 RA（受限）。** 只用 PAD-US 的话，很多 MDC 湖会被当成“不开放”。建议 MDC 图层优先于 PAD-US；请确认这个覆盖规则。
8. **CAP 社区湖是否都在第 1 项图层里**，没法验证（名单在 mdc.mo.gov 上）。
9. **RIDB**：要注册 API key（等于建账户，需老板自己做），许可证 data.gov 页面打不开，没核实。

## 结论（中文）

**密苏里能开放出行规划，但“确认有鱼”的证据偏少，需要老板先拍板第 1、2 条审核项。**

- **“能不能去”这一条很好满足。** MDC 的 GIS 服务结构化、有坐标：1,074 个 MDC 管理的公共水域（多边形，可以直接和 OSM 湖对上）、556 个下水坡道、206 个钓鱼码头、151 个钓鱼栈桥、463 个厕所、3,067 个停车场（含能否停拖车）、1,048 个保护区边界和规定页面链接。比密歇根的数据还全，岸钓点（码头、栈桥）也有。许可证是“没写”，按 RESTRICTED 只存事实加链接。
- **“有什么鱼”是短板。** 没找到全州按湖的放流记录。机器可读的只有：冬季虹鳟放流湖（约 40 个城市湖，确认有虹鳟）；“MDC 管理鱼群”这一事实可以把湖标成 verified，但不带鱼种。确认鱼种最好的来源是 MDC 的年度钓鱼预测（大水库和部分小湖），但它只在 mdc.mo.gov 网页上，而那个网站的 robots.txt 禁止 AI 代理。其余靠 GBIF（CC0/CC BY）和 USGS NAS 的“有人报告过”，估计能覆盖几百个湖，很多记录在河里。
- **缺的：** 按湖的鱼种清单（官方）、放流记录、CAP 湖名单的确认、开放时间（在每个保护区的规定页里，也在 mdc.mo.gov 上）。
- **儿童救生衣**：7 岁以下在任何船上必须穿（RSMo 306.220，有链接）。**冰面安全**：用密苏里消防安全处的页面链接。

**建议导入顺序：**
1. MDC 管理水域（第 1 项）+ 保护区边界（第 5 项）→ 湖标 verified / open，链接到保护区页面。
2. MDC 坡道、码头、栈桥、厕所、停车（第 3、4 项）→ 官方入口，岸钓判断。
3. 冬季虹鳟湖（第 2 项）→ 确认有虹鳟。
4. PAD-US（已有程序，但 MDC 数据优先）、GBIF、NAS（已有程序）→ “报告过”的鱼。
5. 老板同意后：钓鱼预测的鱼种事实（第 7 项），以及钓竿借用点（第 6 项）。

第 1–4 步都用现有的导入程序模式（ArcGIS REST，像 mi_dnr_import.py），估计 1–2 天；不碰 mdc.mo.gov 网页。没有第 5 步时，大多数湖的鱼只会显示“有人报告过”，规划器能用，但“确认有鱼”的湖不多。
