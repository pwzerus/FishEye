# Florida (FL): data sources for the trip planner

Researched 2026-12-18. Phase 1 only: terms, metadata and description pages were read;
nothing was downloaded in bulk, nothing was imported. Counts come from single
`returnCountOnly` / `returnDistinctValues` queries on FWC's ArcGIS services and
`limit=0` count queries on the GBIF and NAS APIs (one request each, 1–3 s apart,
User-Agent naming FishEye and its contact address). One stocking-summary PDF
(FY 2023-24) was opened to see its layout.

Local database today (read-only check, `fishpilot_dev.db`): 2,584 FL lakes from OSM
(791 over 0.4 km²), 353 OSM access points (309 boat ramps, 34 bank, 10 piers, all
`osm_reported`), 715 OSM coastal spots. No PAD-US, no species links, no occurrences,
no stocking for FL yet.

## The terms that decide everything

1. **FWC GIS layers (gis.myfwc.com, catalogued on geodata.myfwc.com)** carry FGDC/ArcGIS
   metadata written by FWC-FWRI. The boat-ramp and Fish Management Area layers both say,
   in `useLimit` / `distliab`:
   > "This data set is in the public domain, and the recipient may not assert any
   > proprietary rights thereto nor represent it to anyone as other than a FWC-FWRI
   > produced data set; it is provided "as-is" without warranty of any kind, ..."

   and in `useLimit` / `licenseInfo`:
   > "Acknowledgement of the FWC-FWRI (Florida Fish and Wildlife Conservation
   > Commission-Fish and Wildlife Research Institute) as the data source would be
   > appreciated in any products developed from these data, ..."; "If any data are
   > modified or adjusted, please share the edited information with FWC."; "These data
   > are not to be used for navigation."; "Metadata must be distributed with the data set."

   The FMA layer adds "FWC-FWRI must be credited." and (`othConsts`) "Available without
   restriction." → **Class: OPEN** (state data stating public domain; credit
   "Data: FWC-FWRI"). See review items 1–2 for "Metadata must be distributed".
   - Read at: https://gis.myfwc.com/mapping/rest/services/Open_Data/FWC_Florida_Boat_Ramp_Inventory/MapServer/4/metadata,
     https://gis.myfwc.com/hosting/rest/services/Open_Data/Fish_Management_Areas_Florida/MapServer/3/metadata,
     https://www.arcgis.com/sharing/rest/content/items/1f95492ed263499f8faff1874f3de4ca?f=json,
     https://www.arcgis.com/sharing/rest/content/items/bcd7aee1108a4e01b6c9bf32f5cbadbc?f=json
   - robots.txt: gis.myfwc.com has none (404); geodata.myfwc.com:
     `Crawl-delay: 60`, disallows `/sites/ /admin/ /sessions/ /groups/ /people/ /workspace/`
     (REST services are on gis.myfwc.com, not affected).

2. **myfwc.com web pages and PDFs** (forecasts, FMA rules, Fish Orlando, stocking
   summaries). No terms-of-use or licence page found. Footer: "Copyright 1999 - 2026 State
   of Florida." robots.txt (https://myfwc.com/robots.txt) sets for `User-agent: *`
   `Content-Signal: search=yes,ai-train=no,use=reference` and `Allow: /`, and disallows
   named AI crawlers (ClaudeBot, GPTBot, CCBot, ...). It states: "ANY RESTRICTIONS EXPRESSED
   VIA CONTENT SIGNALS ARE EXPRESS RESERVATIONS OF RIGHTS UNDER ARTICLE 4 OF THE EUROPEAN
   UNION DIRECTIVE 2019/790 ..." → **Class: RESTRICTED** (facts + link). See review item 3
   on the AI content signals.

