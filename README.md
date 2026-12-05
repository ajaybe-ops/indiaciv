# IndiaCiv

**A Civilization-style interactive atlas of India, built from real public data.**

[**Open the live atlas →**](https://ajaybe-ops.github.io/indiaciv/)

![IndiaCiv preview](public/preview.png)

IndiaCiv turns 40 registered public sources into a 25 km hex atlas: 2,197 land
cells, 640 Census 2011 districts, 2,978 cities, 19 lenses and seven Civ-style
yields. Every colour, number and yield on screen carries its source, vintage and
method. Where a source cannot support the claim, the map is grey and the gap is
listed — it is not filled with a guess.

## What you can do

- **Explore 19 lenses** — population, literacy, urbanisation, economy,
  agriculture, industry, power, science, health, sanitation, water stress,
  forest, biodiversity, heritage, tourism, connectivity, faith, poverty and
  disaster risk.
- **Click any hex** for its Census district, overlapping districts, Civ yields,
  local points of interest and source pills.
- **Open a city view** for any of 2,978 GeoNames cities, with its own district
  context, nearby heritage, power and transport.
- **Use the Explorer** to sort and filter 640 districts, 2,978 cities and 37
  states, and click a scatter dot to fly to the matching hex.
- **Ask the court** — nine advisors read one lens each and state the gap they
  are working with.
- **Take the tour**, share a URL that restores the lens, hex, city and panel,
  and read the in-app method, source and boundary notes.
- **Read the register** of 19 gaps and the coverage table for every lens.

## The honesty rules

1. **No invented values.** A missing source value is `null`, drawn grey, and
   counted in the coverage register.
2. **Every number has a provenance.** Fields resolve to a source id with
   publisher, vintage, URL and status (`primary`, `proxy`, `curated`,
   `partial`, `gap` or `documented`).
3. **Native geography is respected.** Rasters are area-sampled, per-capita
   values are population-weighted, point features are point-in-hex, and
   state-only tables stay state blocks.
4. **Boundary churn is explicit.** The joins use Census 2011 units. Telangana,
   Ladakh and the merged Dadra & Nagar Haveli / Daman & Diu are mapped and
   flagged. New districts after 2011 remain inside their 2011 parent.
5. **The gaps are part of the product.** VIIRS night lights were unavailable;
   GHSL built-up surface is a documented proxy. District NFHS and district GDP
   do not exist in the open sources used, so they are not fabricated.

## Numbers

| | |
|---|---|
| Hexes | 2,197 land-intersecting cells, 25 km circumradius (~1,624 km²) |
| Population | 1,210,854,977 — exactly Census 2011 |
| Districts | 640 Census 2011 districts |
| States / UTs | 37 modern units after the Telangana and Ladakh splits |
| Cities | 2,978 GeoNames cities |
| Registered sources | 40 (33 used, 7 recorded gaps) |
| Lenses / yields / advisors | 19 / 7 / 9 |
| Point features | 1,486 |
| Wonders | 149 ranked entries |

The 2,197-count is a documented deviation from the original 1,200–1,600 target:
a 25 km circumradius simply covers India in that many cells. The atlas reports
the real count rather than hiding it.

## Quick start

Requirements: Python 3.10+, Node 20+, and the raw downloads described in
[`data/README.md`](data/README.md).

```bash
# full rebuild from data/raw, then the static Pages build in docs/
python pipeline/run_all.py

# fast rebuild from existing intermediates, no network
python pipeline/run_all.py --reuse --offline

# only rebuild public/data
python pipeline/run_all.py --dataset-only
```

Run the dev server:

```bash
cd web
npm install
npm run dev
```

Build the deployable site:

```bash
cd web
npm run build:pages     # writes ../docs and ../docs/.nojekyll
python -m http.server 8000 --directory ../docs
```

`npm run build` writes `web/dist` instead. Both use relative asset paths, so the
same build works at a project URL such as `/indiaciv/`.

## Pipeline

```
data/raw/                  public downloads (not committed)
  │
  ├─ pipeline/build_hexes.py          hex grid, district intersections, population
  ├─ pipeline/sample_environment.py   elevation, WorldClim, WorldCover, GHSL
  ├─ pipeline/fetch_points.py         WRI power, airports, cities, Wikidata POIs
  ├─ pipeline/fetch_state_macro.py    GSDP 2022–23, NITI MPI 2023
  ├─ pipeline/fetch_nfhs5.py          NFHS-5 state factsheets via DHS API
  │
  └─ pipeline/build_dataset.py        joins, lenses, yields, coverage, gaps
        │
        └─ public/data/*.json         shipped payloads (committed)
              │
              └─ web/ + Vite        → docs/  (GitHub Pages)
```

`pipeline/run_all.py` orchestrates the stages. `pipeline/geom.py` holds the
custom pointy-top hex maths and the sinusoidal equal-area projection;
`pipeline/curated.py` holds the small curated tables that are explicitly
labelled `curated` in the source registry.

## Repository layout

```
PLAN.md                  original source, aggregation and UI plan
DATA_NOTES.md            joins, allocations, boundary churn, gaps
README.md                this file
pipeline/                Python data build
public/data/             generated frontend payloads
public/preview.png       screenshot used above
web/src/                 React + MapLibre frontend
docs/                    static GitHub Pages build
media/                   trailer
```

## Source families

The full table — 40 entries with publisher, vintage, URL, native level, use and
status — is in [`DATA_NOTES.md`](DATA_NOTES.md) and in the app under
**Help → Sources**. The backbone:

- **Census of India 2011** district tables and **DataMeet** 2011 boundaries
- **WorldPop 2020** for within-district population weights
- **WorldClim 2.1**, **ESA WorldCover 2021**, **GHSL 2020**, **Copernicus DEM**
- **WRI** Global Power Plant Database, **OurAirports**, **GeoNames**
- **Wikidata** for UNESCO sites, parks, tiger reserves, universities and stations
- **NFHS-5** via the DHS API, **MoSPI GSDP 2022–23**, **NITI MPI 2023**
- State tables for PLFS, ASI, Economic Census, MCA21, RBI, UDISE+, AISHE,
  Railways, CGWB and AAI/IPA, flagged `curated`

## Known limits

- Census 2011 is the only complete open district table used, so 2022–23 GSDP
  per person uses a 2011 denominator and is not current income.
- State-level NFHS-5, MPI and GSDP appear as state blocks; intra-state variation
  is not invented.
- 50 small or urban districts have no hex where they are the *primary* label,
  though their population and rates are still allocated across the hexes they
  intersect.
- 59–70 hexes in the 2011 `Data Not Available` J&K feature have no Census
  population and stay grey on Census-derived lenses.
- VIIRS night lights were unavailable (HTTP 401); GHSL built-up is a proxy.
- 300 elevation values were filled from OpenTopoData SRTM when Open-Meteo
  returned no value.
- Land-cover fractions are sampled from WorldCover COG overviews (~1 km), not
  full 10 m zonal statistics.

See [`DATA_NOTES.md`](DATA_NOTES.md) for the complete register.

## Trailer

A short screen-recorded tour is in [`media/indiaciv-trailer.webm`](media/indiaciv-trailer.webm).

## Licence and credits

The code is released under the MIT licence. Data remains under the terms of its
publishers; each source is linked in the app and in `DATA_NOTES.md`. Boundaries
are used for data joining and display only; the atlas takes no position on
disputed boundaries.

Built by [ajaybe-ops](https://github.com/ajaybe-ops).
