# Raw data

`data/raw/` is not committed. It holds the public downloads used to build the
atlas. The processed intermediates in `data/processed/` are also generated and
not committed. The files the frontend actually needs are committed in
`public/data/`.

To reproduce the build from scratch, place the downloads below in `data/raw/`
using exactly these paths, then run:

```bash
python pipeline/run_all.py
```

| Path | Source | Notes |
|---|---|---|
| `boundaries/2011_Dist.shp` (+ `.dbf`, `.shx`, `.prj`) | [DataMeet maps](https://github.com/datameet/maps) — Census 2011 district boundaries | India district shapefile, 640 districts + one `Data Not Available` feature |
| `census/india-districts-census-2011.csv` | [Census of India 2011](https://censusindia.gov.in/2011census/) district tables, as compiled in the open `india-districts-census-2011` CSV | 640 rows, 118 columns; the exact CSV is the one used by the build |
| `ind_ppp_2020_1km.tif` | [WorldPop 2020](https://www.worldpop.org/) UN-adjusted population, 1 km | India extent |
| `worldclim/wc2.1_10m_prec_01.tif` … `_12.tif` | [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html) precipitation, 10 arc-min | Monthly files, 1970–2000 normals |
| `worldclim/wc2.1_10m_tavg_01.tif` … `_12.tif` | [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html) mean temperature, 10 arc-min | Monthly files, 1970–2000 normals |
| `ghsl/GHS_BUILT_S_E2020_GLOBE_R2023A_4326_30ss_V1_0_R*_C*.tif` | [GHSL](https://ghsl.jrc.ec.europa.eu/) built-up surface 2020, 30 arc-sec | Tiles covering India (R6–R9, C24–C28) |
| `global_power_plant_database.csv` | [WRI Global Power Plant Database v1.3](https://datasets.wri.org/dataset/globalpowerplantdatabase) | Filtered to India by the pipeline |
| `airports.csv` | [OurAirports](https://ourairports.com/data/) | Scheduled-service airports |
| `cities15000.txt` | [GeoNames cities15000](https://download.geonames.org/export/dump/) | Tab-separated, 2024 snapshot |

ESA WorldCover 2021 is not stored locally: the pipeline reads public COG
overviews over HTTPS. The elevation sampler calls the Open-Meteo elevation API
and falls back to OpenTopoData SRTM.

The three network fetch stages (`fetch_points.py`, `fetch_state_macro.py`,
`fetch_nfhs5.py`) need internet access. Use `--offline` to reuse the processed
files already present.
