# IndiaCiv — data notes

This file is the audit trail for the atlas. It records the source registry, the
native geography of every input, the joins and allocations, the boundary-churn
decisions, the Civ-yield formulas, and the gaps that were not filled.

- **Build snapshot:** 2026-12-04
- **Grid:** 2,197 land-intersecting hexes, 25 km circumradius (~1,624 km²)
- **Population:** 1,210,854,977 (Census 2011, preserved exactly)
- **Districts:** 640 Census 2011 districts
- **States / UTs:** 37 modern units
- **Cities:** 2,978
- **Sources:** 40 registered, 33 used, 7 recorded gaps
- **Payloads:** `public/data/{hexes.geojson, districts.json, states.json, cities.json, points.json, wonders.json, meta.json}`

The same registry is rendered inside the app under **Help → Sources**,
**Help → Gaps**, **Help → Method** and **Help → Boundaries**. `meta.json` is the
machine-readable copy.

---

## 1. Geographic framework

### 1.1 Hex grid

H3's native libraries could not be imported on the build machine (application
control blocked the DLLs). The project therefore uses the documented custom
alternative permitted by the brief: a pointy-top axial hex grid generated in a
sinusoidal equal-area projection.

- Circumradius: **25 km**
- Area: **~1,623.8 km²** per full cell
- Land test: intersection with the union of the Census 2011 district polygons;
  cells with at least 20% land or a land centroid are kept
- Result: **2,197** land-intersecting cells
- Cell ids: `H+0132+0085` (axial `q`, `r`)

A 25 km hex covers India in more cells than the original 1,200–1,600 target.
The real count is reported everywhere instead of being hidden. District and
state aggregates are unaffected by the display resolution.

### 1.2 Why Census 2011

Census 2011 is the only complete, openly joinable district table used here that
contains population, literacy, religion, workers and household amenities at the
same 640-district geography. It keeps every district total auditable. The cost is
that the map shows 2011 districts, not the 700+ districts of the 2020s.

---

## 2. Boundary and join decisions

### 2.1 The 2011 base

- Boundaries: DataMeet `2011_Dist.shp` (Census 2011 district boundaries).
- Attribute join: district name + state name, normalized (case, punctuation,
  `&`/`and`, common aliases), then matched to the Census CSV.
- All 640 Census districts are represented in `districts.json`.
- The shapefile contains one extra feature named **`Data Not Available`** in
  Jammu & Kashmir, Census code 0 and zero population. It is retained as a
  polygon but receives no population and is grey on Census-derived lenses. It
  affects 59–70 hexes depending on overlap.

### 2.2 Modern units after 2011

| Change | Year | Treatment |
|---|---|---|
| Telangana carved out of Andhra Pradesh | 2014 | The ten 2011 AP districts of Adilabad, Hyderabad, Karimnagar, Khammam, Mahbubnagar, Medak, Nalgonda, Nizamabad, Rangareddy and Warangal are labelled **Telangana** for modern state values. |
| Ladakh separated from Jammu & Kashmir | 2019 | Leh and Kargil are labelled **Ladakh**. Where no modern Ladakh macro value exists, the 2011 J&K value is used only if flagged. |
| Dadra & Nagar Haveli merged with Daman & Diu | 2020 | The 2011 units remain separate for Census joins; the combined modern MPI value is applied to both and flagged. |
| New districts created after 2011 | 2014–present | Not separately represented; they remain inside their 2011 parent district. |

`states.json` reports 37 units: the 35 Census-2011 states/UTs with Andhra
Pradesh and Telangana split, and Jammu & Kashmir and Ladakh split. State
population is the sum of the 2011 district populations in the modern unit.

### 2.3 Primary district on a shared hex

A 25 km hex can cross district and state lines. Each hex records:

- `di`: the **primary** district index (largest area overlap by default)
- `district`, `state`: the primary district's names
- `n_overlap`: how many districts overlap the hex (1–12 observed)

Census rates and population are **population-weighted across every overlap**.
The primary label is a display choice, not a claim that the whole hex belongs to
one district. The inspector states “Primary Census 2011 district · N districts
overlap this hex”.

