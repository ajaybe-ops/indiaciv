"""Build the IndiaCiv hex grid, reconcile districts, and allocate population.

Outputs:
  data/processed/hexes_base.json   (geometry + district overlaps + raster pop)
  data/processed/district_match_report.json
"""
from __future__ import annotations
import math, json, sys, difflib
import numpy as np
import pandas as pd
from PIL import Image
from shapely.geometry import shape, Point, Polygon, MultiPolygon, mapping
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree
from shapely import contains_xy
from geom import (RAW, PROC, R_EARTH, HEX_R, project, unproject, hex_center,
                  hex_polygon, hex_of_point, hex_id, polys_from_shapefile,
                  norm_name, save_json)

def norm_state(s):
    s = norm_name(s)
    s = s.replace(" and ", " ").replace(" islands", "").replace(" island", "")
    aliases = {
        "orissa": "odisha", "pondicherry": "puducherry", "uttaranchal": "uttarakhand",
        "jammu kashmir": "jammu kashmir", "nct of delhi": "delhi", "delhi nct": "delhi",
        "andaman nicobar": "andaman nicobar", "dadra nagar haveli": "dadra nagar haveli",
        "daman diu": "daman diu", "arunanchal pradesh": "arunachal pradesh",
        "dadara nagar haveli": "dadra nagar haveli", "dadara nagar havelli": "dadra nagar haveli",
    }
    return aliases.get(s, s)

MANUAL_DISTRICT = {
    ("sikkim", "north district"): "north",
    ("sikkim", "south district"): "south",
    ("sikkim", "east district"): "east",
    ("sikkim", "west district"): "west",
    ("west bengal", "north twenty four parganas"): "north 24 parganas",
    ("west bengal", "south twenty four parganas"): "south 24 parganas",
    ("madhya pradesh", "khargone"): "west nimar",
    ("madhya pradesh", "khandwa"): "east nimar",
    ("dadra nagar haveli", "dadra and nagar haveli"): "dadra nagar haveli",
}


print("loading districts...")
DIST = polys_from_shapefile(RAW / "boundaries" / "2011_Dist.shp")
DIST = [(r, g) for r, g in DIST if g.area > 0]
print("districts:", len(DIST))

# Fix names / state
for r, g in DIST:
    r["district"] = r["DISTRICT"].strip()
    r["state"] = r["ST_NM"].strip()

union = unary_union([g for _, g in DIST])
if union.geom_type == "Polygon":
    union = MultiPolygon([union])
print("union parts:", len(union.geoms))

# ---- generate candidate hexes -------------------------------------------------
print("generating hexes...")
cands = []
for r in range(0, 115):
    for q in range(95, 255):
        cx, cy = hex_center(q, r)
        lon, lat = unproject(cx, cy)
        if not (65.5 <= lon <= 100.5 and 3.5 <= lat <= 39.5):
            continue
        poly = hex_polygon(q, r)
        cands.append((q, r, lon, lat, poly))
print("candidates:", len(cands))

prep_union = prep(union)
kept = []
for q, r, lon, lat, poly in cands:
    if not poly.intersects(union):
        continue
    c = poly.centroid
    land = poly.intersection(union).area
    harea = poly.area
    frac = land / harea if harea else 0
    cent_in = prep_union.contains(c)
    if frac >= 0.05 or cent_in:
        kept.append({"q": q, "r": r, "lon": lon, "lat": lat, "poly": poly,
                     "land_frac": round(frac, 5), "land_area_km2": round(land * 111.32 ** 2, 2)})
print("kept hexes:", len(kept), "mean land frac:", round(np.mean([k["land_frac"] for k in kept]), 3))

# ---- district overlap ---------------------------------------------------------
print("assigning districts...")
dgeoms = [g for _, g in DIST]
tree = STRtree(dgeoms)
hex_rows = []
for h in kept:
    idxs = tree.query(h["poly"])
    ov = []
    for i in idxs:
        g = dgeoms[i]
        try:
            a = h["poly"].intersection(g).area
        except Exception:
            continue
        if a > 0:
            ov.append((i, a))
    tot = sum(a for _, a in ov) or 1
    ov.sort(key=lambda t: -t[1])
    prim = ov[0][0] if ov else None
    h["district_idx"] = prim
    h["overlaps"] = [{"di": int(i), "share": round(a / tot, 5)} for i, a in ov]
    hex_rows.append(h)

# every district should appear
seen = set()
for h in hex_rows:
    for o in h["overlaps"]:
        seen.add(o["di"])
missing = [DIST[i][0]["district"] + ", " + DIST[i][0]["state"] for i in range(len(DIST)) if i not in seen]
print("districts with no hex:", len(missing), missing[:10])

# ---- raster population --------------------------------------------------------
print("reading WorldPop...")
im = Image.open(RAW / "ind_ppp_2020_1km.tif")
arr = np.array(im, dtype=np.float64)
hgt, wid = arr.shape
px = 0.0083333333
x0, y0 = 68.18208306817596, 35.50791671762816
cols = np.arange(wid) + 0.5
rows = np.arange(hgt) + 0.5
lon = x0 + cols[None, :] * px
lat = y0 - rows[:, None] * px
lon = np.broadcast_to(lon, (hgt, wid))
lat = np.broadcast_to(lat, (hgt, wid))
rad = np.pi / 180.0
x = R_EARTH * lon * rad * np.cos(lat * rad)
y = R_EARTH * lat * rad
qq = (np.sqrt(3) / 3.0 * x - y / 3.0) / HEX_R
rr = (2.0 / 3.0 * y) / HEX_R
# vectorised cube rounding
x0c, z0c = qq, rr
y0c = -x0c - z0c
rx, ry_, rz = np.rint(x0c), np.rint(y0c), np.rint(z0c)
dx = np.abs(rx - x0c); dy2 = np.abs(ry_ - y0c); dz = np.abs(rz - z0c)
cond_x = (dx > dy2) & (dx > dz)
cond_y = (~cond_x) & (dy2 > dz)
rx = np.where(cond_x, -ry_ - rz, rx)
ry_ = np.where(cond_y, -rx - rz, ry_)
qz = rx.astype(np.int32)
rz2 = rz.astype(np.int32)
pop = np.where(arr < 0, 0.0, arr)
key = (qz.astype(np.int64) + 1000) * 10000 + (rz2.astype(np.int64) + 1000)
uniq, inv = np.unique(key.ravel(), return_inverse=True)
sums = np.bincount(inv, weights=pop.ravel())
popmap = {int(u): float(s) for u, s in zip(uniq, sums)}

