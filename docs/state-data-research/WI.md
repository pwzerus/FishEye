# Wisconsin (WI): data sources for the trip planner

Researched 2026-12-18. Only terms pages, service/item metadata, record counts
and single sample rows were read; nothing was bulk-downloaded. Requests used
the User-Agent `FishEye-research/1.0 (feedback.fisheyefishing@gmail.com)`,
one at a time, 2-5 s apart.

## Where we start (local SQLite, read-only check)

| What | WI today |
|---|---|
| OSM lakes | 5,288 (all named); 2,795 of them ≥ 0.2 km² |
| OSM access | 841 boat ramps, 21 bank points (all `osm_reported`) |
| PAD-US | not imported |
| Species (confirmed / reported) | 0 / 0 |

## Site terms that cover every WI DNR source

These apply to all DNR rows below, so they are quoted once.

1. **ArcGIS item / service licence** (identical on every DNR layer checked:
   stocking, boat access, lake regulations, Walleye Areas, 24k Hydro, Fishing
   Finder), e.g. https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FH_ANNUAL_STOCKING_SUMMARY/MapServer/info/iteminfo?f=pjson
   and https://www.arcgis.com/sharing/rest/content/items/ba31a86f566241bf9d127597271ac71c?f=json :
   > "This map is for informational purposes only and may not have been prepared for or be suitable for legal, engineering or surveying purposes. The user is solely responsible for verifying the accuracy of information before using for any purpose. By using this product for any purpose user agrees to be bound by all disclaimers found here: https://dnr.wisconsin.gov/legal."

   No licence grant (no "public domain", no CC). The boat-access item says
   "This data is for informational purposes only…" with the same link.
2. **DNR Legal Notices**, https://dnr.wisconsin.gov/legal : disclaimers only
   (liability, warranties, endorsement, links, maps). Relevant lines:
   > "Access to and use of the Department of Natural Resources ("department") website is provided subject to these terms and conditions."
   > "[…] shall not be used for advertising or product endorsement purposes." (about third-party content on the site)
   > "Maps are not intended to be used for navigation, nor are maps an authoritative source of information about legal land ownership or public access."
3. **DNR Acceptable Use Policy**, https://dnr.wisconsin.gov/legal/acceptableuse (covers "dnr.wi.gov"):
   > "The material is for the noncommercial use of the general public. The fair use guidelines of the U.S. copyright statutes apply to all material on the Department of Natural Resources webpages and linked agency webpages."
   > "For copy or use of information on the department website that is outside of the fair use provisions of copyright law, please seek permission from the individual listed as responsible for the page."
   > "You are welcome and encouraged to link from your website to the department's official website dnr.wi.gov."
4. **robots.txt**: dnr.wisconsin.gov blocks only admin/search/user paths;
   apps.dnr.wi.gov `Disallow:` (nothing blocked); dnrmaps.wi.gov has no
   robots.txt (404); data-wi-dnr.opendata.arcgis.com `Crawl-delay: 60`.

**Class for all WI DNR sources: RESTRICTED (facts + link).** No licence is
stated on the data, and the website's terms reserve copying beyond fair use
and call the material "noncommercial". Facts (which species were stocked in
which WBIC in which year, where a ramp is) are not copyrightable (Feist), so
facts + link is the most we take. Whether the "noncommercial" sentence also
binds the ArcGIS services is for the owner (see review list, item 1).

## Source table

