# New York (NY): data sources for the trip planner

Researched 2026-12-18. Phase 1 only: terms, metadata and description pages were read;
nothing was downloaded in bulk, nothing was imported. Row counts come from single
`$select=count(*)` / group-by queries against the Socrata API (one request each), and
two sample rows were looked at to see the name format.

Local database today (read-only check, `fishpilot_dev.db`): 4,219 NY lakes from OSM
(all `unknown` access but 3 `likely_private`), 658 OSM access points (538 boat ramps,
117 bank, 3 piers). No PAD-US, no species, no stocking for NY yet.

## The two sets of terms that decide everything

1. **OPEN-NY Terms of Use** (data.ny.gov, the state open-data portal), "LAST MODIFIED:
   March 8, 2013", read from https://data.ny.gov/download/77gx-ii52/application/pdf
   (linked from https://ny.github.io/open-data-handbook/publicuse.html):
   - Cover page: "Then use our government information however you wish, in private
     sector projects or in government collaborations, to generate useful apps or to
     evaluate our performance."
   - Cover page: "The OPEN NY Terms of Service do not contain restrictions requiring
     members of the public to use attribution, to re-post the license terms with any
     re-uses of the data, to impose share-alike or technical restrictions, nor require
     the public to obtain pre-approval before re-use of the data."
   - Terms: "You are welcome to freely download and use this Content as long as you
     abide by these Terms of Use"; "The State grants you a non-exclusive, revocable
     license to use the Content contained on this website in a manner consistent with
     the Terms of Use."; "Other terms ... may be imposed specifically on specific Content."
   - Under "Public Participation": "You must not create accounts with OPEN-NY or access
     the site through unauthorized means, including but not limited to, by using an
     automated device, script, bot, spider, crawler or scraper." (see review item 2)
   - robots.txt (https://data.ny.gov/robots.txt): `Crawl-delay: 1`; `/api/views/`,
     `/resource/` and `rows.csv` are not disallowed (only `/api/odata/`, `/OData.svc/`,
     `/tiles/`, browse filters and similar).
   - None of the DEC datasets below carries its own licence field (the views' JSON has
     no `license`/`licenseId`), so the OPEN-NY terms are the only terms on them.
   - **Class: OPEN** (state open-data terms that expressly invite private-sector apps,
     no attribution required; we credit "Data: New York State Department of
     Environmental Conservation" anyway). Like Michigan's "public record" layers.

2. **NYSDEC "Website Content Usage"** (dec.ny.gov),
   https://dec.ny.gov/about/website-usage-and-policies/website-content-usage
   - "Except for materials in the public domain, all of the content on the website"
     [is DEC's property and protected by copyright]; "The content and software on this
     site may be used for educational purposes."; "Any other use, including the
     reproduction, modification, distribution, transmission," [is prohibited]; "This
     site or any portion of this site may not be reproduced, duplicated, copied, sold,
     resold," [nor used commercially without DEC's express permission]; "Any DEC division
     or region can grant a request for permission to use DEC work, in writing".
     (Bracketed parts are paraphrase: the fetch tool returned the page in pieces.)
   - **Class: RESTRICTED (facts + link)**, and stricter in tone than TPWD: it names
     commercial use. See review item 1.

3. **DECinfo Locator** (DEC's interactive map and its ArcGIS services under
   `gisservices.dec.ny.gov/arcgis/rest/services/dil/...`),
   https://dec.ny.gov/maps/interactive-maps/decinfo-locator, "Terms and Conditions for
   Using DECinfo Locator": "You may not reuse the contents for commercial purposes."
   - **Class: NC. Do not use.** The same facts are on data.ny.gov under OPEN-NY.
   - Note for honesty: before reading these terms I opened the `dil_water_activities`
     service's layer metadata and ran one count and one distinct-AGENCY query on its
     Boat Launches layer (803 launches; agencies include Municipal, OPRHP, Canal Corp.,
     Federal, Private). No records were stored. Nothing more should be read from it.

## Source table

| # | Name | Agency | Access method | Class | Licence / terms quote + URL | Useful fields | Coverage | Match to our lakes | Update | Verdict | Effort |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Fish Stocking Lists (Actual): Beginning 2011**, https://data.ny.gov/d/e52k-ymww (metadata read at https://data.ny.gov/api/views/e52k-ymww.json) | NYSDEC (plus public stockings by Essex, Onondaga, Warren counties) | Socrata API / CSV export (official download) | OPEN | OPEN-NY ToU (above). No licence field on the dataset. Disclaimer field: "The number of stocked fish is an estimate, not an actual count." | year, county, town, waterbody, month, number, species, size_inches | 2011–2025, ~2,200–2,800 rows a year; 847–1,080 distinct waters a year (lakes, ponds, streams, rivers mixed). Next year's data "updated approximately mid-May the year following" | **Name + county + town only** (no coordinates, no water ID). Names look like "Accessible Pond 1", "Alder Creek", "Allegheny River": streams must be dropped, lakes matched by name within county | Annually | **Do** (confirmed: "DEC stocked X in YEAR") | M: name matcher with county/town; expect a sizeable unmatched list to review |
| 2 | **Current Season Spring Trout Stocking**, https://data.ny.gov/d/d9y2-n436 (https://data.ny.gov/api/views/d9y2-n436.json) | NYSDEC | Socrata API | OPEN | OPEN-NY ToU. Disclaimer: "These are planned stockings for the year reported. Actual stocking may differ depending on fish availability, weather conditions and other factors during the year of stocking." | year, dec_region, county, town, waterbody, date (season/month), number, species_name, size_inches | Current season; description says "over 309 lakes and ponds" and ~2,900 miles of streams | Name + county + town | Annually, mid-March | **Do later** (show as "planned this spring", never as confirmed) | S once #1 exists |
| 3 | **Recommended Fishing Lakes and Ponds**, https://data.ny.gov/d/mw8j-wduf (https://data.ny.gov/api/views/mw8j-wduf.json) | NYSDEC Bureau of Fisheries, Public Use Section | Socrata API | OPEN | OPEN-NY ToU. Limitations: "Although every effort has been made to ensure the accuracy of information, errors may be reflected in the data supplied." | water, acres_mile, boat_launc (type), owner (launch owner), ammenities (Fishing Pier / Marina / Boat Rental / Campsite), fish_speci ("Fish species present at waterbody"), ice_fishin, contourmap / weblink / spec_regs (DEC links), county, point_x, point_y | **320 lakes and ponds** statewide (the same 320 as DEC's I FISH NY freshwater guide). Time period field says "2012"; rows updated 2024-12 | **Coordinates** (+ name, county): best matcher in NY | As needed | **Do first** (confirmed species + DEC-listed public launch/pier) | S–M |
| 4 | **Boat Launch Sites by Waterbody**, https://data.ny.gov/d/icvg-v8xr (https://data.ny.gov/api/views/icvg-v8xr.json) | NYSDEC Bureau of Fisheries | Socrata API | OPEN | OPEN-NY ToU; no licence or disclaimer field | waterbody, sanitary_f (restrooms), car (car spaces), trail (trailer spaces), access (hand / trailer improved / trailer unimproved), point_x, point_y | **298 DEC launches on 186 waters** | Coordinates | As needed (time period "2009") | **Do** (confirmed public access, with restrooms and parking) | S |
| 5 | **Boat Launch Sites by State Parks or Marine Facility**, https://data.ny.gov/d/2gcg-hikh (https://data.ny.gov/api/views/2gcg-hikh.json) | NYS OPRHP (State Parks) | Socrata API | OPEN | OPEN-NY ToU; no licence field | name, category, region, county, facility_url, x, y | 79 sites (52 State Park, 26 Marine Facility, 1 Preserve) | Coordinates | As needed | **Do** (with #4) | S |
| 6 | **Points of Interest on Department of Environmental Conservation Lands**, https://data.ny.gov/d/yvkb-z58x (https://data.ny.gov/api/views/yvkb-z58x.json) | NYSDEC | Socrata API | OPEN | OPEN-NY ToU. Limitations: "Data are approximate. Certain points of interest which may exist on the ground may not currently be displayed." | facility, name, asset, latitude, longitude | Fishing-related assets only: 22 FISHING ACCESS SITE, 7 FISHING PIER, 9 ACCESSIBLE FISHING PIER, 5 ACCESSIBLE FISHING PLATFORM, 125 BOAT LAUNCH, 5 ACCESSIBLE HAND LAUNCH (+ parking lots, privies) | Coordinates | As needed | **Do** (shore access: piers/platforms count as `pier`/`bank`) | S |
| 7 | **Accessible Outdoor Recreation Destinations**, https://data.ny.gov/d/pt2v-9a3h (https://data.ny.gov/api/views/pt2v-9a3h.json) | NYSDEC Lands and Forests | Socrata API | OPEN | OPEN-NY ToU; note: "Points are approximate locations and may represent large areas." | name, feature (34 "FISHING"), fshpieretc (accessible pier / improved shoreline), privy, flshtoilet, boatlaunch, directions, point_x/y | Small (34 fishing sites) | Coordinates (approximate) | As needed | **Owner review / optional**. Has `inspectdby` (staff names) and `notes` ("Internal tracking..."): never fetch those columns (rule 8) | S |
| 8 | **Recommended Fishing Rivers And Streams**, https://data.ny.gov/d/jcxg-7gnm (https://data.ny.gov/api/views/jcxg-7gnm.json) | NYSDEC | Socrata API | OPEN | OPEN-NY ToU | name, fish_spec ("Stocked species"), public_acc (Shore Fishing / Public Fishing Rights / Boat Launch type), access_own, point_x/y | 546 access points on rivers and streams | Coordinates, but streams (our planner ranks lakes) | As needed | **Later** (only if the planner gains rivers; a few points are on lakes/reservoirs) | S |
| 9 | **Public Fishing Rights Parking Areas**, https://data.ny.gov/d/9vef-6whi (https://data.ny.gov/api/views/9vef-6whi.json) | NYSDEC | Socrata API | OPEN | OPEN-NY ToU; disclaimer: "Although every effort has been made to ensure the accuracy of information, errors may be reflected in the data supplied." | water, town, county, road, stocked_trout, trout_present, latitude, longitude, pdf_map_link | 435 parking areas on 131 trout streams | Coordinates (streams) | As needed | **Later** (streams) | S |
| 10 | **DEC per-lake survey reports** (regional pages, e.g. https://dec.ny.gov/things-to-do/freshwater-fishing/fisheries-management-research/region-7) | NYSDEC | HTML index + PDFs | RESTRICTED | DEC Website Content Usage (above) | lake, survey type, year, species caught (inside the PDF) | Region 7 alone links ~30 lake/reservoir/pond reports (Otisco, Cayuga, Skaneateles, Oneida, Owasco...); 9 regions, big lakes only | Name (+ region) | Irregular | **Don't now / owner review** (adds little to #1 and #3 for small lakes; DEC's page names commercial use) | L (PDF reading by hand) |
| 11 | **DEC Lake Contour Maps** (~400 PDFs), listed from https://dec.ny.gov/things-to-do/freshwater-fishing/places-to-fish | NYSDEC | PDF | RESTRICTED | DEC Website Content Usage. robots.txt disallows the listing `/places-to-go/maps` (allows `/places-to-go/maps/*`) | depth (facts) | ~400 lakes | Name | — | **Link only** (#3 already carries each lake's `contourmap` link) | — |
| 12 | **DEC "Places to fish" pages** (https://dec.ny.gov/things-to-do/freshwater-fishing/places-to-fish and regional subpages; Long Island/NYC page) | NYSDEC | HTML | RESTRICTED | DEC Website Content Usage. robots.txt disallows the `/places` listing (allows `/places/*`) | lake names, regional advice | — | Name | — | **Link only** (data.ny.gov has the structured version) | — |
| 13 | **DECinfo Locator services** (`gisservices.dec.ny.gov/.../dil/dil_water_activities/MapServer`: trout streams, stream access, parking, Fishing Pier/Platform, Boat Launches incl. municipal) | NYSDEC | ArcGIS REST | **NC** | "You may not reuse the contents for commercial purposes." https://dec.ny.gov/maps/interactive-maps/decinfo-locator | — | 803 launches (all agencies) | — | — | **Don't** | — |
| 14 | **PAD-US 4.1 Public Access** (existing `padus_import.py`) | USGS GAP | ArcGIS FeatureServer (already used) | PD | Already in docs/data-sources.md | open / restricted, unit name, manager | Not measured per state: the service's `ST_Name` field is "Not Applicable" in a test query, so NY counts need the importer's spatial run. NY has large public estates (Adirondack and Catskill Forest Preserve, state forests, WMAs), so a high share of the 4,219 OSM lakes upstate should fall on open land; few on Long Island / NYC | Spatial (existing) | — | **Do** (existing tool, `--state NY`) | XS |
| 15 | **USGS NAS** (existing importer) | USGS | API | PD | Already in docs/data-sources.md | species, year, coords | **Not measured**: nas.er.usgs.gov answered 403 to this research tool (API and state page). The importer worked for CA; try it locally | Spatial | — | **Do** (existing tool) | XS |
| 16 | **GBIF** (existing importer, CC0 + CC BY only) | GBIF | API | per record | Already in docs/data-sources.md | species, year, coords, licence | NY, with coordinates: sunfish & bass family (Centrarchidae) 24,104 records — CC BY 4.0 16,152, CC0 2,698, CC BY-NC 5,254 (78% usable); trout & salmon family (Salmonidae) 11,457 — CC BY 9,577, CC0 707, CC BY-NC 1,173 (90% usable). Share inside lakes (vs streams, Great Lakes, Hudson) unknown until the spatial match | Spatial | — | **Do** (existing tool) | XS |
| 17 | **Child life jackets (fact)**: NYS Navigation Law §40.1(d): under 12 must wear a USCG-approved life jacket on boats 65 ft or less, unless in a fully enclosed cabin. Also §40.1(e): everyone on boats under 21 ft must wear one from Nov 1 to May 1 | NYS OPRHP | PDF (fact + link) | RESTRICTED (fact) | Source: "PFD Laws for New York", https://www.parks.ny.gov/documents/recreation/boating/PFDLawsofNewYork.pdf (no licence on the leaflet) | age 12, ≤65 ft, cabin exception; Nov 1–May 1 rule | Statewide | — | — | **Do** (store fact + link; the cold-season rule is worth a winter warning) | XS |
| 18 | **Ice safety (link only)**: DEC Ice Fishing page, which has an "Ice Safety" section (3–4 in. solid ice minimum, thickness table) | NYSDEC | HTML | RESTRICTED | DEC Website Content Usage | — | — | — | — | **Link only**: https://dec.ny.gov/things-to-do/ice-fishing | XS |

Not sources (noted only): HuntFishNY app (DEC's own app; not a data channel), NYC
Saltwater Fishing Sites on NYC Open Data (https://data.cityofnewyork.us/d/mvte-j9h9,
Department of City Planning; saltwater; its terms were not read), DEC Private and
Commercial Fish Hatcheries (private ponds, not public water), DOH fish radiation
readings (not useful). Hours of operation: no NY dataset found that carries them.

## 需要人工审核

1. **DEC 网站条款点名禁止商业使用。** dec.ny.gov 的 "Website Content Usage" 说内容可用于
   教育，其余用途（包括商业使用）需 DEC 书面许可。我们对州机构网页一贯是“只存事实 + 链接”，
   但这一家的措辞比 TPWD 更直接。本报告建议的导入**完全不依赖 dec.ny.gov 网页**（全部走
   data.ny.gov），只有冰钓安全链接和每个湖的 DEC 链接指向 dec.ny.gov。请确认：链接 + 事实可以；
   湖泊调查 PDF（第 10 项）先不做，或者先写信给 DEC（fwfish@dec.ny.gov）要书面许可。
   条款原文网址：https://dec.ny.gov/about/website-usage-and-policies/website-content-usage
2. **OPEN-NY 条款的两处措辞。** (a) 许可是 "non-exclusive, revocable"：州政府可以书面通知
   要求停止使用；(b) "Public Participation" 一节写着不得 "by using an automated device,
   script, bot, spider, crawler or scraper" 访问网站。我的理解：(b) 在“公众参与/建账号”那一节，
   而 Socrata API 和 CSV 导出就是官方提供的程序化通道，robots.txt 也只要求 1 秒间隔；
   但最好由老板确认。原文网址：https://data.ny.gov/download/77gx-ii52/application/pdf
3. **同一家机构，两套条款。** 这些 DEC 数据集放在 data.ny.gov（OPEN-NY：可用于商业 app），
   而 DEC 自己的网站说商业使用要许可，DECinfo Locator 说 "You may not reuse the contents
   for commercial purposes."。我按“数据从哪个渠道拿，就适用哪个渠道的条款”处理：只用
   data.ny.gov 的数据集，DECinfo Locator 的服务一律不用。请确认这个读法。
4. **DECinfo Locator 服务被查询过一次。** 读到它的条款之前，我看了 dil_water_activities
   的图层元数据，并对 Boat Launches 图层跑了一次计数和一次 AGENCY 去重查询（803 个，没有
   存任何记录）。之后不再访问。
5. **Accessible Outdoor Recreation Destinations（第 7 项）** 有 `inspectdby`（检查人员姓名）
   和 `notes`（"Internal tracking and planning information."）两列。如果要用，只取地点、
   类型和设施列，这两列不取。要不要用，请老板决定。
6. **推荐湖泊数据（第 3 项）的时间。** 元数据写 "Time Period: 2012"，行在 2024-12 更新过。
   鱼种是“这个湖有的鱼”，不带年份。展示时写“DEC 的推荐钓鱼湖泊清单列出……”，不写年份；
   请确认这样算“确认有鱼”。

## 结论（中文）

**纽约州可以开放出行规划。** 关键数据全在州开放数据门户
data.ny.gov 上，条款（OPEN-NY）明确欢迎私营部门做 app、不要求署名，归为 OPEN；有坐标的
有三套：DEC 推荐钓鱼湖泊 320 个（带鱼种、下水坡道、栈桥、能否冰钓）、DEC 下水坡道 298 个
（带厕所、停车位）、州立公园下水点 79 个，外加 DEC 土地上的钓鱼栈桥和钓鱼点约 40 个。
放流记录 2011–2025 年每年 850–1,080 个水域，但只有名字、县、镇，需要按名字配对。

两个最低条件：① 公共入口：DEC/州立公园下水坡道 + 栈桥 + PAD-US，够；② 湖里有什么鱼：
推荐湖泊清单（官方确认）+ 放流记录（官方确认）+ GBIF（纽约太阳鱼科、鲑科记录 3.5 万条，
约 80% 是 CC0/CC BY）+ NAS，够。

**缺什么：** 开放时间（没有找到任何数据）；家庭/儿童钓鱼点清单（DEC 只有零散网页，按老板
最新意见“带孩子”这一项可以不做）；湖泊调查（只覆盖大湖，而且是 dec.ny.gov 的 PDF，条款点名
商业使用，先不做）；NAS 在纽约的覆盖还没测（对方网站拒绝了本次调查工具）。PAD-US 在纽约的
覆盖要等导入时空间配对才知道。

**建议导入顺序：**
1. Recommended Fishing Lakes and Ponds（坐标配对，确认鱼种 + DEC 入口），工作量小；
2. Boat Launch Sites by Waterbody + State Parks boat launches（入口、厕所、停车）；
3. DEC Points of Interest 里的钓鱼栈桥 / 钓鱼点（岸钓）；
4. PAD-US、GBIF、NAS 用现有工具跑 NY；
5. Fish Stocking Lists (Actual) 2016 年起（按名字 + 县 + 镇配对，只配湖泊，列出对不上的）；
6. 之后再考虑：春季放流计划（标“计划”）、河流类两个数据集（等规划支持河流）、冰钓安全链接
   和救生衣规定写进 jurisdictions。
