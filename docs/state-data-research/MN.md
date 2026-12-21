# Minnesota (MN): data sources for the trip planner

Researched 2026-12-18. Only terms pages, item/service metadata, metadata PDFs,
record counts (`returnCountOnly` / grouped counts) and GBIF/NAS facet counts
were read; no dataset was downloaded. Requests used the User-Agent
`FishEye data-licence check (feedback.fisheyefishing@gmail.com)`, one at a
time, 2–5 s apart; the Commons' hub search API (gis.data.mn.gov, robots
`Crawl-delay: 60`) was queried 61 s apart. Metadata contact names and e-mails
seen in the PDFs were not recorded (rule 8).

## Where we start (local SQLite, read-only check)

| What | MN today |
|---|---|
| OSM lakes | 9,067 (all named) |
| OSM access | 1,131 boat ramps, 50 bank points, 9 piers (all `osm_reported`) |
| PAD-US | not imported |
| Species (confirmed / reported) | 0 / 0 |

## Terms that cover every MN DNR source

Every DNR layer on the Minnesota Geospatial Commons, and LakeFinder, points to
the same licence. Quoted once here.

1. **MNDNR General Data and Software License Agreement**
   (licenseInfo / "Distribution Liability" of the DNR items; page
   https://www.dnr.state.mn.us/sitetools/data_software_license.html , text
   served from https://www.dnr.state.mn.us/sitetools/data_software_license_plain.html , modified 2018-03-12):
   > "The Minnesota Department of Natural Resources (MNDNR) grants to you a personal, non-exclusive, non-transferrable, limited license to extract information from, use, reproduce, distribute, and modify data and/or software, in source and binary forms, with the acceptance of the following:"
   > "Data and/or software may be used for the creation of derivative works; however data and/or software in its entirety may not be resold, distributed or displayed for commercial purposes or otherwise."
   > "An MNDNR copyright notice will be included, as appropriate; or MNDNR must be acknowledged as having contributed to any derivative work."
   > "Map and geographic data should not be interpreted as establishing or describing legal boundaries or legal access and should not be used for navigational purposes."
   > "This license does not give the right to use the MNDNR name, marks, or any of its logos and is not an endorsement of the user's products."
   > "Your use of the data and/or software is acceptance on your part of the terms and conditions set forth herein."
2. **DNR Data Requests for Commercial Use**, https://www.dnr.state.mn.us/aboutdnr/data-requests-commercial-use.html :
   > "Users intending to use these data sets for commercial use will need to complete and submit this form"
   (then: the request is reviewed by DNR staff, who approve or deny it for the intended use).
   The form, https://files.dnr.state.mn.us/eco/lakemapping/agreement.pdf ("Revised 11/2/2026"), grants per dataset a
   > "non-exclusive, non-sublicensable, limited license to extract information from, use, reproduce, distribute, and modify"
   > "Although derivative works may be created without restriction, the Dataset in its entirety, or portions thereof, may not be resold commercially or privately."
   Term five years; "Any change in use will require a new written agreement."; MNDNR must be acknowledged in products and applications; accepted "upon signature and return of this Agreement".
3. **LakeFinder**, https://www.dnr.state.mn.us/lakefind/index.html :
   > "To re-produce, re-publish, or utilize any lake information commercially, you must review and agree to the DNR’s General Data and Software License Agreement."
   and "The DNR retains the copyright on these lake maps."
4. **DNR website copyright**, https://www.dnr.state.mn.us/aboutdnr/disclaimers_and_policies.html :
   > "For commercial uses, including print publications, publication on other websites or in other formats or media, permission is required."
5. **robots.txt**, https://www.dnr.state.mn.us/robots.txt : `Disallow:` for
   `/lakefind/lake.html`, `/lakefind/showreport.html` (survey reports),
   `/lakefind/showstocking.html` (stocking reports), `/lakefind/ice.html`,
   `/water_access/site.html`, among others. `/lakefind/index.html`,
   `/lakefind/surveys.html`, `/fishing/fin/…`, `/fishing/trout_lakes/…` and
   `/safety/…` are not disallowed. https://gis.data.mn.gov/robots.txt asks for
   `Crawl-delay: 60`. enterprise.gisdata.mn.gov and operations.gis.data.mn.gov
   have no robots.txt (404).

**Class for all MN DNR sources: RESTRICTED, and commercial use needs DNR's
signed form.** Facts are not copyrightable, but this is a licence the user
accepts by use ("Your use … is acceptance"), and DNR says commercial users must
apply. So, unlike TX/GA (facts + link with no licence stated), the safe path is
to sign the form before importing anything (see 需要人工审核 #1).

## Source table

| # | Name | Agency | Access (URL opened) | Class | Licence quote + URL | Useful fields | Coverage | Match to our lakes | Updates | Verdict | Effort |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Public Water Access Sites in Minnesota** (hub item `317f05359f1446acad8ab9414fd2bd10`) | MN DNR Parks and Trails | ArcGIS REST: https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_dnr/struc_water_access_sites/FeatureServer/0 ; also gpkg/zip download (Commons download id 825) | RESTRICTED (GDSLA; commercial form) | licenseInfo (https://gis.data.mn.gov/api/search/v1/collections/all/items/317f05359f1446acad8ab9414fd2bd10): "Disclaimer: The public water access dataset is a work in progress and errors may exist. Information in this dataset is deemed reliable, but this is not guaranteed." Metadata PDF (https://operations.gis.data.mn.gov/api/publicdownload/download/825/metadata.pdf), Distribution Liability: "The Minnesota Department of Natural Resources General Geographic Data License Agreement is online: http://www.dnr.state.mn.us/sitetools/data_software_license.html" | access_name, administrator, launch_type (Trailer Launch / Carry-In), number_of_ramps, number_of_docks, number_of_parking_lots, car/trailer/accessible parking spaces, **number_of_toilets**, **dow_lake_id**, lake_name, water_body_acres, alerts, point geometry. No hours field. | **3,025 sites** (2,250 trailer, 774 carry-in); 2,475 with a DOW id; 967 with ≥1 toilet. Administrators: DNR Parks & Trails 1,537, US Forest Service 242, DNR Fish & Wildlife 119, counties, USFWS, USACE, MnDOT… ("free public water access sites administered by other organizations" included). Time period of content 2026-11-11. | Coordinates + **DOW number** (state lake id) + name | "As needed" | **Owner review → do after the DNR form is signed.** Best MN source for ① public access; parking/restroom facts for "no boat"/family trips. | Small (2,000-row pages, same shape as MI launches) |
| 2 | **Public Fishing Sites in Minnesota** (hub item `2f3d810557004199bbaa1ba7387959b5`) | MN DNR Parks and Trails | ArcGIS REST: https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_dnr/struc_fishing_sites_in_minnesota/FeatureServer/0 ; gpkg/zip (download id 817) | RESTRICTED (GDSLA; commercial form) | licenseInfo (https://gis.data.mn.gov/api/search/v1/collections/all/items/2f3d810557004199bbaa1ba7387959b5): "Use of this dataset is governed by the Minnesota Department of Natural Resources General Geographic Data License Agreement available online: http://www.dnr.state.mn.us/sitetools/data_software_license.html ." Same text as Use Constraints in https://operations.gis.data.mn.gov/api/publicdownload/download/817/metadata.pdf | facility_name, fishing_site_type, **ada_accessible_flag**, lake_name, **dow_lake_number**, county, managing_party, containing management unit (e.g. state park), directions, unique id, point. No parking/restroom/hours. | **463 sites**: 396 fishing piers, 56 shore, 6 bank, 4 breakwater; 424 with a DOW number. Content date 2025-07-31. | Coordinates + DOW + name | "As needed" | **Owner review → do after the form.** Exactly what `_shore_access` needs (pier/bank = 2). Don't store `facility_descrip`/`directions` text (their sentences). | Small |
| 3 | **Fishing in the Neighborhood (FiN) Ponds** layer (hub item `c6c97394a2264090b8cfbd6cb837e096`) | MN DNR Fisheries | ArcGIS REST: https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_dnr/water_fishing_in_neighborhood/FeatureServer/0 ; gpkg/zip (download id 841) | RESTRICTED (GDSLA; commercial form) | licenseInfo (https://gis.data.mn.gov/api/search/v1/collections/all/items/c6c97394a2264090b8cfbd6cb837e096): "The Minnesota Department of Natural Resources General Geographic Data License Agreement is online: http://www.dnr.state.mn.us/sitetools/data_software_license.html". Snippet: "Be advised that the website (NOT this GIS layer) is considered to be the official list of FiN ponds." | dowlknum, pw_basin_name, acres, depth_ft, hc_access, county, **species flags** (blg, blc, lmb, smb, wae, nop, yep, ccf, …), polygon | **67 ponds**, seven-county Twin Cities metro (program "to provide urban fishing opportunities and encourage youth participation in fishing") | Polygon + DOW | Layer modified 2026-09-18 | **Owner review → do after the form.** MN's counterpart to MI's family fishing points: confirmed public + species + shore fishing. | Small |
| 4 | **FiN recent stocking** page | MN DNR Fisheries | HTML: https://www.dnr.state.mn.us/fishing/fin/stocking.html (one table, ~36 rows; page updated 2026-06-18) | RESTRICTED (site copyright, quote 4 above) | see "Terms" 1, 4 | county, pond name, species, number, date (2026) | ~25 metro ponds, current spring only | Name + county → FiN layer DOW | Each spring | **Owner review**: one page, facts + link (pond, species, year) after the form; low value beyond #3. | Tiny |
| 5 | **Statewide stocking reports** (LakeFinder `showstocking.html`) | MN DNR Fisheries | Not opened: robots.txt disallows `/lakefind/showstocking.html`. No bulk download or GIS layer found on the Commons (hub search "stocking" returns only FiN). Regional area-office pages (e.g. https://www.dnr.state.mn.us/areas/fisheries/eastmetro/stocking.html) seen only in search results. | **FORBIDDEN for automated access** (robots); data itself RESTRICTED | robots.txt quoted above; LakeFinder quote 3 | (per search snippets) lake, DOW, species, number, year | ~25% of "5,400 fishing lakes" are on a stocking schedule (https://www.dnr.state.mn.us/lakefind/surveys.html) | DOW | Yearly | **Don't scrape. Ask DNR** for a stocking extract (DOW, species, year) with the commercial-use form / a data request. Highest-value MN data if granted. | Unknown (depends on DNR) |
| 6 | **Lake survey reports** (LakeFinder `showreport.html`) | MN DNR Fisheries | Not opened: robots.txt disallows `/lakefind/lake.html` and `/lakefind/showreport.html`. Program page read: https://www.dnr.state.mn.us/lakefind/surveys.html ("The lake survey database contains information for about 4,000 different waters."; results published about 18 months after netting; reports carry the last five years of stocking). | **FORBIDDEN for automated access** (robots); data RESTRICTED | LakeFinder quote 3 | species caught per survey, survey year, last 5 years' stocking | ~4,000 waters | DOW | Rotating surveys, yearly additions | **Don't scrape. Ask DNR** (same request as #5). | Unknown |
| 7 | **Fisheries Surveyed Lakes** (hub item `86192c96ff1b43738b518bd0e58e5f69`) | MN DNR Fisheries | ArcGIS REST: https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_dnr/env_lakes_surveyed_by_mndnr/FeatureServer/0 | RESTRICTED (GDSLA; commercial form) | licenseInfo: "None"; metadata PDF (https://operations.gis.data.mn.gov/api/publicdownload/download/735/metadata.pdf) Distribution Liability: "The Minnesota Department of Natural Resources General Geographic Data License Agreement is online: http://www.dnr.state.mn.us/sitetools/data_software_license.html" | dowlknum, pw_basin_name, acres, county, has_data, **survey_url**, polygon. **No species.** | 4,383 lakes (4,029 `has_data='Y'`) | Polygon + DOW | Modified 2026-09-16 | **Owner review.** Gives "DNR has surveyed this lake" + a link to its report, which is a good `source_url` per lake, but no species, so it can't satisfy ② by itself. | Small |
| 8 | **Stream Trout Lakes** (item `ad697abba20c48a3ae11f20d302dcc6c`) and **Trout Lake Designation** (item `9bfe71cc32f948819f35aa4c1a824dd4`) | MN DNR Fisheries | ArcGIS REST: https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_dnr/env_stream_trout_lakes/FeatureServer/0 ; list page https://www.dnr.state.mn.us/fishing/trout_lakes/list.html (JS-loaded) | RESTRICTED (GDSLA; commercial form) | licenseInfo (both items): "The Minnesota Department of Natural Resources General Geographic Data License Agreement is online: http://www.dnr.state.mn.us/sitetools/data_software_license.html" | dowlknum, name, county, flag_type, polygon. Item text: lakes "managed by DNR Fisheries for the following stream trout species: brook trout, brown trout, rainbow trout and splake" | 175 lakes | Polygon + DOW | Modified 2026-09-16 | **Owner review.** Managed-for-trout = good "confirmed" evidence for trout lakes (most are stocked). | Small |
| 9 | Fishes of Minnesota observations (FOM) | MN DNR | Pages https://dnr.state.mn.us/maps/fom/metadata_fom.html and `/faqs.html` now return 404. | — | not found | — | — | — | — | **Don't** (gone). Its lake-survey content is likely what MARIS (#12) carries. | — |
| 10 | Child life-jacket law | MN DNR / MN Statutes | https://www.dnr.state.mn.us/safety/boatwater/pfd_childlaw.html ; statute https://www.revisor.mn.gov/statutes/cite/86B.501 (subd. 3, 2005 c 31 s 1) | RESTRICTED (facts + link) | DNR copyright, quote 4 | Fact: children **under 10** must wear a USCG-approved life jacket while the craft is **underway**; not required when tied to a dock/permanent mooring, inside an enclosed cabin / below the top deck, on an anchored boat used as a swimming platform, or on a charter craft with a licensed captain. | Statewide | — | — | **Do** (fact + link, our own words). | Tiny |
| 11 | Ice safety page | MN DNR | https://www.dnr.state.mn.us/safety/ice/index.html (title "Ice safety"). Note: the LakeFinder ice-in/out page `/lakefind/ice.html` is robots-disallowed; link only, never fetched. | RESTRICTED (link only) | DNR copyright, quote 4 | link | — | — | — | **Do** (link, like `MI_ICE_PAGE`, Dec–Mar). | Tiny |

### National sources (already cleared; MN coverage only)

| # | Source | Class | MN coverage (measured 2026-12-18) | Notes |
|---|---|---|---|---|
| 12 | **GBIF** (CC0 + CC BY only) | per record | Per species in MN (gadmGid `USA.24_1`, with coordinates): walleye 14,788 (258 CC BY-NC), bluegill 15,096 (1,030 NC), northern pike 15,005 (438 NC), yellow perch 16,249 (355 NC), largemouth bass 14,686 (6 NC). **~90% of these come from one dataset: "Multistate Aquatic Resources Information System – MARIS – Fish"** (https://api.gbif.org/v1/dataset/e0ae862b-d456-4cb2-900b-c4928b75a1f8, licence "http://creativecommons.org/licenses/by/4.0/legalcode", published via USGS/BISON), **185,681 MN records, 1948–2008**, all `HUMAN_OBSERVATION`, coordinates to 2 decimals (~1 km). Its description says "MARIS data is owned and provided by participating state natural resource management agencies." | This is very likely MN DNR's own lake-survey data, re-licensed CC BY 4.0 on GBIF. It would give thousands of lakes "reported" species at once with our existing GBIF importer, but see 需要人工审核 #3 (licence conflict, age ≤ 2008, ~1 km points). Other sets: USGS Great Lakes trawl (CC0, Lake Superior), Bell Museum fishes (CC0), iNaturalist (CC BY-NC, excluded). |
| 13 | **USGS NAS** | PD | 17,818 MN fish records (10,279 since 2000; ~2,300 with "lake" in the locality). Mostly non-natives: rainbow trout 6,102, common carp 5,776, brown trout 2,677, splake 657; plus Great Lakes invaders (ruffe, round goby). | Good "reported" trout evidence for stocked trout lakes; little for panfish/walleye. |
| 14 | **PAD-US Public Access** | PD | Not measured (would need the per-lake fetch). Estimate: MI got 1,307 of 7,054 lakes "open" (18.5%); MN has large public forests (Superior and Chippewa NFs, state forests, many WMAs), so roughly **20–30% of 9,067 lakes**. BWCAW lakes are wilderness (permit) and may come back "restricted". | Import as in MI; cheap and PD. |

## 需要人工审核

1. **MN DNR 的商用许可（关键）。** 所有 DNR 数据都受 GDSLA 约束：
   "personal, non-exclusive, non-transferrable, limited license"，且
   "data and/or software in its entirety may not be resold, distributed or displayed for commercial purposes or otherwise"
   （https://www.dnr.state.mn.us/sitetools/data_software_license_plain.html ）。
   DNR 另有页面明确："Users intending to use these data sets for commercial use will need to complete and submit this form"
   （https://www.dnr.state.mn.us/aboutdnr/data-requests-commercial-use.html ，表格 https://files.dnr.state.mn.us/eco/lakemapping/agreement.pdf ，2026-11-02 修订，5 年期，按数据集签，要求在应用里注明 MNDNR 提供数据）。
   派生作品是允许的，而我们只按湖存事实、不整份转发，看起来符合；但许可写明"use … is acceptance"，属于合同而非单纯版权问题，所以"只存事实"不能绕过它。**建议老板填表**，列出：Public Water Access Sites、Public Fishing Sites、FiN Ponds、Fisheries Surveyed Lakes、Stream Trout Lakes，并在用途里写清"按湖显示公共入口、设施、鱼种事实，附 DNR 链接，不转售、不提供整份下载"。
2. **放流和湖泊调查数据拿不到自动化渠道。** LakeFinder 的调查报告、放流报告页面都被 robots.txt 禁止（`/lakefind/showreport.html`、`/lakefind/showstocking.html`、`/lakefind/lake.html`），Commons 上也没有放流或调查鱼种图层。我没有打开这些页面，也没有找后台接口。如果要，只能**向 DNR 申请**（同一张表，或按《明尼苏达政府数据法》提数据请求，要一份"DOW 编号、鱼种、年份"的放流和调查摘录）。
3. **GBIF 上的 MARIS 数据集许可冲突。** GBIF 标 CC BY 4.0（https://api.gbif.org/v1/dataset/e0ae862b-d456-4cb2-900b-c4928b75a1f8 ），但说明写 "MARIS data is owned and provided by participating state natural resource management agencies"，而 MN DNR 自己的许可（第 1 条）不允许商用整体展示，这正是规则 10 举的"data.gov 写 CC-BY、机构写另一套"的情况。另外数据止于 2008 年，坐标只有两位小数（约 1 km），小湖可能对错。现行 GBIF 导入会自动把它当 CC BY 收进来，**MN 导入 GBIF 前要老板决定**：是否排除这个数据集（按 datasetKey），或等 DNR 签了表再用。
4. **Public Water Access Sites 的 licenseInfo 只有免责声明**（"work in progress and errors may exist"），许可写在元数据的 Distribution Liability 里（GDSLA）。两处不一致，但都不是开放许可，按第 1 条处理即可。
5. **FiN 图层不是官方名单**："the website (NOT this GIS layer) is considered to be the official list of FiN ponds"。导入时应以 https://www.dnr.state.mn.us/fishing/fin/ 页面为准核对（人工看一次即可）。

## 结论（中文）

**明尼苏达现在还不能开放出行规划，但数据本身很好，差的是 DNR 的书面许可。**

- **数据质量**：DNR 在 Commons 上有结构化、带州湖泊编号（DOW）和坐标的图层，比 TX、GA 都好：3,025 个公共下水点（含停车位、厕所数量）、463 个钓鱼栈桥和岸钓点、67 个 FiN 社区钓鱼池（带鱼种）、175 个鳟鱼管理湖、4,383 个调查过的湖（带报告链接）。湖泊对得上，开放判断（条件①）完全够用。
- **缺什么**：条件②"湖里有什么鱼"。全州放流记录和调查鱼种只在 LakeFinder 里，robots.txt 禁止抓取，Commons 上没有下载。GBIF 的 MARIS 数据集（18.6 万条，1948–2008）可以给几千个湖"报告过"的鱼，但有许可冲突要老板定；NAS 主要是鳟鱼和鲤鱼。
- **许可**：MN DNR 明确要求商用者填表申请（5 年、按数据集、注明来源）。在签之前，我建议 DNR 数据一条都不导入。

**建议顺序：**
1. 老板向 DNR 提交商用许可表（附上面 5 个数据集），同时申请放流和调查鱼种摘录（DOW、鱼种、年份）。
2. 不等许可就能做的：PAD-US（PD）、USGS NAS（PD）、救生衣规定（事实加链接）、冰面安全链接。
3. 许可批下来后：Public Fishing Sites 和 FiN Ponds（岸钓、家庭，最贴近新手）→ Public Water Access Sites → Stream Trout Lakes（确认鳟鱼）→ Fisheries Surveyed Lakes（调查链接）→ DNR 给的放流和调查摘录（确认有鱼）。
4. GBIF：老板决定 MARIS 怎么处理之后再跑，其余 CC0/CC BY 记录照常。

如果 DNR 只批准入口类图层、不给鱼种数据，MN 只能靠 NAS 和（老板同意的话）MARIS 的"报告过"，加上鳟鱼湖和 FiN 的"确认"，大部分湖会是"只有报告"，开放效果会比 MI 差。