3. **FWC stocking service behind the "Interactive Stocking Map"** (https://gis.myfwc.com/FishStock/):
   its layer https://gis.myfwc.com/hosting/rest/services/Projects_FWC/Fish_Stocking_Locations_Map/MapServer/0?f=pjson
   answered `499 "Token Required"` → **FORBIDDEN** (login). Not touched further. A copy on
   `gistest.myfwc.com` (a test server, `Hosted/Freshwater_Fish_Stocking_Table`) showed up in
   search results; not opened, treated as internal.

## Source table

| # | Name | Agency | Access | Class | Licence quote and URL | Useful fields | Coverage | Match to our lakes | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Freshwater stocking summaries ("Completed Stockings"), FY 2008-09 to 2023-24 | FWC Division of Freshwater Fisheries Management | PDF, one per fiscal year, listed on https://myfwc.com/fishing/freshwater/stocking/ (e.g. https://myfwc.com/media/nmlbwv21/stockingsummary2024.pdf) | RESTRICTED | No licence; page footer "Copyright 1999 - 2026 State of Florida." (https://myfwc.com/fishing/freshwater/stocking/) | Per species block: region, county, waterbody name, number stocked, hatchery. Fiscal year from the file. No dates, no coordinates, no IDs. | FY 2023-24: 218 rows, ~168 county+water pairs; species: bluegill, redear, Florida largemouth bass, channel catfish, sunshine / striped bass, black crappie, yellow perch (+ grass carp, gambusia, which are not sport fish). 16 years available. | Name + county only. Many names end in "FMA" → match to FMA polygons (row 3) first, then "one lake of that name in that county" like `mi_dnr_import`. Parks/storm ponds/AFB ponds will not match. | **Do** (facts + link: species + fiscal year). Effort: medium (PDF table parsing with `pdftotext -layout`, 16 files, name matching). |
| 2 | Fish Stocking Locator / `Fish_Stocking_Locations_Map` service | FWC | ArcGIS service, token required | FORBIDDEN | `{"error":{"code":499,"message":"Token Required"}}` at https://gis.myfwc.com/hosting/rest/services/Projects_FWC/Fish_Stocking_Locations_Map/MapServer/0?f=pjson | (unknown) | (unknown) | (would have points) | **Don't.** Ask FWC (GISLibrarian@myfwc.com) whether a public layer exists. |
| 3 | Fish Management Areas Florida | FWC-FWRI | ArcGIS MapServer layer, JSON/GeoJSON query, max 2,000 per request: https://gis.myfwc.com/hosting/rest/services/Open_Data/Fish_Management_Areas_Florida/MapServer/3 (hub item bcd7aee1108a4e01b6c9bf32f5cbadbc) | OPEN (states public domain) | "This data set is in the public domain, and the recipient may not assert any proprietary rights thereto ..."; "FWC-FWRI must be credited."; "Available without restriction." (layer `/metadata`, item JSON) | NAME, ALTNAME, TYPE (`FMA` / `Lake`), COUNTY, REGION, polygon | 141 polygons; revised 2024-07-02; item modified 2026-11 | Polygons → spatial overlap with our OSM lakes (best possible). | **Do.** An FMA is water FWC manages for public fishing → `verified` + `public_access_status=open`. Effort: small. |
| 4 | FMA rules page | FWC | HTML, https://myfwc.com/fishing/freshwater/regulations/fish-management-areas/ (one page, expandable per region) | RESTRICTED | No licence; footer "Copyright 1999 - 2026 State of Florida." | Per FMA: county, open days/hours (e.g. sunrise-sunset), gas-motor bans, HP caps, check-in/permit needs, species bag limits | ~82 entries (NW 9, NE 23, NC 19, SW 25, S 6) | Name + county → FMA polygon (row 3) | **Owner review / later.** Hours and "no gas motors / permit needed" are useful facts for beginners, but hand-written paraphrase per FMA; rules change. Effort: medium. |
| 5 | Fishing sites & forecasts (per-water pages) | FWC | HTML, https://myfwc.com/fishing/freshwater/sites-forecasts/ → regions `/nw/ /ne/ /nc/ /sw/ /s/` → one page per water (e.g. https://myfwc.com/fishing/freshwater/sites-forecasts/nc/lake-santa-fe/) | RESTRICTED | No licence; footer as above; robots.txt content signal `use=reference` | County, acreage, "Popular Species" list, quarterly forecast text (not stored) | ~65 waters (NW 18, NE 18, NC 13, SW 11, S 5), big lakes, chains, rivers. No survey year printed. | Name + county; chains and rivers need hand mapping | **Do** (species as "agency lists species", link to page; no year → show as current FWC page). Effort: small-medium (65 pages, one at a time, 5 s apart). |
| 6 | FWC Florida Boat Ramp Inventory | FWC-FWRI (2009 study, maintained since) | ArcGIS MapServer, JSON/GeoJSON, max 2,000: https://gis.myfwc.com/mapping/rest/services/Open_Data/FWC_Florida_Boat_Ramp_Inventory/MapServer/4 (hub item 1f95492ed263499f8faff1874f3de4ca) | OPEN (states public domain) | `useLimit`: "This data set is in the public domain, ..."; `licenseInfo`: "Acknowledgement of the FWC-FWRI ... as the data source would be appreciated ..." (layer `/metadata`, item JSON) | RampName, WaterBodyName, WaterType (Freshwater / Salt or Brackish), Status (Open for Business / Temporarily / Permanently Closed / Destroyed / ...), AccessType, PrimaryAdminEntity, Hours, isFeeRequired, FeeAmount, ParkingSurface, Trailer/Vehicle spaces, RestroomType, isRestroomAccessible, AccessibilityLevel, DockType, Latitude, Longitude, URL | 2,628 ramps, 1,599 freshwater; item modified 2026-03 | Coordinates + WaterBodyName → nearest lake within a radius, like `tpwd_ramp/`, `mi_bas/` | **Do.** Confirmed public boat ramps with parking, restrooms, fee, hours. Keep only `Status='Open for Business'` and freshwater. Note: includes commercially operated ramps "open to the public", fee may apply. Effort: small. |
| 7 | Fishing Piers, Jetties, and Bridges - Public (used by "Florida Fishing Pier Finder") | FWC (item owned by an FWC staff account in org z6TmTIyYXEYhuNM0) | ArcGIS FeatureServer: https://services2.arcgis.com/z6TmTIyYXEYhuNM0/arcgis/rest/services/Fishing_Piers_Jetties_and_Bridges_Public/FeatureServer/0 (item 6158f62bd4fc411f82e5d9dc58ad9238) | RESTRICTED (no licence stated) | Item JSON https://www.arcgis.com/sharing/rest/content/items/6158f62bd4fc411f82e5d9dc58ad9238?f=json: `licenseInfo` none, `accessInformation` none; snippet only: "This data set shows known public access fishing piers." | Name, Water_Body, Pier_Jetty, Managing_E, Hours, Days, Restrooms, Fish_Table, Lights, Handicap_A, Bait_and_T, Park_Entra (fee), Pier_Entra (fee), License_Pr, LatDD/LonDD, Status | 640 points, mostly coast (no fresh/salt field) | Coordinates → nearest lake; freshwater ones are a minority | **Owner review.** Facts + link would be allowed under rule 3, but our coastal map already has OSM piers; worth it only for the inland ones. Effort: small. |
| 8 | Fish Orlando! (urban ponds and lakes) | FWC | HTML, one page: https://myfwc.com/fishing/freshwater/sites-forecasts/fish-orlando/; brochure PDF | RESTRICTED | No licence; footer as above | 19 waters in Orange County in groups (urban ponds 4, big lakes 4, "Fab Five" 5, others 6); species named; a few piers/ramps mentioned; no coordinates | Orlando area only | Name + county → OSM lake / park pond | **Do** (small): mark as FWC-managed urban fishing water, species facts + link. Effort: small (one page, by hand). |
| 9 | Angler Guide to Jacksonville Area Ponds | FWC | PDF linked from https://myfwc.com/fishing/freshwater/sites-forecasts/nc/ | RESTRICTED | No licence; footer as above | Pond names (most are FMAs, e.g. Oceanway, Huguenot Pond, Crystal Springs FMA) | Duval/Clay area | Via FMA polygons (row 3) | **Covered by row 3**; PDF not needed. |
| 10 | FWC "Freshwater Fishes of Florida - 1956-2000" on GBIF | FWC (published to GBIF) | GBIF API (our existing `gbif_occurrence_import`) | OPEN (CC0) | GBIF dataset API https://api.gbif.org/v1/dataset/c5126b60-6dc3-428b-b479-15a921199da1: `"license": "http://creativecommons.org/publicdomain/zero/1.0/legalcode"` | species, year, coordinates, waterBody (e.g. "HELLEN BLAZES, LAKE"), county | 69,111 records (67,311 with coordinates), 1956-2000, most 1990s; ≥332 distinct waterBody names, ≥118 named lakes | Coordinates | **Do (it already comes in with the GBIF import)**, but as "reported, year ≤ 2000". Effort: none extra. |
| 11 | Lakes and Ponds - Long-Term Fish Monitoring (2017/2018 analyses) | FWC, on ScienceBase (Landscape Conservation project) | ScienceBase item https://www.sciencebase.gov/catalog/item/60073beed34e162231fb1a41 (zip, not downloaded) | Owner review (no rights field) | Item JSON `rights`: none; no licence text found | Indicator metrics per lake (not opened) | ~50 waters monitored since 2006 (per FWC LTM page, from search result) | Probably coordinates | **Owner review**, low priority; indicator scores, not species lists. |
| 12 | Bathymetry of Select Lakes in Florida | FWC-FWRI | ArcGIS layer (item 68fbc06232164ce6b6b0d046e906b885) | FORBIDDEN for our use | `licenseInfo`: "These data are intended for general aquatic environmental management purposes only. Any other use is prohibited. ... No portion of these data can be used to plan, calculate, define, or perform watercraft navigation, ... recreational activitie[s]" (https://www.arcgis.com/sharing/rest/content/items/68fbc06232164ce6b6b0d046e906b885?f=json) | depth contours | select lakes, 2005-2011 | polygons | **Don't.** |
| 13 | PAD-US Public Access | USGS GAP | existing `padus_import` (feature service) | PD | already recorded in docs/data-sources.md | open / restricted, area name, manager | FL not imported. FL has much public land (national forests, state forests, WMAs, Everglades, state parks); by analogy with GA (~9% of OSM lakes open) and MI (~19%), expect roughly 10-20% of FL's 2,584 lakes, i.e. ~250-500 lakes. Not measured. | coordinates | **Do** (run the existing importer for FL). Effort: tiny. |
| 14 | USGS NAS | USGS | existing importer, `state=FL&group=Fishes` | PD | already recorded | non-native fish only: species, year, coordinates, HUC | ~20,000-25,000 FL fish records (offset 20,000 returns a row, 25,000 none) - the most of any state we've checked; mostly South Florida canals (peacock bass, tilapias, oscars, ...) | coordinates | **Do** (existing importer). Few native sport fish (bass, bream are native here), so it adds little to "which fish in this lake" outside South FL. |
| 15 | GBIF, CC0 + CC BY only | GBIF | existing importer | OPEN per record | already recorded | species, year, coordinates | Spot check, records in Florida with coordinates: Largemouth Bass 10,876 total, 6,081 CC0 + 378 CC BY (4,417 CC BY-NC dropped); Bluegill 11,710 total, 6,119 CC0 + 470 CC BY. ~80% of the CC0/BY ones are the FWC 1956-2000 dataset (row 10). | coordinates | **Do** (existing importer). Recent (post-2000) commercial-safe records are thin: mostly iNaturalist CC BY / CC0. |
| 16 | Child life-jacket rule | Florida Legislature / FWC | link only | fact + link | Fact: on a vessel under 26 ft, every child under 6 must wear a USCG-approved life jacket while the vessel is underway (underway = except anchored, moored, made fast to shore, or aground). Also applies to canoes/kayaks/paddleboards per FWC. Sources: Fla. Stat. 327.50(1)(b) https://www.flsenate.gov/Laws/Statutes/2026/327.50 ; FWC summary https://myfwc.com/boating/regulations/ (states "up to date as of July 2025") | - | statewide | - | **Do** (add to the child life-jacket facts, link both). |
| 17 | Ice safety | - | - | - | Not applicable (no ice fishing in Florida). | - | - | - | **Skip.** |

Seen but not pursued: Fish Range Finder (https://gis.myfwc.com/fishrange/, species ranges, not opened);
USF Water Atlas "FL Lake Atlas" (linked from FWC; a university site, terms not checked);
TrophyCatch (record program, angler names and "big fish" content; outside our rules);
"Top Spots" species pages and PDF map (same RESTRICTED terms as row 5, overlaps it);
Florida Fish Attractors page (`/sites-forecasts/fish-attractors/`, not opened; GA's attractors
are already in our DB, FL's could be a later item).

## 需要人工审核

1. **"Metadata must be distributed with the data set"**（FWC 坡道层和 FMA 层的 `useLimit`）。
   我们只在网站上显示事实，不把数据集转发给别人；但如果以后把合并后的数据库给别人，这条要遵守。
   另有 "If any data are modified or adjusted, please share the edited information with FWC"（请求，不是条件）。
   来源：https://gis.myfwc.com/mapping/rest/services/Open_Data/FWC_Florida_Boat_Ramp_Inventory/MapServer/4/metadata
2. **坡道层的 licenseInfo（ArcGIS 条目）里没有 "public domain" 字样**，只有致谢请求和免责声明；"public domain"
   写在同一图层的 FGDC 元数据 `useLimit` 里。两处不矛盾，我按 OPEN 归类，请确认。
   来源：https://www.arcgis.com/sharing/rest/content/items/1f95492ed263499f8faff1874f3de4ca?f=json
3. **myfwc.com 的 robots.txt 内容信号**：`ai-train=no`、`use=reference`，并点名禁止 ClaudeBot、GPTBot 等 AI 爬虫，
   声明这是欧盟 DSM 指令第 4 条的权利保留。`ai-input`（RAG 用）没写，按它自己的说明“既不授权也不限制”。
   影响：导入程序用 FishEye 自己的 UA、只存事实可以；但**不要把 FWC 网页原文喂给 Ask 的 AI 或检索库**，
   这一点请老板定。来源：https://myfwc.com/robots.txt
4. **钓鱼栈桥层（行 7）没有任何许可证**，条目属于 FWC 员工个人账号（在 FWC 的组织里）。按规则只能事实 + 链接；
   要不要做请定。来源：https://www.arcgis.com/sharing/rest/content/items/6158f62bd4fc411f82e5d9dc58ad9238?f=json
5. **ScienceBase 长期监测数据（行 11）没有 rights 字段**。来源：https://www.sciencebase.gov/catalog/item/60073beed34e162231fb1a41
6. **放流的逐次记录服务要 token（行 2）**，`gistest.myfwc.com` 上的测试副本没打开。是否写信问 FWC
   （GISLibrarian@myfwc.com）要公开版本，请老板决定。
7. **坡道数据包含“对公众开放的商业经营坡道”**（metadata 原话 "commercially operated facilities"，可能收费）。
   显示时要写“可能收费”，或只取政府管理的（PrimaryAdminEntity），请定。
8. **FMA 规则页（行 4）**：开放时间、禁汽油马达、要登记/许可证这些对新手很有用，但每个 FMA 都要手写转述，
   规则常改。做不做、做多少请定。

## 结论（中文）

**佛罗里达可以开放出行规划**，条件比佐治亚好，接近密歇根：

- **① 能不能去**：FWC 坡道清单（1,599 个淡水坡道，带坐标、停车、厕所、收费、开放时间，元数据写明 public domain，OPEN）
  + FMA 边界（141 个 FWC 管理的钓鱼水域，多边形，public domain，OPEN）+ PAD-US（现有程序直接跑）。
  这三样足够判断“对公众开放”，FMA 还能直接把湖标成 verified。
- **② 湖里有什么鱼**：
  - “确认有”：FWC 放流年报 PDF（2008-2024，每年约 170 片水域，RESTRICTED，只存鱼种 + 年份 + 链接）
    + 约 65 个“钓鱼预测”水域页的常见鱼种（RESTRICTED）+ Fish Orlando 19 片水域。估计能确认 300 片左右的水域，大湖基本都有。
  - “报告过”：GBIF（其中 FWC 自己发布的 1956-2000 年 CC0 数据集有 6.9 万条，是主力，但都是 2000 年以前）
    + USGS NAS（约 2 万条，多为南佛罗里达运河里的外来鱼）。
- **缺什么**：没有可公开读取的逐次放流记录（有坐标的那个服务要登录，不能碰）；没有“家庭/儿童钓鱼点”官方清单，
  最接近的是 FMA（杰克逊维尔的城市池塘都是 FMA）和 Fish Orlando；岸钓点只有 FWC 栈桥层（无许可证，待审）和 OSM；
  2000 年以后的开放许可鱼类记录少。也没有冰钓问题。
- **风险**：myfwc.com 的 robots.txt 明确保留 AI 训练权、`use=reference`，网页原文绝不能进 AI；放流 PDF 只有名字和县、
  没有坐标，私人社区池塘、军事基地池塘会对不上（照密歇根的办法：对不上就列出来，不猜）；坡道含收费的商业坡道。

**建议导入顺序**：
1. PAD-US（现有程序，FL）+ GBIF（现有程序，CC0/CC BY，FL）+ USGS NAS（现有程序，FL）——零新代码。
2. FWC FMA 多边形（OPEN）：湖标 verified + open。
3. FWC 坡道清单（OPEN）：只取淡水、`Open for Business`，作为 confirmed_public 入口，带停车/厕所/收费/时间。
4. FWC 放流年报 PDF（RESTRICTED，事实 + 链接）：先最近 8 年（FY2016-17 起，与密歇根一致），FMA 名字先对多边形。
5. FWC 钓鱼预测页约 65 个 + Fish Orlando（RESTRICTED，事实 + 链接），一页一页、5 秒间隔。
6. 待审后再说：栈桥层、FMA 规则（开放时间/马达限制）、给 FWC 写信要逐次放流数据。