A small-state coverage adjustment reassigns selected hexes for **Delhi,
Chandigarh, Dadra & Nagar Haveli and Daman & Diu** where the small state holds
the majority of allocated population, so every state has at least one primary
hex. It does not move people or change any state aggregate. All 37 modern units
now have a primary hex.

**50 small or urban districts have no hex where they are the primary label.**
Their population and rates are still allocated across the hexes they intersect;
they remain in the explorer and in district aggregates. This is counted as a
documented gap (`primary_district`).

---

## 3. Population allocation

### 3.1 Method

For every district:

1. Collect all hexes that overlap it and their area-overlap share.
2. Weight each hex by `max(WorldPop 2020 1-km population, 1) × area share`.
3. Distribute the district's Census 2011 total in proportion to those weights.
4. Rescale so the **district total is preserved exactly**.
5. Convert to integer people with **largest-remainder rounding inside each
   district**, so both district and national totals are exact.

The result is checked against **1,210,854,977** at build time. Hexes with no
Census population inherit the primary district's rates for rate lenses and stay
grey where a count is genuinely zero.

### 3.2 Why this is not a population estimate

The place *within* a district comes from WorldPop 2020; the *total* comes from
Census 2011. The output is a 2011 total placed with 2020 settlement evidence. It
is not a 2020 population count and is not labelled as one.

### 3.3 Census-derived fields

Population, literacy, sex ratio, SC/ST share, urban household share, worker
composition, religion shares, faith diversity and household amenities are
population-weighted across the districts overlapping a hex. Count variables
(workers, households) use the same population allocation.

---

## 4. State macro allocation

State-only tables are shown as state blocks. They are not split into invented
district estimates.

### 4.1 GSDP per person and Gold

- State GSDP 2022–23 (current prices, MoSPI table) ÷ Census 2011 state
  population = state GSDP per person.
- Inside a state, each hex receives
  `pop × (0.70 + 0.60 × urban_share / 35)`, clipped to 0.65–1.35.
- The weights are rescaled so the **state GSDP total is preserved**.
- The result is an allocation with a documented urbanisation tilt, not a
  measured district GDP.

### 4.2 MPI, NFHS-5, ASI, PLFS and other state tables

- NITI MPI 2023, NFHS-5, ASI output share, PLFS, Economic Census, MCA21, RBI,
  UDISE+, AISHE, Railways and CGWB are state-level.
- Hex values copy the modern state value; district values are population-weighted
  state context.
- Telangana/Andhra and Ladakh/J&K are split to modern units; DNH and Daman & Diu
  share the combined modern value.
- These tables are flagged `curated` unless they come from a machine-readable
  API or open table.

### 4.3 Missing GSDP units

The MoSPI 2022–23 table used here does not list **Ladakh, Dadra & Nagar Haveli,
Daman & Diu or Lakshadweep**. Economy is grey there, not filled.

---

## 5. Environment sampling

| Layer | Source | Native resolution | Aggregation |
|---|---|---|---|
| Elevation | Copernicus DEM GLO-90 via Open-Meteo; OpenTopoData SRTM fallback | 90 m point | Point sample at hex centroid. **300 gaps** filled from OpenTopoData; tagged. |
| Rainfall | WorldClim 2.1 precipitation | 10 arc-min monthly | Mean annual total over the 12 monthly rasters, area-sampled at hex. |
| Temperature | WorldClim 2.1 mean temperature | 10 arc-min monthly | Mean annual temperature, area-sampled at hex. |
| Built-up | GHSL GHS-BUILT-S 2020 | 30 arc-sec (~1 km) | Built-surface m² per cell ÷ cell area, averaged over hex. |
| Land cover | ESA WorldCover 2021 v200 | 10 m | Read from public COG **overviews** over HTTPS, class fractions per hex. This is a sampled fraction, not a full 10 m zonal statistic. |
| Forest | WorldCover tree + mangrove + 35% shrub | sampled | Fraction of hex. |
| Cropland | WorldCover crop | sampled | Fraction of hex. |
| Water | WorldCover water + wetland + mangrove | sampled | Fraction of hex. |

VIIRS nighttime lights could not be downloaded (the EOG endpoint returned HTTP
401). **GHSL built-up surface is the documented proxy** for urban/night-light
intensity. It is not presented as VIIRS.

---

