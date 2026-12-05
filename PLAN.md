# IndiaCiv — Build Plan

A Civilization-style interactive atlas of India built from real public data.

> **Status (built 2026-12-04):** live at
> [ajaybe-ops.github.io/indiaciv](https://ajaybe-ops.github.io/indiaciv/).
> The plan below is the original design; the shipped build has **2,197**
> land hexes at a 25 km circumradius, not the 1,200–1,600 estimate. The
> deviation is reported in the app and in `DATA_NOTES.md`. All 19 lenses, 640
> districts, 2,978 cities, 9 advisors and the gap register are implemented.

## 1. Geometry & tiling

- **Tiling:** custom axial hex grid (pointy-top), 25 km circumradius (~43 km across flats, ~1,624 km² per cell), generated in a sinusoidal equal-area projection. H3's native DLLs were blocked by the build machine's application-control policy, so the spec's permitted alternative ("custom hex tiling") is used. Cell IDs: `H####`.
- **Land test:** intersection with the DataMeet Census-2011 district union (`Districts/Census_2011/2011_Dist.shp`). Cells with ≥20% land or centroid on land are kept.
- **Expected count:** ~1,500–1,800 land cells.
- **District reconciliation:** 640 Census-2011 districts → hex allocation. Every district maps to ≥1 hex; every hex records its primary district and the share of each overlapping district.

## 2. Source registry (target 30+)

Real, openly accessible inputs. "Level" = native geographic granularity; "Use" = how it reaches a hex.

| # | Source | Publisher / vintage | Level | Use |
|---|--------|--------------------|-------|-----|
| 1 | Census of India 2011 district tables (population, literacy, SC/ST, workers, religion, households, education, assets) | ORGI / data.gov.in, 2011 | district (640) | population-weighted allocation to hexes |
| 2 | Census town/village directory + city locations | ORGI 2011; GeoNames cities15000 | town | city view, 500+ cities |
| 3 | District boundaries | DataMeet / Census 2011 shapefile | district | hex ↔ district join |
| 4 | State boundary / Indian land polygon | DataMeet | state | map outline |
| 5 | GSDP / NSDP by state | MoSPI, 2022–23 & 2023–24 | state | Gold, population-weighted |
| 6 | PLFS annual report | MoSPI PLFS 2022–23 | state | employment, LFPR, unemployment |
| 7 | NITI MPI | NITI Aayog 2023 | state (+district where published) | poverty lens, happiness |
| 8 | NFHS-5 state factsheets | MoHFW 2019–21 | state | health composite, faith practice, sanitation |
| 9 | ASI | MoSPI ASI 2021–22 | state | industrial output / Production |
| 10 | Economic Census 2013 | MoSPI | state | establishments, informal sector |
| 11 | MCA21 active companies | MCA, 2024 | state | Science/Commerce |
| 12 | CEA installed capacity by state & fuel | CEA 2024 | state | Power capacity, renewable share |
| 13 | WRI Global Power Plant Database | WRI 2021 | plant (lat/lon) | point features, capacity |
| 14 | IBM Indian Mineral Yearbook | IBM 2022–23 | state | Mining yield |
| 15 | RBI Basic Statistical Returns | RBI 2022–23 | state | banking penetration, credit |
| 16 | NIRF rankings | MoE NIRF 2023 | institution | Science, universities |
| 17 | AISHE | MoE AISHE 2021–22 | state | higher-education lens |
| 18 | UDISE+ | MoE 2021–22 | state | schools, PTR |
| 19 | Indian Railways Yearbook | Railways 2022–23 | state / station | rail network, freight |
| 20 | AAI traffic statistics | AAI FY2023–24 | airport | airports, passenger traffic |
| 21 | Indian Ports Association cargo | IPA FY2023–24 | port | ports, tonnage |
| 22 | Ministry of Defence installations | MoD / open sources | point | cantonments, ordnance, DRDO |
| 23 | UNESCO World Heritage list (India) | UNESCO / Wikidata | point | Culture |
| 24 | ASI monuments | ASI | state / point | heritage density |
| 25 | National parks | WII / Wikidata | point | Wonders, tourism |
| 26 | Tiger reserves & tiger census | NTCA / WII 2022 | point | Wonders |
| 27 | Ramsar wetlands | Ramsar / MoEFCC | point | Wonders, ecology |
| 28 | Disaster history (floods, cyclones, drought, quakes) | NDMA / EM-DAT 2000–2024 | state | disaster-risk lens |
| 29 | NASA SRTM elevation | NASA / OpenTopoData | 30 m raster → point sample | Elevation lens |
| 30 | WorldClim 2.1 precipitation & temperature | WorldClim 2.1, 1970–2000 | 10 arc-min raster | rainfall, climate |
| 31 | ESA WorldCover 2021 land cover | ESA | 10 m → sampled | land-cover lens, Food |
| 32 | VIIRS nighttime lights / GHSL built-up | EOG / JRC | raster | urbanisation lens |
| 33 | WorldPop 2020 population raster | WorldPop | 1 km | dasymetric weights |
| 34 | SECC 2011 deprivation | MoRD 2011 | state | deprivation composite |
| 35 | NSSO consumption (MPCE) | NSSO 2011–12 / HCES 2022–23 | state | happiness / consumption |
| 36 | India-WRIS basins | India-WRIS | basin | water stress |
| 37 | WRI Aqueduct water stress | WRI Aqueduct 4.0 | country/basin | water-stress lens |
| 38 | Bhuvan / NRSC LULC | ISRO Bhuvan | state/raster | cross-check for land cover |
| 39 | data.gov.in district dashboards | GoI | district | cross-check, gaps |
| 40 | Census religion tables | ORGI 2011 | district | Faith diversity |

Sources that cannot be fetched reproducibly are either (a) replaced with a documented open proxy, or (b) omitted and listed in `DATA_NOTES.md` gaps. No values are invented.

## 3. Aggregation rules

- **Continuous rasters** (elevation, rainfall, land cover, night lights): area-weighted mean / majority class over hex.
- **Population / per-capita** (literacy, workforce, religion, health, poverty, banking, MPCE): population-weighted mean; count variables summed via district population allocation.
- **Point features** (power plants, ports, airports, heritage, parks, bases): point-in-hex.
- **State-only** variables (GSDP, ASI, mining, PLFS, MPI, NFHS): allocated to hexes by population share within state, with a documented urbanisation tilt for output variables.

## 4. WorldPop dasymetric allocation

District totals are distributed to hexes in proportion to WorldPop 2020 1-km population sums × district-overlap share, then rescaled to the Census-2011 district total. This preserves official district totals while placing people where the 1-km raster says they are.

## 5. Civ translation (explicit rules)

- Gold = GSDP share (₹ crore → gold/turn, 1 gold = ₹1,000 crore GSDP per hex).
- Production = ASI output + power capacity + mineral value.
- Science = NIRF/AISHE R&D & higher-education score + STEM workforce share.
- Food = cropland share × irrigation × rainfall suitability.
- Faith = religious-site density + religion diversity (Simpson index).
- Culture = heritage points weighted (UNESCO ×3, ASI ×1) per hex.
- Happiness = composite of NFHS wellbeing, MPI (inverted), amenities.
- Districts: location quotient on state industrial employment; LQ > 1.5 triggers a district; top 50 cities hand-verified against known clusters.
- Citizens: "1 in N workers is …" from Census occupational classes + PLFS state composition.
- Wonders: published ranking rules (capacity, tonnage, NIRF score, tiger population, UNESCO status).

## 6. UI milestones

1. Hex grid + outline + inspector + 5 backbone lenses (population, literacy, GSDP, power, land cover).
2. All 19 lenses, legends, source tooltips.
3. City view (500+), district explorer + scatter, URL state.
4. 9 advisors, help panel, DATA_NOTES, gap map.
5. Trailer + GitHub Pages deploy.

## 7. Honesty & gaps

- Every stat object carries `{value, unit, vintage, source_id, method}`.
- Missing values render grey with an explanatory tooltip; a "Gaps" panel lists unmapped districts/states and sources not obtained.
- `DATA_NOTES.md` records every join key, fuzzy match, allocation choice, and boundary-churn decision (2011 vs 2024 districts).