| # | Name | Agency | URL opened | Access | Class | Licence / terms quote + URL | Useful fields | Coverage | Match to our lakes | Update | Verdict | Effort |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Annual Stocking Records – Lakes** (layer 0 of FH_ANNUAL_STOCKING_SUMMARY; streams are layer 1) | WI DNR Bureau of Fisheries Management | https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FH_ANNUAL_STOCKING_SUMMARY/MapServer?f=pjson ; layer https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FH_ANNUAL_STOCKING_SUMMARY/MapServer/0?f=pjson | ArcGIS REST MapServer, `Query` enabled, JSON/geoJSON, maxRecordCount 2000 | RESTRICTED | Item licenseInfo quoted above ("informational purposes only … bound by all disclaimers found here: https://dnr.wisconsin.gov/legal"); copyrightText "Wisconsin DNR Bureau of Fisheries Management" | `WBIC`, `WATERBODY_NAME`, lake polygon, `STOCKING_RECORDS_JSON` = list of {year, species, strain, age_class, number_stocked, avg_fish_length_in, source_type (e.g. "DNR HATCHERY"), source_group} | 1,421 lake polygons (incl. Great Lakes); "Stocking records are available for 15 years before the current year" (≈2011-2025) | **Good**: polygon (ask `outSR=4326`) → spatial match to OSM lake; WBIC as key | Yearly, after biologist verification | **Do** (first). Store species + latest year as confirmed, link to the FMIS summary. Leave out non-DNR sources if `source_type` shows private/cooperative ones (check values at import) | ~1 day (like MI stocking, but polygon match is easier than MI's name+county) |
| 1b | Fish Stocking Summary (FMIS public search) | WI DNR | https://apps.dnr.wi.gov/fisheriesmanagement/Public/Summary/Index | HTML search form (filters year, species, county, WBIC); no export button seen | RESTRICTED | Page: "The information is provided on an "as is" basis." + site terms above | Same columns as #1, 1953-present per stocking page https://dnr.wisconsin.gov/topic/Fishing/stocking | Statewide | WBIC | Yearly | **Link target only** (the per-fact `source_url`); don't scrape since #1 is the structured channel | — |
| 2 | **Lake Pages – fish present + abundance** | WI DNR | https://apps.dnr.wi.gov/lakes/lakepages/LakeDetail.aspx?wbic=2390800 (Lac Courte Oreilles) | HTML, one page per WBIC; no API/service found | RESTRICTED | No notice on the page; footer → https://dnr.wisconsin.gov/legal and the Acceptable Use "noncommercial" sentence | Size (acres), max depth, public access type ("public boat landings", count), fish list with abundance (e.g. Northern Pike Abundant, Musky Common, Largemouth Bass Present) | Thousands of named lakes (the 2009 "Lake Book" PDF https://apps.dnr.wi.gov/lakes/lakebook/wilakes2009bma.pdf from https://apps.dnr.wi.gov/lakes/publications/ is the same kind of list) | **Good**: WBIC in URL; needs WBIC↔OSM via #1/#6 polygons | Irregular; abundance codes date to the Lake Book era (≈2009) and carry no survey year | **Owner review**. Biggest species source for WI, but HTML-only (≈5k pages at 5 s ≈ 7 h) and under the "noncommercial" site text. If approved: species names only (as "DNR lake page lists"), no abundance wording copied, link per lake | 2-3 days incl. polite fetch |
| 3 | Fisheries survey reports | WI DNR | https://dnr.wisconsin.gov/topic/Fishing/reports | PDFs listed by county | RESTRICTED | Site terms above | Species caught + survey year per water | Partial ("These are not complete listings of all DNR survey efforts") | Name + county only | Ad hoc | **Don't (for now)**: PDF, partial, name-only matching. #1 + #2 cover more | — |
| 4 | **Public Boat Access Sites** (layer 2 of PR_Boat_Access_Shore_Fishing) | WI DNR Bureau of Parks and Recreation Management | Item https://www.arcgis.com/sharing/rest/content/items/ba31a86f566241bf9d127597271ac71c?f=json ; service https://dnrmaps.wi.gov/arcgis2/rest/services/PR_Recreation/PR_Boat_Access_Shore_Fishing_WTM_Ext/MapServer | ArcGIS REST (Query) / hub item | RESTRICTED | "This data is for informational purposes only … By using this product for any purpose user agrees to be bound by all disclaimers found here: https://dnr.wisconsin.gov/legal." Description: "No privately-owned sites are included in this database." Layer note: "only the data for DNR sites is being actively maintained." | Name, `LANDING_TYPE_CODE` (RAMP / carry-in), `RAMP_TYPE_CODE`, `ADA_ACCESSIBLE_FEATURE_CODE`, owner type + manager agency, lat/lon, `WATERBODY_NAME_TEXT`, county, `ABANDON_FLAG` | 3,135 sites | **Good**: lat/lon + water name (no WBIC) → nearest lake + name check (MI launch logic) | "continually being updated" | **Do**. `confirmed_public` boat_ramp; drop `ABANDON_FLAG=Yes`; don't store the manager phone column | ~0.5 day |
| 5 | **Shore Fishing Sites** (layer 1, same service) + detail pages | WI DNR Parks & Rec | https://dnrmaps.wi.gov/arcgis2/rest/services/PR_Recreation/PR_Boat_Access_Shore_Fishing_WTM_Ext/MapServer/1?f=pjson ; detail https://dnrmaps.wi.gov/LF_ShowDetails/shorefishing.aspx?ID=108 | REST for points; HTML detail page per site (`MORE_INFO_URL`) | RESTRICTED | Service: no item licence (iteminfo licenseInfo empty), copyrightText "DNR"; falls under site terms above. Detail page: liability disclaimer only | Facility name, water name, lat/lon, county; detail page: fixed pier, end-of-pier depth, vehicle stalls, restroom type, "Available Fish Species", fish cleaning area, ADA | 142 sites ("accessible fishing piers, flat shoreline fishing spots and shoreline fishing trails") | **Good**: lat/lon + water name | Detail pages old (sample "as of 6/20/2006") | **Do** points as `pier`/`bank` (gives `_shore_access`=2). Detail pages (142 × 5 s) for parking/restroom/species = facts + link: **owner review** with #2 | 0.5 day + 0.5 day details |
| 6 | 24k Hydro Waterbodies (Open Water) | WI DNR | https://www.arcgis.com/sharing/rest/content/items/31f1f67253074ef9afe46cd905bff07a?f=json | ArcGIS REST / file geodatabase item | RESTRICTED | Same "informational purposes only … https://dnr.wisconsin.gov/legal" text | Lake polygons with WBIC + GNIS names | Statewide | It *is* the WBIC key | Occasional | **Do (as a key table only)**: store WBIC on our OSM lakes; no geometry needed | 0.5 day |
| 7 | Wisconsin Lake Fishing Regulations layer | WI DNR Fisheries | https://www.arcgis.com/sharing/rest/content/items/9da5365f49d244f59f7144b2d185bab6?f=json ; https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FM_WFF_LAKE_REGULATIONS_WTM_EXT/MapServer/2?f=pjson | ArcGIS REST | RESTRICTED | Same disclaimer text | WBIC + per-species regulation columns (2025-26), `URBAN_WATERS_GAMEFISH` | 7,019 polygons | WBIC / polygon | Each season | **Don't as species evidence** (a rule is not a fish record). Possible later: flag "urban fishing water" + link | — |
| 8 | Lake Classifications | WI DNR Fisheries | https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FM_WFF_LAKE_CLASSIFICATIONS_WTM_EXT/MapServer/0?f=pjson | ArcGIS REST | RESTRICTED | "Standard DNR legal disclaimer for GIS web maps applies: …" (iteminfo) | WBIC, class (e.g. "Simple - Two Story"), acres, max depth; `DESCRIPT`/`FISHERIES` are generic class prose | 6,171 lakes | WBIC | Rare | **Don't** (prose is per class, not per-lake species; copying it breaks rule 3) | — |
| 9 | Walleye / Musky / Sturgeon Areas | WI DNR Water Quality | https://www.arcgis.com/sharing/rest/content/items/799d4a4e53424befb735e06bb0355de6?f=json | ArcGIS REST | RESTRICTED | Same disclaimer text | Lakes with self-sustaining walleye (musky, sturgeon: sister layers) | Statewide | Polygon | Rare | **Maybe later** as confirmed walleye/musky (official, per lake). Owner review: it's a waterway-protection list, not a fish survey | 0.5 day |
| 10 | Family friendly fishing waters | WI DNR | https://dnr.wisconsin.gov/topic/Fishing/anglereducation/familywaters.html | HTML list | RESTRICTED | Site terms above | ~50 named waters by region, recommended by district supervisors | ~50 | Name + county | Rare | **Low priority** (owner dropped the "with kids" option); if used, a flag + link only | 0.5 day |
| 11 | Urban / community fishing waters; places to take kids fishing; SE accessible piers | WI DNR | https://dnr.wisconsin.gov/topic/Fishing/anglereducation/urbanfishing ; https://dnr.wisconsin.gov/topic/Fishing/anglereducation/takekidsfishing ; https://dnr.wisconsin.gov/topic/OpenOutdoors/AccessFishSER | HTML | RESTRICTED | Site terms above | Pond/park names by county, addresses, notes (species, shoreline, fees) | Tens to ~150 sites | Name + address only | Pages partly stale (urban page mentions 2010 clinics) | **Don't now** (overlaps #5, name-only, kids option dropped) | — |
| 12 | Milwaukee_fishing_points | WI DNR (no owner credit) | https://www.arcgis.com/sharing/rest/content/items/65545e3276134cbab052a3881dfcbe8f?f=json | Hosted feature service (`…_TEST`) | RESTRICTED (no licence; licenseInfo empty) | — | Fishing spots near Milwaukee | ~50 (title "50 places within 50 miles") | Points | Last modified 2019 | **Don't** (test service, no licence, Lake Michigan shore mostly) | — |
| 13 | WI_Record_Fish_Catches | WI DNR | listed in org search (item 7c6051fef85844cea0c7f4b3bbdc0c59), not opened | — | — | — | Angler names likely (rule 8) | — | — | — | **Don't** | — |
| 14 | **PAD-US Public Access** (national) | USGS GAP | https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/PADUS_Public_Access/FeatureServer/0 | Feature service (already used by `padus_import.py`) | PD | Already in `docs/data-sources.md` ("Public Domain.") | open / restricted, unit name, manager | Sample of 40 WI lake points: 5 open (OA), 1 restricted → **≈12% ≈ 600 lakes** open (MI got 19%) | Point-in-polygon | — | **Do** (rerun existing importer for WI) | 1 h |
| 15 | **USGS NAS** (national) | USGS | https://nas.er.usgs.gov/api/v2/occurrence/search?state=WI&group=Fishes | API (existing importer) | PD | Already registered | Non-native fish records (sampled rows: Brown Trout, Rainbow Trout, Common Carp) | **≈60,000-80,000 WI fish records** (offset probe: row 60,000 exists, 80,000 does not); mostly trout streams and Great Lakes | Coordinates | — | **Do** (reported, sport species only). Few lakes gain much: trout/carp mostly | 1 h |
| 16 | **GBIF** (national, CC0 + CC BY only) | GBIF | https://api.gbif.org/v1/occurrence/search?country=US&stateProvince=Wisconsin&taxonKey=2382172&limit=0&facet=license | API (existing importer) | OPEN / NC per record | Per record; NC excluded by `GBIF_EXCLUDE_NONCOMMERCIAL` | Species, year, coords | Six sport fish (bluegill, largemouth, walleye, yellow perch, pike, musky): 33,500 records, of which **≈31,100 CC BY/CC0** and ≈2,400 CC BY-NC. Walleye: 5,163 of 5,476 from **MARIS** (dataset e0ae862b-d456-4cb2-900b-c4928b75a1f8, CC BY 4.0, `recordedBy` "WI DNR", 56,136 WI records, years 1963-2008) | Coordinates (MARIS rows have no water name) | MARIS is legacy, frozen at 2008 | **Do** (reported). MARIS = old WI DNR survey points: good "reported" coverage, show the year | 1 h + check |
| 17 | Child life-jacket rule | WI DNR | https://dnr.wisconsin.gov/Topic/Boat/LifeJackets | Facts only | RESTRICTED | Site terms | Fact: Wisconsin requires one USCG-approved wearable life jacket per person on board but **no state rule that children must wear one**; the DNR page cites the **federal rule: children under 13 must wear one while underway in an open vessel on federally controlled waters** | Statewide | — | Bills to add a state rule (e.g. 2015 AB 699, under-13) have been introduced repeatedly and not passed (per search results; current-session status not verified) | **Do** as fact + link (only if the owner keeps a child note at all) | 15 min |
| 18 | Ice safety | WI DNR | https://dnr.wisconsin.gov/Education/OutdoorSkills/IceSafety (page title "Ice safety"); also https://dnr.wisconsin.gov/topic/Fishing/icefishing ("Flag up! Ice fishing in Wisconsin") | Link only | RESTRICTED | Site terms | — | — | — | — | **Do**: link in the Dec-Mar safety line, like `MI_ICE_PAGE`. DNR news releases say DNR does not monitor ice conditions | 15 min |