## 6. Point features

Point features are assigned with **point-in-hex** on the same axial grid.

| Layer | Count | Source | Notes |
|---|---:|---|---|
| Power plants | 482 | WRI Global Power Plant Database v1.3 | India filter; capacity in MW. ~315,642 MW total, below official CEA installed capacity. |
| Airports | 119 | OurAirports | Scheduled-service filter; 18 matched to AAI traffic values. |
| Cities | 531 shown as points | GeoNames cities15000 | 2,978 total in the explorer; points limited to larger cities for map legibility. |
| UNESCO | 51 | Wikidata / UNESCO | Point locations, not property polygons. |
| National parks | 106 | Wikidata | Presence points. |
| Tiger reserves | 48 | Wikidata + NTCA curated list | Presence points. |
| Ramsar sites | 26 | Wikidata + Ramsar curated list | Wikidata returned only 2; curated list supplies the rest. |
| Biosphere reserves | 9 | Wikidata | Presence points. |
| Religious sites | 27 | Curated open list | Presence, not a census of places of worship. |
| Ports | 15 | IPA curated | Major ports. |
| Defence sites | 72 | Open sources / curated | Cantonments, ordnance, DRDO, airbases; rounded locations. |

Duplicates are removed by normalized name + proximity. City points are filtered
for map display; the full 2,978 remain searchable and in the explorer.

---

## 7. Civ yields

Yields are **translations for comparison**, not official statistics.

| Yield | Formula (0–10 unless noted) |
|---|---|
| **Food** | `10 × (0.55 × cropland + 0.20 × rainfall suitability + 0.15 × (1 − water stress) + 0.10 × temperature suitability) × land fraction` |
| **Production** | `10 × (0.45 × industrial index + 0.35 × local power/1,000 MW + 0.20 × mining share/0.20)` |
| **Gold** | `10 × log(1 + allocated GSDP in ₹bn) / log(501)` |
| **Science** | State AISHE GER + local universities + NIRF top-25 score, 0–100 |
| **Culture** | UNESCO × 3 + worship sites + parks, plus visitor intensity |
| **Faith** | Religious diversity (Simpson) + major worship sites |
| **Happiness** | Weighted available components: health, electricity, 100−MPI, 100−water stress, 100−disaster risk, sanitation, literacy |

The happiness score is 0–100; the other six are 0–10. Missing components are
dropped and the remaining weights renormalized; the advisor cards say so.

---

## 8. Source registry

Status meanings: `primary` = official/open source used directly; `proxy` = a
documented stand-in; `curated` = compiled from a published table but not scraped
line-by-line; `partial` = only part of the layer is available; `gap` = registered
but not used.

