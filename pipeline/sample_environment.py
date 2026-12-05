"""Sample real environmental rasters onto the IndiaCiv hex grid.

- Elevation: Open-Meteo / Copernicus DEM GLO-90 point API
- Rainfall & temperature: WorldClim 2.1, 10 arc-min
- Land cover: ESA WorldCover 2021 v200 (COG overviews, remote range reads)
- Built-up: GHSL GHS-BUILT-S 2020, 30 arc-sec (1 km)
"""
from __future__ import annotations
import json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import requests
import tifffile
import fsspec
from PIL import Image
from geom import PROC, RAW, R_EARTH, HEX_R, save_json

hexes = json.load(open(PROC / "hexes_base.json", encoding="utf-8"))["hexes"]
N = len(hexes)
lons = np.array([h["lon"] for h in hexes])
lats = np.array([h["lat"] for h in hexes])
print("hexes", N)

# ---------- elevation ----------
def fetch_elevation():
    out = [None] * N
    batch = 100
    for start in range(0, N, batch):
        end = min(N, start + batch)
        params = {"latitude": ",".join(f"{v:.5f}" for v in lats[start:end]),
                  "longitude": ",".join(f"{v:.5f}" for v in lons[start:end])}
        for attempt in range(5):
            try:
                r = requests.get("https://api.open-meteo.com/v1/elevation", params=params, timeout=90)
                r.raise_for_status()
                vals = r.json()["elevation"]
                out[start:end] = vals
                break
            except Exception as e:
                print("elev retry", start, e)
                time.sleep(2 + attempt * 2)
        print("elev", end, "/", N, flush=True)
        time.sleep(0.35)
    return out

elev = fetch_elevation()
for i, h in enumerate(hexes):
    h["elev_m"] = float(elev[i]) if elev[i] is not None else None
print("elevation done; mean", round(float(np.mean([e for e in elev if e is not None])), 1))

# ---------- worldclim ----------
def tif_geo(path):
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        arr = p.asarray()
        scale = p.tags[33550].value
        tie = p.tags[33922].value
        return arr, float(scale[0]), float(scale[1]), float(tie[3]), float(tie[4])

def sample_grid(path, lons, lats):
    arr, px, py, x0, y0 = tif_geo(path)
    cols = np.clip(((lons - x0) / px).astype(int), 0, arr.shape[1] - 1)
    rows = np.clip(((y0 - lats) / py).astype(int), 0, arr.shape[0] - 1)
    return arr[rows, cols].astype(float)

prec = np.zeros(N)
for m in range(1, 13):
    p = RAW / "worldclim" / f"wc2.1_10m_prec_{m:02d}.tif"
    v = sample_grid(p, lons, lats)
    prec += np.where(v < -1000, 0, v)
    print("prec", m, flush=True)

tavg = np.zeros(N)
for m in range(1, 13):
    p = RAW / "worldclim" / f"wc2.1_10m_tavg_{m:02d}.tif"
    v = sample_grid(p, lons, lats)
    tavg += np.where(v < -1000, np.nan, v) / 12.0
print("worldclim done")
for i, h in enumerate(hexes):
    h["rain_mm"] = round(float(prec[i]), 1)
    h["temp_c"] = round(float(tavg[i]), 2)

# ---------- hex raster assignment helper ----------
hex_key = {}
for i, h in enumerate(hexes):
    hex_key[(h["q"], h["r"])] = i
key_arr = np.array(sorted((q + 1000) * 10000 + (r + 1000) for (q, r) in hex_key), dtype=np.int64)
idx_arr = np.array([hex_key[(q, r)] for (q, r) in sorted(hex_key)], dtype=np.int64)

def assign_pixels(lo, la):
    rad = np.pi / 180.0
    x = R_EARTH * lo * rad * np.cos(la * rad)
    y = R_EARTH * la * rad
    qq = (np.sqrt(3) / 3.0 * x - y / 3.0) / HEX_R
    rr = (2.0 / 3.0 * y) / HEX_R
    x0c, z0c = qq, rr
    y0c = -x0c - z0c
    rx, ry_, rz = np.rint(x0c), np.rint(y0c), np.rint(z0c)
    dx = np.abs(rx - x0c); dy = np.abs(ry_ - y0c); dz = np.abs(rz - z0c)
    cx = (dx > dy) & (dx > dz)
    cy = (~cx) & (dy > dz)
    rx = np.where(cx, -ry_ - rz, rx)
    ry_ = np.where(cy, -rx - rz, ry_)
    key = (rx.astype(np.int64) + 1000) * 10000 + (rz.astype(np.int64) + 1000)
    pos = np.searchsorted(key_arr, key)
    pos = np.clip(pos, 0, len(key_arr) - 1)
    valid = key_arr[pos] == key
    return idx_arr[pos], valid