Not checked / not sources: Fishbrain, Navionics, Google Maps, forums (rule 2).
GLIFWC (tribal walleye estimates, linked from the DNR reports page) was not
opened; possible later for ceded-territory lakes, terms unknown.

## 需要人工审核

1. **WI DNR 网站条款里的 “noncommercial”**。Acceptable Use（https://dnr.wisconsin.gov/legal/acceptableuse）写着 "The material is for the noncommercial use of the general public."，超出合理使用要逐页向负责人申请许可。而 ArcGIS 数据集本身只写 “informational purposes only”，并让用户遵守 https://dnr.wisconsin.gov/legal 的免责声明，后者没有版权或商用限制。问题：这句 noncommercial 是否也约束 dnrmaps.wi.gov 的 ArcGIS 服务？我按 RESTRICTED（只存事实 + 链接）处理，因为事实不受版权保护。但条款是“使用即同意”的格式，有合同层面的风险。可选做法：给 DNR 发邮件，请求书面同意商业使用放流和入口数据。
2. **Lake Pages 的鱼种和丰度**（#2）：只有 HTML，约 5,000 页，而且明确受上面的网站条款约束。要不要按 “事实 + 链接” 礼貌抓取？丰度词（Abundant/Common/Present）是 DNR 的分类，算事实还是表达？数据大约是 2009 年的，而且没有调查年份。
3. **岸钓点详情页**（#5，142 页）：停车位、厕所、鱼种等事实，按 5 秒一页抓取，要不要做？
4. **MARIS**（GBIF，CC BY 4.0）：数据集说明写 "MARIS data is owned and provided by participating state natural resource management agencies"，但 GBIF 标的是 CC BY 4.0（USGS 托管）。和规则 10 的 “data.gov 写 CC-BY、机构另有说法” 情况类似，只是这次没有相反的说法。是否接受 GBIF 上标注的许可证？另外数据止于 2008 年，显示时要写年份。
5. **Walleye/Musky Areas**（#9）：这是水道保护名录（“self-sustaining populations”），能不能当作官方 “确认有” 的证据？
6. **放流数据的来源类型**：`source_type` 里可能有非 DNR 的来源（合作社、私人许可）。导入前要看实际取值，决定只留 DNR 放流，还是像密歇根那样排除私人放流。
7. **儿童救生衣**：威斯康星州没有州级规定，只有联邦水域上 13 岁以下必须穿的规定。老板已说要去掉“带孩子”，这一项是否还需要？如需要，应写成 “州法没有要求，联邦水域上 13 岁以下必须穿”。当前会期有没有新法案通过没有核实。