| # | Source | Publisher | Vintage | Level | Use | Status |
|---|---|---|---|---|---|---|
| 1 | [Census of India 2011 — district tables](https://censusindia.gov.in/2011census/) | Office of the Registrar General & Census Commissioner, India | 2011 | district | Population, literacy, workers, religion, households, amenities | primary |
| 2 | [DataMeet India district boundaries (Census 2011)](https://github.com/datameet/maps) | DataMeet community | 2011 boundaries | district | Hex–district intersection and land mask | primary |
| 3 | [WorldPop 2020 UN-adjusted population, 1 km](https://www.worldpop.org/) | WorldPop, University of Southampton | 2020 | 1 km raster | Dasymetric weights for Census population allocation | primary |
| 4 | [WorldClim 2.1 precipitation and temperature, 10 arc-min](https://www.worldclim.org/data/worldclim21.html) | WorldClim / University of California | 1970–2000 normals | 10 arc-min raster | Rainfall and mean temperature | primary |
| 5 | [Copernicus DEM GLO-90 via Open-Meteo elevation API](https://open-meteo.com/en/docs/elevation-api) | ESA / Open-Meteo | 2021 DEM | 90 m → point | Elevation per hex (300 gaps filled with OpenTopoData SRTM) | primary |
| 6 | [OpenTopoData SRTM 30 m](https://www.opentopodata.org/) | OpenTopoData / NASA SRTM | 2000 | 30 m → point | Fill for elevation gaps | proxy |
| 7 | [GHSL built-up surface, 1 km](https://ghsl.jrc.ec.europa.eu/) | European Commission Joint Research Centre | 2020 | 1 km raster | Built-up share; documented proxy for urbanisation/night lights | proxy |
| 8 | [ESA WorldCover 2021 land cover, 10 m](https://esa-worldcover.org/) | European Space Agency | 2021 | 10 m raster | Tree, crop, built, water and wetland fractions | primary |
| 9 | [Global Power Plant Database v1.3](https://datasets.wri.org/dataset/globalpowerplantdatabase) | World Resources Institute | 2021 | plant | Power capacity, fuel, generation | primary |
| 10 | [OurAirports — scheduled-service airports](https://ourairports.com/data/) | OurAirports | 2024 snapshot | airport | Airport locations and IATA codes | primary |
| 11 | [GeoNames cities15000](https://download.geonames.org/export/dump/) | GeoNames | 2024 snapshot | city | City locations and population estimates | primary |
| 12 | [Wikidata Query Service](https://query.wikidata.org/) | Wikimedia Foundation | live 2026 snapshot | point | UNESCO sites, parks, tiger reserves, universities, rail stations | primary |
| 13 | [NFHS-5 state factsheets](https://dhsprogram.com/) | Ministry of Health & Family Welfare / DHS Program | 2019–21 | state | Health, sanitation, electricity, water, women's indicators | primary |
| 14 | [GSDP at current prices by state](https://mospi.gov.in/) | Ministry of Statistics & Programme Implementation | 2022–23 | state | Gold / economy lens | primary |
| 15 | [National Multidimensional Poverty Index](https://niti.gov.in/) | NITI Aayog | 2023 | state | Poverty lens and happiness component | primary |
| 16 | [Periodic Labour Force Survey annual report](https://mospi.gov.in/) | MoSPI | 2022–23 | state | LFPR / WPR context (curated state table) | curated |
| 17 | [Annual Survey of Industries](https://mospi.gov.in/) | MoSPI | 2021–22 | state | Industrial output share (curated state table) | curated |
| 18 | [Economic Census 2013](https://mospi.gov.in/) | MoSPI | 2013 | state | Establishment share (curated state table) | curated |
| 19 | [MCA21 active companies](https://www.mca.gov.in/) | Ministry of Corporate Affairs | 2024 | state | Company share (curated state table) | curated |
| 20 | [Basic Statistical Returns](https://www.rbi.org.in/) | Reserve Bank of India | 2022–23 | state | Per-capita deposits (curated state table) | curated |
| 21 | [UDISE+ school statistics](https://udiseplus.gov.in/) | Ministry of Education | 2021–22 | state | Pupil–teacher ratio (curated state table) | curated |
| 22 | [All India Survey on Higher Education](https://aishe.gov.in/) | Ministry of Education | 2021–22 | state | Gross enrolment ratio (curated state table) | curated |
| 23 | [National Institutional Ranking Framework](https://www.nirfindia.org/) | Ministry of Education | 2023 | institution | Top-25 university scores | primary |
| 24 | [Indian Railways Yearbook](https://indianrailways.gov.in/) | Ministry of Railways | 2022–23 | state | Route km by state (curated state table) | curated |
| 25 | [AAI airport traffic statistics](https://www.aai.aero/) | Airports Authority of India | FY2023–24 | airport | Passenger traffic for top airports | curated |
| 26 | [Indian Ports Association cargo statistics](https://www.ipa.nic.in/) | Indian Ports Association | FY2023–24 | port | Major-port cargo tonnage | curated |
| 27 | [Ministry of Defence installations (open sources)](https://mod.gov.in/) | Ministry of Defence / open sources | 2024 | point | Cantonments, ordnance, DRDO and airbases | curated |
| 28 | [UNESCO World Heritage List — India](https://whc.unesco.org/en/statesparties/in) | UNESCO World Heritage Centre | 2024 | point | Heritage and culture lens | primary |
| 29 | [Tiger reserves and tiger population](https://ntca.gov.in/) | National Tiger Conservation Authority / WII | 2022 | point | Biodiversity and wonders | curated |
| 30 | [Ramsar Sites Information Service — India](https://rsis.ramsar.org/) | Ramsar Convention | 2024 | point | Wetlands and biodiversity | partial |
| 31 | [Disaster events 2000–2024](https://www.emdat.be/) | NDMA / EM-DAT compilations | 2000–2024 | state | Disaster-risk index (recorded deaths) | curated |
| 32 | [Dynamic Groundwater Resource Assessment](https://cgwb.gov.in/) | Central Ground Water Board | 2023 | state | Water-stress stage of extraction (curated) | curated |
| 33 | [Indian Mineral Yearbook](https://ibm.gov.in/) | Indian Bureau of Mines | 2022–23 | state | Mining share (curated state table) | curated |
| 34 | [Installed capacity by state and fuel](https://cea.nic.in/) | Central Electricity Authority | 2024 | state | Power context (WRI plant data used for hexes) | gap |
| 35 | [Socio-Economic Caste Census](https://secc.gov.in/) | Ministry of Rural Development | 2011 | state | Deprivation cross-check | gap |
| 36 | [Household Consumption Expenditure Survey](https://mospi.gov.in/) | MoSPI / NSSO | 2022–23 | state | Consumption / happiness context | gap |
| 37 | [India-WRIS basin data](https://indiawris.gov.in/) | India-WRIS / CWC | 2024 | basin | Water-stress cross-check | gap |
| 38 | [Aqueduct 4.0 water risk](https://www.wri.org/aqueduct) | World Resources Institute | 2023 | basin/country | Water-stress cross-check | gap |
| 39 | [Bhuvan LULC](https://bhuvan.nrsc.gov.in/) | ISRO / NRSC | 2024 | raster | Land-cover cross-check | gap |
| 40 | [data.gov.in district dashboards](https://data.gov.in/) | Government of India | various | district | Cross-check / gap register | gap |

---

## 9. Lens registry

`p50` is the median hex value; `P2–P98` is the colour range; grey means no data.

| Lens | Field | Unit | Source | Method |
|---|---|---|---|---|
| Population | `pop_density` | people/km² | `census2011` | Census 2011 district population allocated to hexes with WorldPop 2020 1-km weights, then rescaled to district totals. |
| Literacy | `literacy` | % | `census2011` | Literate population / total population, Census 2011, population-weighted across overlapping districts. |
| Urbanisation | `urban_share` | % | `census2011` | Urban households / all households, Census 2011. |
| Economy | `gsdp_pc` | ₹/person | `mospi_gsdp` | State GSDP 2022–23 divided by Census 2011 population, then allocated to hexes by population × urbanisation tilt; state totals preserved. |
| Agriculture | `cropland` | % of hex | `worldcover` | ESA WorldCover 2021 crop fraction sampled over the hex. |
| Industry | `industry` | index (India=50) | `asi` | State ASI 2021–22 output share relative to population share; national average = 50. |
| Power | `power_mw` | MW | `wri_power` | Sum of WRI Global Power Plant Database capacities whose coordinates fall in the hex. |
| Science | `science` | index 0–100 | `aishe` | State AISHE GER plus local university count (Wikidata) and NIRF top-25 score. |
| Health | `health` | index 0–100 | `nfhs5` | Mean of 8 positive NFHS-5 indicators minus half the mean of stunting and anaemia; state-level. |
| Sanitation | `sanitation` | % households | `nfhs5` | NFHS-5 households with an improved sanitation facility; state-level. |
| Water stress | `water_stress` | % stage of extraction | `cgwb` | CGWB 2023 stage of groundwater extraction (curated state table); higher is more stressed. Rainfall shown in the inspector. |
| Forest & tree cover | `forest` | % of hex | `worldcover` | ESA WorldCover tree + mangrove + 35% shrub fraction. |
| Biodiversity | `biodiversity` | score | `wikidata` | 4×national park + 5×tiger reserve + 3×biosphere + 2×Ramsar point in the hex. |
| Heritage | `heritage` | score | `unesco` | 3×UNESCO site + 1×major place of worship + 0.5×national park + 1×tiger reserve in the hex. |
| Tourism | `tourism` | index | `moefcc` | National-park visitors, airport passenger traffic, UNESCO and park presence. |
| Connectivity | `connectivity` | index 0–100 | `wikidata` | Airports (×4), rail stations, major ports (×3) and defence sites, log-scaled. |
| Faith | `faith_diversity` | Simpson index 0–100 | `census2011` | 1 − Σp² over Census 2011 religious groups, ×100. Major worship sites shown in the inspector. |
| Poverty | `mpi` | % of population | `niti_mpi` | NITI Aayog National MPI 2023, state-level; higher is poorer. Telangana/Andhra and Ladakh/J&K are split to modern units. |
| Disaster risk | `disaster` | index 0–100 | `emdat` | Log-scaled recorded deaths from 36 major events 2000–2024, state-level. |

---

## 10. Gaps register

These are the 19 entries shipped in `meta.json` and shown in **Help → Gaps**.

- **VIIRS nighttime lights not used** (`gap`) — The EOG download endpoint returned HTTP 401. GHSL built-up surface is used as a documented proxy for urbanisation/night-light intensity.
- **Several state tables are curated** (`curated`) — PLFS, ASI, Economic Census, MCA21, RBI, UDISE+, AISHE, Railways and CGWB values are compiled from published state tables; they are not scraped line-by-line. Each is flagged 'curated' in the source registry.
- **No district-level NFHS-5** (`gap`) — NFHS-5 factsheets used here are state-level. District health variation is not shown and health-coloured maps will show state blocks.
- **No district GDP** (`gap`) — GSDP is state-level. Hex and district economy values are allocations, not measured district output; the urbanisation tilt is documented.
- **MPI is state-level** (`gap`) — NITI's 2023 national MPI is available at state level in this build. District MPI is not used.
- **ASI output share is approximate** (`curated`) — The ASI state table is a curated share of gross value of output, rounded; it drives a relative index, not a rupee total.
- **Ramsar and cantonment Wikidata coverage is incomplete** (`partial`) — Wikidata returned only 2 Ramsar sites and 1 cantonment. The curated lists supply 27 Ramsar sites and 75 defence sites.
- **ASI monuments not obtained as points** (`gap`) — A full ASI monument point layer was not available in an open, reproducible form. Heritage uses UNESCO, worship sites, parks and tiger reserves.
- **2011 boundaries vs modern units** (`documented`) — Census joins use 640 districts and 35 states/UTs from 2011. Telangana, Ladakh and the merged Dadra & Nagar Haveli / Daman & Diu are mapped to modern macro values and flagged.
- **50 small districts do not own a hex** (`documented`) — Every one of the 640 Census districts is in the explorer and receives its population share, but a 25 km hex can only carry one primary label. 50 small or urban districts have no hex where they are the primary overlap. Their people and rates are still allocated across the hexes they intersect; the inspector names the primary district and the number of overlapping districts.
- **GSDP missing for four units** (`gap`) — The MoSPI 2022-23 table used here does not list Ladakh, Dadra & Nagar Haveli, Daman & Diu or Lakshadweep. Economy is grey there rather than filled.
- **2,197 hexes, not 1,200–1,600** (`documented`) — A 25 km circumradius covers India in 2,197 land-intersecting hexes. The spec's range is a guideline; the count is reported rather than hidden. Hex area is ~1,624 km².
- **2011 population denominator** (`documented`) — Census 2011 population is the only district-level population used. Per-capita values for 2022–23 GSDP use the 2011 denominator, so they are not current per-capita income.
- **City population is 2024 GeoNames** (`documented`) — City cards show GeoNames city-proper estimates, while district context is Census 2011. The two are labelled separately and are not additive.
- **WRI power capacity is 2021 and partial** (`partial`) — WRI v1.3 lists ~316 GW for India, below installed capacity. It is used as an open plant-level layer, not as the official CEA total.
- **300 elevation values filled** (`documented`) — Open-Meteo returned no elevation for 300 hexes; those were filled from OpenTopoData SRTM. The field is tagged as a two-source product.
- **Land cover is sampled** (`documented`) — ESA WorldCover is read from remote COG overviews at ~1 km sampling, not full 10 m zonal statistics. Fractions are representative, not exact pixel counts.
- **No road network** (`gap`) — Connectivity uses airports, rail stations, ports and defence sites. Road density and travel time are not included.
- **No irrigation raster** (`gap`) — Irrigation is proxied by CGWB groundwater stress and rainfall; canal command areas are not mapped.

### 10.1 Lens coverage

| Lens | Hexes with data | Missing | Median | P98 |
|---|---:|---:|---:|---:|
| Population | 2,197 | 0 | 212.6 /km² | 1,451.5 |
| Literacy | 2,138 | 59 | 61.3% | 79.6% |
| Urbanisation | 2,138 | 59 | 23.7% | 66.0% |
| Economy | 2,124 | 73 | ₹231,702/person | ₹501,593 |
| Agriculture | 2,197 | 0 | 51.4% | 96.8% |
| Industry | 2,138 | 59 | 43.8 | 130.2 |
| Power | 2,197 | 0 | 0 MW | 1,810 MW |
| Science | 2,197 | 0 | 26.0 | 50.0 |
| Health | 2,138 | 59 | 60.9 | 72.4 |
| Sanitation | 2,138 | 59 | 78.4% | 97.8% |
| Water stress | 2,138 | 59 | 60.0% | 95.0% |
| Forest | 2,197 | 0 | 13.3% | 97.6% |
| Biodiversity | 2,197 | 0 | 0.0 | 5.0 |
| Heritage | 2,197 | 0 | 0.0 | 2.0 |
| Tourism | 2,197 | 0 | 0.0 | 3.0 |
| Connectivity | 2,197 | 0 | 0.0 | 19.5 |
| Faith | 2,138 | 59 | 23.6 | 58.7 |
| Poverty | 2,138 | 59 | 9.03% | 26.59% |
| Disaster risk | 2,138 | 59 | 46.5 | 100.0 |

The 59 missing values are the Census-derived lenses on the `Data Not Available`
J&K polygon. Economy has 73 missing: the same 59 plus the four units without a
GSDP value. Zeroes on power, heritage, biodiversity and tourism are real zeros
for point-count layers, not missing data.

---

## 11. Reproducibility

### 11.1 One command

```bash
python pipeline/run_all.py                 # full rebuild + Pages build
python pipeline/run_all.py --reuse --offline   # fast rebuild, no network
python pipeline/run_all.py --dataset-only  # only public/data
```

The stage order is:

1. `pipeline/build_hexes.py` — grid, district intersections, land mask, raw
   WorldPop population, Census reconciliation, population allocation.
2. `pipeline/sample_environment.py` — elevation, WorldClim, GHSL, WorldCover.
3. `pipeline/fetch_points.py` — WRI power, OurAirports, GeoNames, Wikidata.
4. `pipeline/fetch_state_macro.py` — GSDP 2022–23 and NITI MPI 2023.
5. `pipeline/fetch_nfhs5.py` — NFHS-5 state indicators via the DHS API.
6. `pipeline/build_dataset.py` — joins, lenses, yields, coverage, gaps.
7. `web` Vite build → `docs/`.

Raw paths and download links are in [`data/README.md`](data/README.md).

### 11.2 Environment used

- Python 3.10 virtual environment with pandas, shapely, tifffile, Pillow,
  pyshp, numpy, requests, fsspec.
- `rasterio`, `h3`, `lxml` and `pyproj` were blocked by application control;
  the build uses tifffile/Pillow for rasters, the custom hex grid, Python's
  HTML/pandas parsers and the custom sinusoidal projection.
- Node 24 + Vite 7 + React 19 + MapLibre 5.

### 11.3 Determinism

- Census and boundary joins are name-normalized and sorted before allocation.
- Largest-remainder ties break on hex id, so integer population is stable.
- Wikidata snapshots are live and can change; the counts in this build are
  recorded above and in `meta.json`.
- Source vintages are explicit. A rebuild with later downloads may change the
  live point counts but not the stored Census totals.

---

## 12. Corrections and known non-claims

- **Not current population.** 2011 totals placed with 2020 settlement weights.
- **Not district GDP.** State GSDP allocated with a documented tilt.
- **Not district health or poverty.** NFHS-5 and MPI are state-level here.
- **Not full park polygons.** Protected areas are presence points.
- **Not a 10 m land-cover census.** WorldCover is sampled from overviews.
- **Not CEA capacity.** WRI is a plant-level open layer, partial by design.
- **Not an official map.** Boundaries are used for joining and display only.

If a value is not supported by a source, it is `null`, grey, and registered.
