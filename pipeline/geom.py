"""Shared geometry helpers for IndiaCiv.

Custom pointy-top hex grid in an equal-area sinusoidal projection.
Cell circumradius = 25 km (~43.3 km across flats, ~1,624 km^2).
"""
from __future__ import annotations
import math, json, os, re, unicodedata
from pathlib import Path
import shapefile
from shapely.geometry import shape, Polygon, MultiPolygon, mapping, Point
from shapely.ops import unary_union, transform

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
PUB = ROOT / "public" / "data"
PROC.mkdir(parents=True, exist_ok=True)
PUB.mkdir(parents=True, exist_ok=True)

R_EARTH = 6371008.8
HEX_R = 25000.0  # metres, circumradius


def project(lon, lat):
    """Sinusoidal equal-area projection (metres)."""
    return (R_EARTH * math.radians(lon) * math.cos(math.radians(lat)),
            R_EARTH * math.radians(lat))


def unproject(x, y):
    lat = math.degrees(y / R_EARTH)
    lon = math.degrees(x / (R_EARTH * math.cos(math.radians(lat))))
    return (lon, lat)


def project_geom(g):
    return transform(lambda xs, ys, zs=None: ([project(x, y)[0] for x, y in zip(xs, ys)],
                                               [project(x, y)[1] for x, y in zip(xs, ys)]), g)


def unproject_geom(g):
    return transform(lambda xs, ys, zs=None: ([unproject(x, y)[0] for x, y in zip(xs, ys)],
                                               [unproject(x, y)[1] for x, y in zip(xs, ys)]), g)


def hex_center(q, r):
    x = HEX_R * math.sqrt(3) * (q + r / 2.0)
    y = HEX_R * 1.5 * r
    return x, y


def hex_polygon(q, r, proj=True):
    cx, cy = hex_center(q, r)
    pts = []
    for k in range(6):
        ang = math.radians(30 + 60 * k)
        pts.append((cx + HEX_R * math.cos(ang), cy + HEX_R * math.sin(ang)))
    poly = Polygon(pts)
    return unproject_geom(poly) if proj else poly


def hex_of_point(lon, lat):
    x, y = project(lon, lat)
    q = (math.sqrt(3) / 3.0 * x - y / 3.0) / HEX_R
    r = (2.0 / 3.0 * y) / HEX_R
    return cube_round(q, r)


def cube_round(q, r):
    x, z = q, r
    y = -x - z
    rx, ry, rz = round(x), round(y), round(z)
    dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry
    return int(rx), int(rz)


def hex_id(q, r):
    return f"H{q:+05d}{r:+05d}"


def polys_from_shapefile(path):
    r = shapefile.Reader(str(path))
    fields = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(fields, sr.record))
        pts = sr.shape.points
        parts = list(sr.shape.parts) + [len(pts)]
        rings = []
        for i in range(len(parts) - 1):
            ring = pts[parts[i]:parts[i + 1]]
            if len(ring) >= 3:
                rings.append(ring)
        polys = []
        # pyshp gives rings in order; classify by signed area / orientation
        cur = None
        for ring in rings:
            from shapely.geometry import LinearRing
            lr = LinearRing(ring)
            if lr.is_ccw:
                if cur is not None:
                    polys.append(cur)
                cur = [ring]
            else:
                if cur is not None:
                    cur.append(ring)
                else:
                    cur = [ring]
        if cur:
            polys.append(cur)
        geoms = []
        for ringset in polys:
            try:
                g = Polygon(ringset[0], ringset[1:])
                if not g.is_valid:
                    g = g.buffer(0)
                if not g.is_empty:
                    geoms.append(g)
            except Exception:
                continue
        if not geoms:
            continue
        geom = geoms[0] if len(geoms) == 1 else MultiPolygon(geoms)
        out.append((rec, geom))
    return out


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def save_json(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    return path