## 结论（中文）

**威斯康星能开放出行规划，条件是老板接受 “RESTRICTED，只存事实 + 链接” 这一做法**（对应审核第 1 条）。

- **① 能不能去**：DNR 公共下水坡道 3,135 个（有坐标，排除私人），DNR 岸钓点 / 无障碍钓鱼栈桥 142 个，再加上 PAD-US（约 12% 的湖在开放公共土地上，约 600 个）。入口数据比密歇根还全。
- **② 有什么鱼**：
  - 官方 “确认有”：放流记录约 1,400 个湖（近 15 年，每个湖有 WBIC 和多边形，匹配可靠）。
  - “报告过”：GBIF（主要是 MARIS 里 1963–2008 年的 WI DNR 调查点，CC BY 4.0，六种常见鱼约 3.1 万条可商用记录）和 USGS NAS（6–8 万条，以外来鳟鱼和鲤鱼为主）。
  - 最大的缺口：威斯康星大多数湖是自然繁殖、不放流，所以 5,288 个湖里只有约 1/4 会有官方 “确认”。补齐要靠 Lake Pages（每个湖的鱼种和丰度），但那是 HTML，而且网站条款写着 noncommercial，必须先经老板审核。
- **冰钓**：北方州，12–3 月要加一条冰面安全提醒，链接到 DNR 的冰面安全页面。

**建议导入顺序**：
1. 24k Hydro 的 WBIC 对照表（给我们的 OSM 湖挂上 WBIC）
2. DNR 放流记录（确认有鱼 + verified）
3. DNR 下水坡道 + 岸钓点（confirmed_public，岸钓点让 `_shore_access`=2）
4. PAD-US（复用现有导入程序）
5. GBIF（CC0/CC BY）+ USGS NAS（复用现有导入程序）
6. 加冰面安全链接，WI 加入 `OPEN_STATES`
7. （审核通过后）Lake Pages 鱼种、岸钓点详情页

第 1–6 步大约 3–4 天，模式和密歇根一样。