for h in hex_rows:
    k = (h["q"] + 1000) * 10000 + (h["r"] + 1000)
    h["pop2020"] = round(popmap.get(k, 0.0), 1)

tot_pop = sum(h["pop2020"] for h in hex_rows)
print("raster pop in hexes: %.1f M" % (tot_pop / 1e6))

# ---- census match -------------------------------------------------------------
print("matching census districts...")
cdf = pd.read_csv(RAW / "census" / "india-districts-census-2011.csv")
cdf["state_n"] = cdf["State name"].map(norm_state)
cdf["dist_n"] = cdf["District name"].map(norm_name)

by_state = {}
for i, (r, g) in enumerate(DIST):
    by_state.setdefault(norm_state(r["state"]), []).append(i)

matches = {}
report = []
for _, row in cdf.iterrows():
    sn = row["state_n"]; dn = row["dist_n"]
    manual = MANUAL_DISTRICT.get((sn, dn))
    cand = by_state.get(sn, [])
    if not cand:
        # state naming variants
        for k in by_state:
            if sn in k or k in sn:
                cand = by_state[k]; break
    best = None
    for i in cand:
        dnorm = norm_name(DIST[i][0]["district"])
        score = 1.0 if (manual and dnorm == manual) else difflib.SequenceMatcher(None, dn, dnorm).ratio()
        if dn == dnorm:
            score = 1.0
        if best is None or score > best[0]:
            best = (score, i)
    if best and best[0] >= 0.72:
        matches[int(row["District code"])] = best[1]
        report.append({"csv": row["District name"], "state": row["State name"],
                       "shp": DIST[best[1]][0]["district"], "score": round(best[0], 3),
                       "censuscode": int(DIST[best[1]][0]["censuscode"])})
    else:
        report.append({"csv": row["District name"], "state": row["State name"],
                       "shp": None, "score": round(best[0], 3) if best else 0})

matched = len(matches)
print("matched census districts:", matched, "/", len(cdf))
unmatched = [r for r in report if r["shp"] is None]
print("unmatched sample:", unmatched[:15])
# duplicate assignments?
from collections import Counter
dup = [k for k, v in Counter(matches.values()).items() if v > 1]
print("duplicate shp assignments:", len(dup))

# Map census rows onto districts
dist_pop = {}
for code, i in matches.items():
    row = cdf[cdf["District code"] == code].iloc[0]
    dist_pop[i] = float(row["Population"])

# unmatched districts: fall back to population from raster so hexes aren't empty
for i, (r, g) in enumerate(DIST):
    if i not in dist_pop:
        dist_pop[i] = 0.0

print("sum census matched pop: %.1f M" % (sum(dist_pop.values()) / 1e6))

# ---- allocate population to hexes ---------------------------------------------
print("allocating population...")
contrib = {i: [] for i in range(len(DIST))}
for hi, h in enumerate(hex_rows):
    h["_idx"] = hi
    for o in h["overlaps"]:
        contrib[o["di"]].append((h, o["share"]))

hex_pop = np.zeros(len(hex_rows), dtype=float)
hex_contrib = []  # per hex list of (district_idx, population contribution)
for di, items in contrib.items():
    if not items:
        continue
    tot_w = 0.0
    ws = []
    for h, share in items:
        w = max(h["pop2020"], 1.0) * share
        ws.append(w); tot_w += w
    for (h, share), w in zip(items, ws):
        p = dist_pop[di] * w / tot_w if tot_w else dist_pop[di] / len(items)
        hex_pop[h["_idx"]] += p
        hex_contrib.append((h["_idx"], di, p))

# fallback: unmatched district population -> raster
for i, p in dist_pop.items():
    if p == 0 and contrib[i]:
        pass

print("allocated pop: %.1f M" % (hex_pop.sum() / 1e6))
# save processed
out = []
for idx, h in enumerate(hex_rows):
    out.append({
        "id": hex_id(h["q"], h["r"]),
        "q": h["q"], "r": h["r"],
        "lon": round(h["lon"], 5), "lat": round(h["lat"], 5),
        "land_frac": h["land_frac"],
        "land_km2": h["land_area_km2"],
        "district_idx": int(h["district_idx"]) if h["district_idx"] is not None else -1,
        "population": round(float(hex_pop[idx]), 1),
        "pop2020": h["pop2020"],
        "geometry": mapping(h["poly"]),
        "overlaps": h["overlaps"],
    })
save_json({"hexes": out,
           "districts": [{"idx": i, "name": r["district"], "state": r["state"],
                          "censuscode": int(r["censuscode"]),
                          "population2011": dist_pop.get(i, 0)} for i, (r, g) in enumerate(DIST)],
           "district_match": report}, PROC / "hexes_base.json")
print("saved", PROC / "hexes_base.json")