# ---------- GHSL built-up ----------
print("GHSL...")
built_sum = np.zeros(N)
built_pix = np.zeros(N)
for path in sorted((RAW / "ghsl").glob("GHS_BUILT_*.tif")):
    try:
        with tifffile.TiffFile(path) as t:
            p = t.pages[0]
            arr = p.asarray()
            scale = p.tags[33550].value
            tie = p.tags[33922].value
            px, py, x0, y0 = float(scale[0]), float(scale[1]), float(tie[3]), float(tie[4])
    except Exception as e:
        print("skip", path.name, e); continue
    hgt, wid = arr.shape
    lo = x0 + (np.arange(wid) + 0.5) * px
    la = y0 - (np.arange(hgt) + 0.5) * py
    LO, LA = np.meshgrid(lo, la)
    hi, valid = assign_pixels(LO, LA)
    hi = hi[valid]
    vals = arr[valid].astype(float)
    vals = np.where(vals < 0, 0, vals)
    built_sum += np.bincount(hi, weights=vals, minlength=N)
    built_pix += np.bincount(hi, weights=np.ones_like(vals), minlength=N)
    print("ghsl", path.name, arr.shape, flush=True)

for i, h in enumerate(hexes):
    # built surface m2 per 1km cell -> fraction of cell covered
    frac = built_sum[i] / (max(built_pix[i], 1) * 1e6)
    h["built_share"] = round(float(min(1.0, max(0.0, frac))), 5)
print("ghsl done")

# ---------- ESA WorldCover ----------
print("WorldCover tiles...")
tiles = {}
for h in hexes:
    lat0 = int(math.floor(h["lat"] / 3.0) * 3)
    lon0 = int(math.floor(h["lon"] / 3.0) * 3)
    tiles[(lat0, lon0)] = True
tiles = sorted(tiles)
print("tiles", len(tiles))

LC_CLASSES = {10: "tree", 20: "shrub", 30: "grass", 40: "crop", 50: "built",
              60: "bare", 70: "snow", 80: "water", 90: "wetland", 95: "mangrove", 100: "moss"}
class_counts = {k: np.zeros(N) for k in LC_CLASSES}
pix_count = np.zeros(N)
BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N{lat:02d}E{lon:03d}_Map.tif"

def read_tile(t):
    lat0, lon0 = t
    url = BASE.format(lat=lat0, lon=lon0)
    fs = fsspec.filesystem("http")
    for attempt in range(3):
        try:
            with fs.open(url, "rb", block_size=2 * 1024 * 1024) as f:
                with tifffile.TiffFile(f) as tf:
                    pg = tf.pages[-1]
                    arr = pg.asarray(maxworkers=1)
                    p0 = tf.pages[0]
                    scale = p0.tags[33550].value
                    tie = p0.tags[33922].value
                    px = float(scale[0]) * p0.shape[1] / arr.shape[1]
                    py = float(scale[1]) * p0.shape[0] / arr.shape[0]
                    x0, y0 = float(tie[3]), float(tie[4])
            hgt, wid = arr.shape
            lo = x0 + (np.arange(wid) + 0.5) * px
            la = y0 - (np.arange(hgt) + 0.5) * py
            LO, LA = np.meshgrid(lo, la)
            hi, valid = assign_pixels(LO, LA)
            hi = hi[valid]; a = arr[valid]
            cnt = np.bincount(hi, minlength=N)
            out = {}
            for code in LC_CLASSES:
                out[code] = np.bincount(hi[a == code], minlength=N)
            return t, out, cnt
        except Exception as e:
            print("tile retry", t, e, flush=True)
            time.sleep(3 + attempt * 4)
    return t, None, None

with ThreadPoolExecutor(max_workers=6) as ex:
    futs = {ex.submit(read_tile, t): t for t in tiles}
    done = 0
    for fut in as_completed(futs):
        t, out, cnt = fut.result()
        done += 1
        if out is None:
            print("FAILED tile", t)
            continue
        for code in LC_CLASSES:
            class_counts[code] += out[code]
        pix_count += cnt
        print("wc", done, "/", len(tiles), t, flush=True)

for i, h in enumerate(hexes):
    tot = max(pix_count[i], 1)
    comp = {name: round(float(class_counts[code][i] / tot), 4) for code, name in LC_CLASSES.items()}
    h["landcover"] = comp
    h["cropland_share"] = comp["crop"]
    h["water_share_lc"] = comp["water"] + comp["wetland"] + comp["mangrove"]
    h["built_share_lc"] = comp["built"]
    h["lc_pixels"] = int(pix_count[i])

print("saving...")
for i, h in enumerate(hexes):
    if h.get("elev_m") is None:
        # nearest-neighbour fallback from hexes with elevation
        pass
save_json({"hexes": hexes}, PROC / "hexes_env.json")
print("saved", PROC / "hexes_env.json")
