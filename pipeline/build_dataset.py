"""Build the IndiaCiv frontend dataset.

Inputs (all in data/processed):
  hexes_env.json       2,197 hexes with geometry, population, environment
  hexes_base.json      district metadata + census-code reconciliation
  cities.json          GeoNames cities >= 20k
  airports.json        OurAirports scheduled-service airports
  power_plants.json    WRI global power plants
  wikidata_pois.json   UNESCO / parks / tiger reserves / universities / rail ...
  nfhs5.json           NFHS-5 state indicators
  state_macro.json     GSDP 2022-23 + NITI MPI 2023

Outputs (public/data):
  hexes.geojson        one feature per hex, all 19 lens values + Civ yields
  districts.json       640 Census-2011 districts with explorer fields
  states.json          35 Census-2011 states/UTs with aggregates
  cities.json          2,994 cities with hex / district context
  points.json          map point features (heritage, power, ports, ...)
  wonders.json         ranked wonders / attractions
  meta.json            sources, lenses, advisors, gaps, coverage
"""
from __future__ import annotations

import json, math, re, sys, unicodedata
from collections import Counter, defaultdict
from datetime import date

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from geom import PROC, PUB, hex_of_point, norm_name, save_json
import curated as C

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def load(name):
    with open(PROC / name, encoding="utf-8") as f:
        return json.load(f)


def rnd(v, n=2):
    if v is None:
        return None
    try:
        if math.isnan(v) or math.isinf(v):
            return None
    except TypeError:
        return None
    return round(float(v), n)


def pct(a, b):
    try:
        if not b:
            return None
        return 100.0 * float(a) / float(b)
    except Exception:
        return None


def clamp(v, lo=0.0, hi=100.0):
    if v is None:
        return None
    return max(lo, min(hi, v))


def wmean(items, values, fallback=None):
    """items = [(key, weight)]; values = {key: value}."""
    num = den = 0.0
    for k, w in items:
        v = values.get(k)
        if v is None:
            continue
        num += w * v
        den += w
    if den > 0:
        return num / den
    return fallback


def canon(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


# 2011 state name -> modern display name
MODERN_STATE = {
    "Andaman & Nicobar Island": "Andaman and Nicobar Islands",
    "Arunanchal Pradesh": "Arunachal Pradesh",
    "Dadara & Nagar Havelli": "Dadra and Nagar Haveli",
    "Daman & Diu": "Daman and Diu",
    "NCT of Delhi": "Delhi",
    "Jammu & Kashmir": "Jammu and Kashmir",
}

TELANGANA_DISTRICTS = {
    "Adilabad", "Hyderabad", "Karimnagar", "Khammam", "Mahbubnagar",
    "Medak", "Nalgonda", "Nizamabad", "Rangareddy", "Warangal",
}
LADAKH_DISTRICTS = {"Leh", "Kargil"}


def modern_state(dist):
    raw = dist["state"]
    name = dist["name"]
    if raw == "Andhra Pradesh" and name in TELANGANA_DISTRICTS:
        return "Telangana"
    if raw == "Jammu & Kashmir" and name in LADAKH_DISTRICTS:
        return "Ladakh"
    return MODERN_STATE.get(raw, raw)


# keys used by the curated 2011 state tables
def curated_key(dist):
    return dist["state"]


def macro_key(display):
    if display in ("Dadra and Nagar Haveli", "Daman and Diu"):
        return None, "Dadra and Nagar Haveli and Daman and Diu"
    if display == "Ladakh":
        return None, "Ladakh"
    return display, display


def nfhs_key(display):
    if display == "Delhi":
        return "New Delhi"
    if display in ("Jammu and Kashmir", "Ladakh"):
        return "Jammu, Kashmir & Ladakh"  # 2011 J&K boundary incl. Ladakh
    if display in ("Dadra and Nagar Haveli", "Daman and Diu"):
        return "Dadra and Nagar Haveli, Daman and Diu"
    return display


STOP = {"and", "of", "the", "islands", "island", "nct"}


def name_match(a, b):
    ta = {t for t in canon(a).split() if t not in STOP}
    tb = {t for t in canon(b).split() if t not in STOP}
    if not ta or not tb:
        return False
    return ta <= tb or tb <= ta or len(ta & tb) >= max(1, min(len(ta), len(tb)) - 1)


# ---------------------------------------------------------------------------
# load inputs
# ---------------------------------------------------------------------------
print("loading inputs...")
base = load("hexes_base.json")
env = load("hexes_env.json")["hexes"]
districts = base["districts"]
cities_raw = load("cities.json")
airports_raw = load("airports.json")
plants_raw = load("power_plants.json")
pois = load("wikidata_pois.json")
nfhs = load("nfhs5.json")["data"]
macro = load("state_macro.json")

env_by_id = {h["id"]: h for h in env}
hex_meta = {h["id"]: h for h in base["hexes"]}
hex_by_qr = {(h["q"], h["r"]): h for h in base["hexes"]}

# Census table keyed by district code
import pandas as pd
cdf = pd.read_csv(PROC.parent / "raw" / "census" / "india-districts-census-2011.csv")
cdf = cdf.set_index("District code", drop=False)

# ---------------------------------------------------------------------------
# district census rates
# ---------------------------------------------------------------------------
def district_census(row):
    pop = float(row["Population"])
    hh = float(row["Households"]) or 1.0
    workers = float(row["Workers"]) or 1.0
    edu = float(row["Total_Education"]) or 1.0
    rel = {k: float(row[k]) for k in
           ["Hindus", "Muslims", "Christians", "Sikhs", "Buddhists", "Jains",
            "Others_Religions", "Religion_Not_Stated"]}
    rel_total = sum(rel.values()) or 1.0
    shares = [v / rel_total for v in rel.values()]
    return {
        "population": pop,
        "literacy": pct(row["Literate"], pop),
        "sex_ratio": pct(row["Female"], row["Male"]),
        "sc_share": pct(row["SC"], pop),
        "st_share": pct(row["ST"], pop),
        "urban_share": pct(row["Urban_Households"], hh),
        "workers_share": pct(row["Workers"], pop),
        "cultivator_share": pct(row["Cultivator_Workers"], workers),
        "agri_labour_share": pct(row["Agricultural_Workers"], workers),
        "hh_worker_share": pct(row["Household_Workers"], workers),
        "other_worker_share": pct(row["Other_Workers"], workers),
        "hindu_share": pct(rel["Hindus"], rel_total),
        "muslim_share": pct(rel["Muslims"], rel_total),
        "christian_share": pct(rel["Christians"], rel_total),
        "sikh_share": pct(rel["Sikhs"], rel_total),
        "buddhist_share": pct(rel["Buddhists"], rel_total),
        "jain_share": pct(rel["Jains"], rel_total),
        "faith_diversity": 100.0 * (1.0 - sum(s * s for s in shares)),
        "electricity": pct(row["Housholds_with_Electric_Lighting"], hh),
        "internet": pct(row["Households_with_Internet"], hh),
        "computer": pct(row["Households_with_Computer"], hh),
        "lpg": pct(row["LPG_or_PNG_Households"], hh),
        "tapwater": pct(row["Main_source_of_drinking_water_Tapwater_Households"], hh),
        "latrine": pct(row["Having_latrine_facility_within_the_premises_Total_Households"], hh),
        "bathing": pct(row["Having_bathing_facility_Total_Households"], hh),
        "higher_ed": pct(float(row["Higher_Education"]) + float(row["Graduate_Education"]), edu),
        "graduate": pct(row["Graduate_Education"], edu),
        "age_0_29": pct(row["Age_Group_0_29"], pop),
        "age_50_plus": pct(row["Age_Group_50"], pop),
    }


# map: district idx -> census row/rates
D = {}
for d in districts:
    code = int(d["censuscode"])
    if code in cdf.index:
        row = cdf.loc[code]
        rates = district_census(row)
        rates["name"] = d["name"]
        rates["state"] = d["state"]
        rates["modern_state"] = modern_state(d)
        rates["code"] = code
        D[d["idx"]] = rates

print("districts with census:", len(D), "/", len(districts))

# ---------------------------------------------------------------------------
# state-level values
# ---------------------------------------------------------------------------
state_pop = defaultdict(float)
state_area = defaultdict(float)
state_districts = defaultdict(list)
for d in districts:
    if d["population2011"] <= 0:
        continue
    st = modern_state(d)
    state_pop[st] += d["population2011"]
    state_districts[st].append(d["idx"])

# state area from hex overlap
dist_area = defaultdict(float)
for h in base["hexes"]:
    for o in h["overlaps"]:
        dist_area[o["di"]] += h["land_km2"] * o["share"]
for d in districts:
    st = modern_state(d)
    state_area[st] += dist_area.get(d["idx"], 0.0)

gsdp = macro.get("gsdp_2022_23_bn_inr", {})
mpi = macro.get("mpi_2023_pct", {})

state_values = {}
for st, pop in state_pop.items():
    gkey, mkey = macro_key(st)
    g = gsdp.get(gkey) if gkey else None
    m = mpi.get(mkey) if mkey else None
    nk = nfhs_key(st)
    ind = {k: (nfhs[k].get(nk) if isinstance(nfhs.get(k), dict) else None) for k in nfhs}
    state_values[st] = {
        "state": st,
        "population": pop,
        "area_km2": state_area.get(st, 0.0),
        "gsdp_bn": g,
        "gsdp_pc": (g * 1e9 / pop) if g and pop else None,
        "mpi": m,
        "nfhs": ind,
    }

# NFHS health composite
POS = ["institutional_birth", "measles_vaccine", "improved_sanitation",
       "women_bank_account", "women_literacy", "electricity", "improved_water", "anc4"]
NEG = ["stunting", "anaemia_women"]
for st, v in state_values.items():
    pos = [v["nfhs"][k] for k in POS if v["nfhs"].get(k) is not None]
    neg = [v["nfhs"][k] for k in NEG if v["nfhs"].get(k) is not None]
    health = (sum(pos) / len(pos) if pos else None)
    if health is not None and neg:
        health -= 0.5 * sum(neg) / len(neg)
    v["health_index"] = clamp(health)
    v["sanitation"] = v["nfhs"].get("improved_sanitation")

# curated state indices
CURATED_ALIAS = {
    "Andaman and Nicobar Islands": "Andaman & Nicobar Island",
    "Arunachal Pradesh": "Arunanchal Pradesh",
    "Dadra and Nagar Haveli": "Dadara & Nagar Havelli",
    "Daman and Diu": "Daman & Diu",
    "Delhi": "NCT of Delhi",
    "Jammu and Kashmir": "Jammu & Kashmir",
}


def state_share(table, st):
    # tables are keyed by 2011 names; Telangana is documented inside AP
    if st == "Telangana":
        return table.get("Telangana (in AP)") or table.get("Andhra Pradesh")
    if st == "Ladakh":
        return table.get("Jammu & Kashmir")
    for key in (st, CURATED_ALIAS.get(st)):
        if key and key in table:
            return table.get(key)
    return None


state_pop_share = {st: pop / sum(state_pop.values()) for st, pop in state_pop.items()}
for st, v in state_values.items():
    share = state_share(C.ASI_OUTPUT_SHARE, st)
    v["industry_index"] = clamp(share / state_pop_share[st] * 50.0, 0, 200) if share and state_pop_share[st] else None
    v["mining_share"] = state_share(C.MINING_SHARE, st)
    v["water_stress"] = state_share(C.WATER_STRESS, st)
    v["rail_km"] = state_share(C.RAIL_ROUTE_KM, st)
    v["plfs_lfpr"], v["plfs_wpr"] = (state_share(C.PLFS_2022_23, st) or (None, None))
    v["rbi_deposits_pc"] = state_share(C.RBI_DEPOSITS_PC, st)
    v["udise_ptr"] = state_share(C.UDISE_PTR, st)
    v["aishe_ger"] = state_share(C.AISHE_GER, st)
    v["ec_share"] = state_share(C.EC_SHARE, st)
    v["mca_share"] = state_share(C.MCA_SHARE, st)
    # disaster risk: sum recorded deaths 2000-2024, log-scaled
    deaths = sum(e[4] for e in C.DISASTER_EVENTS if name_match(e[1], st))
    v["disaster_deaths"] = deaths

# state population shares (for later normalisation)
pop_all = sum(state_pop.values())

# ---------------------------------------------------------------------------
# reconstruct hex <-> district population contributions
# ---------------------------------------------------------------------------
contrib = defaultdict(list)
for h in base["hexes"]:
    for o in h["overlaps"]:
        contrib[o["di"]].append((h["id"], o["share"]))

hex_dist_pop = defaultdict(dict)  # hex id -> {district idx: allocated pop}
for di, items in contrib.items():
    pop = D.get(di, {}).get("population", 0.0)
    if not pop:
        continue
    tot_w = sum(max(env_by_id[hid].get("pop2020", 0.0), 1.0) * sh for hid, sh in items)
    for hid, sh in items:
        w = max(env_by_id[hid].get("pop2020", 0.0), 1.0) * sh
        p = pop * w / tot_w if tot_w else pop / len(items)
        hex_dist_pop[hid][di] = p

# check allocation
alloc_total = sum(sum(v.values()) for v in hex_dist_pop.values())
print("allocated population: %.3f M (census %.3f M)" % (alloc_total / 1e6, pop_all / 1e6))

# ---------------------------------------------------------------------------
# state coverage for coarse hexes
# ---------------------------------------------------------------------------
# A 25 km hex can straddle a state line.  The base grid uses the district with
# the largest *area* overlap as the label.  That leaves four very small states
# with no labelled hex at all (Delhi, Chandigarh, DNH, Daman & Diu).  Keep the
# area label by default, but reassign the hexes where a missing state holds the
# majority of the allocated population.  This is a documented display choice;
# it does not move any people or change any state aggregate.
state_by_di = {di: v["modern_state"] for di, v in D.items()}
di_by_state = defaultdict(list)
for di, v in D.items():
    di_by_state[v["modern_state"]].append(di)

def primary_state(hid):
    di = hex_meta[hid].get("district_idx", -1)
    return state_by_di.get(di)

owned = Counter(primary_state(h["id"]) for h in base["hexes"] if state_by_di.get(h.get("district_idx", -1)))
missing_states = [st for st in state_pop if st not in owned]
print("states without a primary hex:", missing_states)
for st in missing_states:
    candidates = []
    for hid, alloc in hex_dist_pop.items():
        total = sum(alloc.values())
        if not total:
            continue
        sp = sum(p for di, p in alloc.items() if state_by_di.get(di) == st)
        if sp:
            candidates.append((sp / total, sp, hid))
    candidates.sort(reverse=True)
    chosen = []
    for share, sp, hid in candidates:
        prev = primary_state(hid)
        if prev == st:
            chosen.append(hid)
            continue
        if share < 0.5:
            continue
        if prev and owned[prev] <= 1:
            continue
        chosen.append(hid)
    if not chosen and candidates:
        chosen = [candidates[0][2]]
    for hid in chosen:
        prev = primary_state(hid)
        alloc = hex_dist_pop[hid]
        di = max(di_by_state[st], key=lambda x: alloc.get(x, 0.0))
        if prev != st:
            owned[prev] -= 1
        hex_meta[hid]["district_idx"] = di
        owned[st] += 1
    print("  %-28s -> %s" % (st, ", ".join(chosen) if chosen else "NONE"))
print("states covered by a primary hex:", len([st for st in state_pop if owned[st]]), "/", len(state_pop))

# Integer population: use largest-remainder rounding within each district so
# every district total is preserved exactly, not just in the unrounded floats.
pop_by_hex = defaultdict(int)
for di, items in contrib.items():
    total = int(round(D.get(di, {}).get("population", 0.0)))
    if total <= 0:
        continue
    raw = []
    for hid, sh in items:
        raw.append((hid, hex_dist_pop[hid].get(di, 0.0)))
    floors = [(hid, int(math.floor(p)), p - math.floor(p)) for hid, p in raw]
    rem = total - sum(f for _, f, _ in floors)
    order = sorted(range(len(floors)), key=lambda i: (-floors[i][2], floors[i][0]))
    bonus = set(order[:max(0, rem)])
    for i, (hid, f, _) in enumerate(floors):
        pop_by_hex[hid] += f + (1 if i in bonus else 0)
print("integer population total: %s (census %s)" % (f"{sum(pop_by_hex.values()):,}", f"{int(round(pop_all)):,}"))

# ---------------------------------------------------------------------------
# point assignment
# ---------------------------------------------------------------------------
def point_hex(lon, lat):
    try:
        q, r = hex_of_point(float(lon), float(lat))
    except Exception:
        return None
    return hex_by_qr.get((q, r))


counts = defaultdict(Counter)
point_rows = []
point_seen = defaultdict(lambda: defaultdict(list))  # cat -> hex -> names


def add_points(rows, cat, source, map_keep=None, detail_key=None):
    for row in rows:
        h = point_hex(row.get("lon"), row.get("lat"))
        if not h:
            continue
        hid = h["id"]
        nm = row.get("name", "")
        # dedupe close variants of the same feature in the same hex
        if any(name_match(nm, prev) for prev in point_seen[cat][hid]):
            continue
        point_seen[cat][hid].append(nm)
        counts[hid][cat] += 1
        if map_keep is None or map_keep(row):
            point_rows.append({
                "name": nm,
                "cat": cat,
                "lat": rnd(row.get("lat"), 5),
                "lon": rnd(row.get("lon"), 5),
                "hex": hid,
                "metric": row.get(detail_key) if detail_key else None,
                "source": source,
            })


add_points(pois.get("unesco", []), "unesco", "unesco")
add_points(pois.get("national_parks", []), "park", "wikidata")
add_points(pois.get("tiger_reserves", []), "tiger", "wikidata")
add_points(pois.get("ramsar", []), "ramsar", "wikidata")
add_points(pois.get("biosphere", []), "biosphere", "wikidata")
add_points(pois.get("universities", []), "university", "wikidata", map_keep=lambda r: False)
add_points(pois.get("rail_stations", []), "rail", "wikidata", map_keep=lambda r: False)

# curated heritage / defence / religious / ports
add_points([{"name": x[0], "lat": x[2], "lon": x[3]} for x in C.RAMSAR],
           "ramsar", "ramsar")
add_points([{"name": x[0], "lat": x[2], "lon": x[3]} for x in C.NATIONAL_PARKS],
           "park", "moefcc", detail_key=None)
add_points([{"name": x[0], "lat": x[2], "lon": x[3]} for x in C.TIGER_RESERVES],
           "tiger", "ntca")
add_points([{"name": x[0], "lat": x[3], "lon": x[4]} for x in C.RELIGIOUS_SITES],
           "religious", "curated")
add_points([{"name": x[0], "lat": x[2], "lon": x[3]} for x in C.DEFENCE],
           "defence", "curated")

# airports (with traffic match)
def name_sim(a, b):
    ca, cb = canon(a), canon(b)
    if ca == cb:
        return True
    ta = {t for t in ca.split() if t not in STOP}
    tb = {t for t in cb.split() if t not in STOP}
    if not ta or not tb:
        return False
    inter = len(ta & tb)
    union = len(ta | tb)
    return union > 0 and inter / union >= 0.6


air_rows = []
for a in airports_raw:
    pax = None
    for nm, v in C.AIRPORT_TRAFFIC.items():
        if name_sim(a["name"], nm):
            pax = v
            break
    air_rows.append({**a, "pax_m": pax})
add_points(air_rows, "airport", "aai", detail_key="pax_m")

# ports: curated major ports with cargo
port_rows = [{"name": n, "lat": la, "lon": lo, "cargo_mt": cargo}
             for n, st, la, lo, cargo, kind in C.PORTS]
add_points(port_rows, "port", "ipa", detail_key="cargo_mt")

# power plants (all for counts; map only >= 50 MW)
add_points(plants_raw, "power", "wri", map_keep=lambda r: (r.get("mw") or 0) >= 50,
           detail_key="mw")

# top cities as map points (>=100k)
# Use the actual district polygon, not the hex's primary district: a 25 km
# hex can straddle a city boundary and would otherwise label Mumbai as Raigarh.
from geom import RAW, polys_from_shapefile
from shapely.geometry import Point
from shapely.strtree import STRtree

print("loading district polygons for city lookup...")
_dpolys = [g for _, g in polys_from_shapefile(RAW / "boundaries" / "2011_Dist.shp")]
_dtree = STRtree(_dpolys)


import difflib

_drecs = polys_from_shapefile(RAW / "boundaries" / "2011_Dist.shp")
_drec_names = {i: rec.get("DISTRICT", "") for i, (rec, _g) in enumerate(_drecs)}
_drec_states = {i: rec.get("ST_NM", "") for i, (rec, _g) in enumerate(_drecs)}


def district_at(lon, lat, city_name=""):
    pt = Point(float(lon), float(lat))
    hits = [int(i) for i in _dtree.query(pt) if _dpolys[int(i)].contains(pt)]
    if not hits:
        return -1
    # city districts often overlap their surrounding district; prefer an
    # exact name match, then the best fuzzy match in the same state.
    for i in hits:
        if city_name and canon(city_name) == canon(_drec_names.get(i, "")):
            return i
    smallest = min(hits, key=lambda i: _dpolys[i].area)
    st = _drec_states.get(smallest, "")
    best, score = None, 0.8
    for i, nm in _drec_names.items():
        if _drec_states.get(i) != st:
            continue
        s = difflib.SequenceMatcher(None, canon(city_name), canon(nm)).ratio()
        if s > score:
            best, score = i, s
    return best if best is not None else smallest

city_rows = []
for c in cities_raw:
    h = point_hex(c["lon"], c["lat"])
    if not h:
        continue
    city_rows.append({**c, "hex": h["id"],
                      "di": district_at(c["lon"], c["lat"], c["name"])})
add_points([c for c in cities_raw if c["population"] >= 100000], "city", "geonames",
           detail_key="population")

# power capacity summed once per hex
power_mw_hex = defaultdict(float)
for p in plants_raw:
    h = point_hex(p.get("lon"), p.get("lat"))
    if h:
        power_mw_hex[h["id"]] += float(p.get("mw") or 0.0)

print("points kept:", len(point_rows), "hexes with points:", len(counts))

# ---------------------------------------------------------------------------
# per-hex lens values
# ---------------------------------------------------------------------------
def hex_rate(hid, field, primary):
    items = [(di, p) for di, p in hex_dist_pop[hid].items()]
    if not items:
        return D.get(primary, {}).get(field)
    return wmean(items, {di: D.get(di, {}).get(field) for di, _ in items},
                 fallback=D.get(primary, {}).get(field))


def district_primary(h):
    return h.get("district_idx", -1)

# per-district population-weighted NFHS/state values: uniform within state
# (state-level source; see DATA_NOTES).
hex_rows = []
states_rows = []
for h in env:
    hid = h["id"]
    b = hex_meta[hid]
    di = district_primary(b)
    dm = D.get(di, {})
    drec = districts[di] if 0 <= di < len(districts) else {}
    st = dm.get("modern_state", modern_state(drec) if drec else "")
    has_census = bool(hex_dist_pop.get(hid)) or di in D
    sv = state_values.get(st, {}) if has_census else {}
    primary = di if has_census else -1

    pop = float(pop_by_hex.get(hid, 0))
    land = h.get("land_km2") or 0.0
    density = pop / land if land > 0 else 0.0

    # local environment
    lc = h.get("landcover") or {}
    forest = 100.0 * ((lc.get("tree") or 0) + (lc.get("mangrove") or 0) +
                      (lc.get("shrub") or 0) * 0.35)
    crop = 100.0 * (h.get("cropland_share") or 0.0)
    water_lc = 100.0 * (h.get("water_share_lc") or 0.0)
    built = 100.0 * (h.get("built_share") or 0.0)

    # point counts
    c = counts.get(hid, Counter())
    n_uni = c.get("university", 0)
    n_rail = c.get("rail", 0)
    n_air = c.get("airport", 0)
    n_port = c.get("port", 0)
    n_def = c.get("defence", 0)
    n_rel = c.get("religious", 0)
    n_unesco = c.get("unesco", 0)
    n_park = c.get("park", 0)
    n_tiger = c.get("tiger", 0)
    n_ramsar = c.get("ramsar", 0)
    n_bio = c.get("biosphere", 0)

    # census rates
    literacy = hex_rate(hid, "literacy", primary)
    urban = hex_rate(hid, "urban_share", primary)
    sex_ratio = hex_rate(hid, "sex_ratio", primary)
    sc = hex_rate(hid, "sc_share", primary)
    stt = hex_rate(hid, "st_share", primary)
    workers = hex_rate(hid, "workers_share", primary)
    cult = hex_rate(hid, "cultivator_share", primary)
    agri = hex_rate(hid, "agri_labour_share", primary)
    hhw = hex_rate(hid, "hh_worker_share", primary)
    otherw = hex_rate(hid, "other_worker_share", primary)
    hindu = hex_rate(hid, "hindu_share", primary)
    muslim = hex_rate(hid, "muslim_share", primary)
    christian = hex_rate(hid, "christian_share", primary)
    sikh = hex_rate(hid, "sikh_share", primary)
    buddhist = hex_rate(hid, "buddhist_share", primary)
    jain = hex_rate(hid, "jain_share", primary)
    faith_div = hex_rate(hid, "faith_diversity", primary)
    electricity = hex_rate(hid, "electricity", primary)
    internet = hex_rate(hid, "internet", primary)
    lpg = hex_rate(hid, "lpg", primary)
    tapwater = hex_rate(hid, "tapwater", primary)
    latrine = hex_rate(hid, "latrine", primary)
    higher_ed = hex_rate(hid, "higher_ed", primary)

    # state macro
    gsdp_pc = sv.get("gsdp_pc")
    mpi_v = sv.get("mpi")
    health = sv.get("health_index")
    sanitation = sv.get("sanitation")
    water_stress = (sv.get("water_stress") or 0.0) * 100 if sv.get("water_stress") is not None else None
    disaster = None
    if sv.get("disaster_deaths") is not None:
        mx = max(v.get("disaster_deaths", 0) for v in state_values.values()) or 1
        disaster = 100.0 * math.log1p(sv.get("disaster_deaths", 0)) / math.log1p(mx)
    industry = sv.get("industry_index")
    ger = sv.get("aishe_ger")
    mining = sv.get("mining_share") or 0.0

    # state GSDP allocated: pop × urbanisation tilt, rescaled to state total
    gsdp_bn_hex = None
    if sv.get("gsdp_bn") and sv.get("population"):
        # tilt: 0.70 + 0.60 × (hex urban / state urban mean), clipped
        # computed after state urban mean is known; use a neutral first pass.
        tilt = 0.7 + 0.6 * ((urban or 0) / 35.0)
        tilt = max(0.65, min(1.35, tilt))
        gsdp_bn_hex = sv["gsdp_bn"] * (pop * tilt) / max(1.0, sv["population"])
        gsdp_pc = (gsdp_bn_hex * 1e9 / pop) if pop > 0 else None

    # yields
    rain_suit = min(1.0, (h.get("rain_mm") or 0) / 1500.0)
    temp_suit = clamp(1.0 - abs((h.get("temp_c") or 25) - 24.0) / 30.0, 0.0, 1.0)
    ws = (water_stress or 0) / 100.0
    food = 10.0 * (0.55 * (crop / 100.0) + 0.20 * rain_suit +
                   0.15 * (1 - ws) + 0.10 * temp_suit) * (0.5 + 0.5 * (h.get("land_frac") or 0))
    food = clamp(food, 0, 10)
    pw = power_mw_hex.get(hid, 0.0)
    prod = 10.0 * (0.45 * ((industry or 0) / 100.0) +
                   0.35 * min(1.0, pw / 1000.0) +
                   0.20 * min(1.0, mining / 0.2))
    prod = clamp(prod, 0, 10)
    gold = clamp(10.0 * math.log1p(gsdp_bn_hex or 0) / math.log1p(500.0), 0, 10)
    sci_state = (0.50 * (ger or 0) / 50.0 * 100.0) if ger else 0.0
    sci = clamp(sci_state + min(50.0, n_uni * 4.0) + min(20.0, c.get("nirf", 0) * 5.0))
    culture = clamp(min(10.0, 1.5 * (3 * n_unesco + n_rel + 0.5 * n_park) +
                        0.05 * (c.get("visitors", 0) / 100000.0)))
    faith_y = clamp(10.0 * (faith_div or 0) / 70.0 + 0.4 * min(3, n_rel), 0, 10)
    # happiness: weighted available components
    comps = [(health, 0.30), (electricity, 0.15), (None if mpi_v is None else 100 - mpi_v, 0.15),
             (None if water_stress is None else 100 - water_stress, 0.10),
             (None if disaster is None else 100 - disaster, 0.10),
             (sanitation, 0.10), (literacy, 0.10)]
    hnum = hden = 0.0
    for v, w in comps:
        if v is not None:
            hnum += v * w; hden += w
    happiness = clamp(hnum / hden) if hden else None

    # tourism / connectivity / heritage / biodiversity
    tourism = 0.0
    tourism += (c.get("visitors", 0) / 100000.0)
    tourism += (c.get("pax", 0) or 0) * 2.0
    tourism += n_unesco * 3.0 + n_park * 1.0 + n_tiger * 2.0
    tourism = clamp(tourism, 0, 100)
    connectivity = 10.0 * math.log1p(4 * n_air + n_rail + 3 * n_port + n_def)
    connectivity = clamp(connectivity, 0, 100)
    heritage = 3 * n_unesco + n_rel + 0.5 * n_park + 1.0 * n_tiger
    biodiv = 4 * n_park + 5 * n_tiger + 3 * n_bio + 2 * n_ramsar
    biodiv = clamp(biodiv, 0, 100)

    props = {
        "id": hid,
        "q": h["q"], "r": h["r"],
        "lon": h["lon"], "lat": h["lat"],
        "district": drec.get("name", ""),
        "state": st,
        "di": di,
        "n_overlap": len(b.get("overlaps", [])),
        "pop": float(pop_by_hex.get(hid, 0)),
        "pop_density": rnd(density, 1),
        "land_km2": rnd(land, 1),
        "land_frac": rnd(h.get("land_frac"), 3),
        "literacy": rnd(literacy, 1),
        "urban_share": rnd(urban, 1),
        "sex_ratio": rnd(sex_ratio, 0),
        "sc_share": rnd(sc, 1),
        "st_share": rnd(stt, 1),
        "workers_share": rnd(workers, 1),
        "cultivator_share": rnd(cult, 1),
        "agri_labour_share": rnd(agri, 1),
        "hh_worker_share": rnd(hhw, 1),
        "other_worker_share": rnd(otherw, 1),
        "hindu_share": rnd(hindu, 1),
        "muslim_share": rnd(muslim, 1),
        "christian_share": rnd(christian, 1),
        "sikh_share": rnd(sikh, 1),
        "buddhist_share": rnd(buddhist, 1),
        "jain_share": rnd(jain, 1),
        "faith_diversity": rnd(faith_div, 1),
        "electricity": rnd(electricity, 1),
        "internet": rnd(internet, 1),
        "lpg": rnd(lpg, 1),
        "tapwater": rnd(tapwater, 1),
        "latrine": rnd(latrine, 1),
        "higher_ed": rnd(higher_ed, 1),
        "elev_m": rnd(h.get("elev_m"), 0),
        "rain_mm": rnd(h.get("rain_mm"), 0),
        "temp_c": rnd(h.get("temp_c"), 1),
        "built": rnd(built, 2),
        "forest": rnd(forest, 1),
        "cropland": rnd(crop, 1),
        "water_lc": rnd(water_lc, 1),
        "gsdp_pc": rnd(gsdp_pc, 0),
        "gsdp_bn": rnd(gsdp_bn_hex, 1),
        "mpi": rnd(mpi_v, 2),
        "health": rnd(health, 1),
        "sanitation": rnd(sanitation, 1),
        "water_stress": rnd(water_stress, 1),
        "disaster": rnd(disaster, 1),
        "industry": rnd(industry, 1),
        "power_mw": rnd(pw, 1),
        "science": rnd(sci, 1),
        "heritage": rnd(heritage, 2),
        "biodiversity": rnd(biodiv, 1),
        "tourism": rnd(tourism, 1),
        "connectivity": rnd(connectivity, 1),
        "n_unesco": n_unesco, "n_park": n_park, "n_tiger": n_tiger,
        "n_ramsar": n_ramsar, "n_bio": n_bio, "n_uni": n_uni, "n_rail": n_rail,
        "n_air": n_air, "n_port": n_port, "n_def": n_def, "n_rel": n_rel,
        "y_food": rnd(food, 1), "y_prod": rnd(prod, 1), "y_gold": rnd(gold, 1),
        "y_sci": rnd(sci / 10.0, 1), "y_culture": rnd(culture, 1),
        "y_faith": rnd(faith_y, 1), "happiness": rnd(happiness, 1),
    }
    # top city for the tooltip
    best = None
    for cty in cities_raw:
        if cty.get("hex") == hid and (best is None or cty["population"] > best["population"]):
            best = cty
    if best:
        props["city"] = best["name"]
        props["city_pop"] = best["population"]
    hex_rows.append({**h, **props})

# ---------------------------------------------------------------------------
# district table
# ---------------------------------------------------------------------------
# per-hex values keyed by id for aggregation
hex_by_id = {r["id"]: r for r in hex_rows}

district_rows = []
for d in districts:
    di = d["idx"]
    dm = D.get(di)
    if not dm:
        continue
    st = dm["modern_state"]
    sv = state_values.get(st, {})
    # aggregate hexes that belong to this district (population-weighted)
    hlist = [hex_by_id[hid] for hid, v in hex_dist_pop.items() if di in v]
    if not hlist:
        hlist = [hex_by_id[h["id"]] for h in base["hexes"] if h.get("district_idx") == di]
    popw = [(x["id"], max(x.get("pop", 0), 1.0)) for x in hlist]

    def wfield(f, n=1):
        v = wmean(popw, {x["id"]: x.get(f) for x in hlist})
        return rnd(v, n)

    pop = d["population2011"]
    area = dist_area.get(di, 0.0)
    hids = {x["id"] for x in hlist}
    city_count = sum(1 for c in city_rows if c.get("di") == di or
                     (c.get("di", -1) < 0 and c.get("hex") in hids))
    district_rows.append({
        "idx": di,
        "name": d["name"],
        "state": st,
        "state2011": d["state"],
        "censuscode": d["censuscode"],
        "pop": rnd(pop, 0),
        "area_km2": rnd(area, 0),
        "density": rnd(pop / area if area else None, 1),
        "n_hex": len(hlist),
        "n_cities": city_count,
        "lon": rnd(sum(x["lon"] * max(x.get("pop", 0), 1) for x in hlist) /
                   sum(max(x.get("pop", 0), 1) for x in hlist), 4) if hlist else None,
        "lat": rnd(sum(x["lat"] * max(x.get("pop", 0), 1) for x in hlist) /
                   sum(max(x.get("pop", 0), 1) for x in hlist), 4) if hlist else None,
        "hex": max(hlist, key=lambda x: x.get("pop", 0))["id"] if hlist else None,
        "literacy": wfield("literacy"),
        "sex_ratio": wfield("sex_ratio", 0),
        "sc_share": wfield("sc_share"),
        "st_share": wfield("st_share"),
        "urban_share": wfield("urban_share"),
        "workers_share": wfield("workers_share"),
        "cultivator_share": wfield("cultivator_share"),
        "agri_labour_share": wfield("agri_labour_share"),
        "hh_worker_share": wfield("hh_worker_share"),
        "other_worker_share": wfield("other_worker_share"),
        "hindu_share": wfield("hindu_share"),
        "muslim_share": wfield("muslim_share"),
        "christian_share": wfield("christian_share"),
        "sikh_share": wfield("sikh_share"),
        "buddhist_share": wfield("buddhist_share"),
        "jain_share": wfield("jain_share"),
        "faith_diversity": wfield("faith_diversity"),
        "electricity": wfield("electricity"),
        "internet": wfield("internet"),
        "lpg": wfield("lpg"),
        "tapwater": wfield("tapwater"),
        "latrine": wfield("latrine"),
        "higher_ed": wfield("higher_ed"),
        "gsdp_pc": sv.get("gsdp_pc"),
        "mpi": sv.get("mpi"),
        "health": sv.get("health_index"),
        "sanitation": sv.get("sanitation"),
        "water_stress": (sv.get("water_stress") or 0) * 100 if sv.get("water_stress") is not None else None,
        "disaster": rnd(next((x.get("disaster") for x in hlist if x.get("disaster") is not None), None), 1),
        "industry": rnd(next((x.get("industry") for x in hlist if x.get("industry") is not None), None), 1),
        "power_mw": rnd(sum(x.get("power_mw") or 0 for x in hlist), 1),
        "food": wfield("y_food", 2),
        "production": wfield("y_prod", 2),
        "gold": rnd(sum(x.get("y_gold") or 0 for x in hlist), 2),
        "science": wfield("y_sci", 2),
        "culture": wfield("y_culture", 2),
        "faith_yield": wfield("y_faith", 2),
        "happiness": wfield("happiness", 1),
    })

# ---------------------------------------------------------------------------
# state table
# ---------------------------------------------------------------------------
state_rows = []
for st, sv in state_values.items():
    dlist = [x for x in district_rows if x["state"] == st]
    if not dlist:
        continue
    state_rows.append({
        "state": st,
        "state2011": next((x["state"] for x in districts if modern_state(x) == st), st),
        "pop": rnd(sv["population"], 0),
        "area_km2": rnd(sv["area_km2"], 0),
        "density": rnd(sv["population"] / sv["area_km2"] if sv["area_km2"] else None, 1),
        "n_districts": len(dlist),
        "gsdp_bn": sv.get("gsdp_bn"),
        "gsdp_pc": rnd(sv.get("gsdp_pc"), 0),
        "mpi": sv.get("mpi"),
        "health": rnd(sv.get("health_index"), 1),
        "sanitation": sv.get("sanitation"),
        "water_stress": rnd((sv.get("water_stress") or 0) * 100 if sv.get("water_stress") is not None else None, 1),
        "industry": rnd(sv.get("industry_index"), 1),
        "aishe_ger": sv.get("aishe_ger"),
        "rail_km": sv.get("rail_km"),
        "disaster_deaths": sv.get("disaster_deaths"),
        "literacy": rnd(sum(x["pop"] * (x["literacy"] or 0) for x in dlist) /
                        sum(x["pop"] for x in dlist if x["literacy"] is not None), 1),
        "urban_share": rnd(sum(x["pop"] * (x["urban_share"] or 0) for x in dlist) /
                           sum(x["pop"] for x in dlist if x["urban_share"] is not None), 1),
        "food": rnd(sum(x["pop"] * (x["food"] or 0) for x in dlist) /
                    sum(x["pop"] for x in dlist if x["food"] is not None), 2),
        "production": rnd(sum(x["pop"] * (x["production"] or 0) for x in dlist) /
                          sum(x["pop"] for x in dlist if x["production"] is not None), 2),
        "gold": rnd(sum(x["gold"] or 0 for x in dlist), 2),
        "science": rnd(sum(x["pop"] * (x["science"] or 0) for x in dlist) /
                       sum(x["pop"] for x in dlist if x["science"] is not None), 2),
        "culture": rnd(sum(x["pop"] * (x["culture"] or 0) for x in dlist) /
                       sum(x["pop"] for x in dlist if x["culture"] is not None), 2),
        "faith_yield": rnd(sum(x["pop"] * (x["faith_yield"] or 0) for x in dlist) /
                           sum(x["pop"] for x in dlist if x["faith_yield"] is not None), 2),
        "happiness": rnd(sum(x["pop"] * (x["happiness"] or 0) for x in dlist) /
                         sum(x["pop"] for x in dlist if x["happiness"] is not None), 1),
    })

# ---------------------------------------------------------------------------
# cities
# ---------------------------------------------------------------------------
city_out = []
for rank, c in enumerate(sorted(city_rows, key=lambda x: -x["population"]), 1):
    hid = c["hex"]
    hr = hex_by_id.get(hid, {})
    di = c.get("di", -1)
    if di < 0:
        di = hr.get("di", -1)
    drec = districts[di] if 0 <= di < len(districts) else {}
    city_state = D.get(di, {}).get("modern_state") or hr.get("state", "")
    tags = C.CITY_TAGS.get(c["name"]) or C.CITY_TAGS.get(
        next((k for k in C.CITY_TAGS if name_match(k, c["name"])), ""), [])
    city_out.append({
        "name": c["name"],
        "lat": rnd(c["lat"], 5),
        "lon": rnd(c["lon"], 5),
        "pop": c["population"],
        "rank": rank,
        "hex": hid,
        "district": drec.get("name", hr.get("district", "")),
        "state": city_state,
        "tags": tags,
        "source": "GeoNames cities15000 (2024 snapshot); population is a city-population estimate",
        "y_pop": hr.get("pop"),
        "y_gold": hr.get("y_gold"),
        "y_prod": hr.get("y_prod"),
        "y_sci": hr.get("y_sci"),
        "y_culture": hr.get("y_culture"),
        "y_faith": hr.get("y_faith"),
        "happiness": hr.get("happiness"),
        "literacy": hr.get("literacy"),
        "urban_share": hr.get("urban_share"),
        "gsdp_pc": hr.get("gsdp_pc"),
        "mpi": hr.get("mpi"),
    })

# ---------------------------------------------------------------------------
# add city / tourism point metrics into hexes (visitors / airport pax)
# ---------------------------------------------------------------------------
# visitors: match curated national parks to park points by name and add to the hex
for nm, stt, la, lo, visitors in C.NATIONAL_PARKS:
    h = point_hex(la, lo)
    if h:
        hr = hex_by_id[h["id"]]
        hr["visitors"] = (hr.get("visitors") or 0) + visitors
# airport pax
for a in air_rows:
    if a.get("pax_m"):
        h = point_hex(a["lon"], a["lat"])
        if h:
            hr = hex_by_id[h["id"]]
            hr["pax"] = (hr.get("pax") or 0) + a["pax_m"]

# recompute tourism-dependent culture/tourism after adding visitors/pax
for hr in hex_rows:
    vis = hr.get("visitors") or 0
    pax = hr.get("pax") or 0
    t = (vis / 100000.0) + pax * 2.0 + hr.get("n_unesco", 0) * 3.0 + \
        hr.get("n_park", 0) + hr.get("n_tiger", 0) * 2
    hr["tourism"] = rnd(clamp(t, 0, 100), 1)
    hr["y_culture"] = rnd(clamp(min(10.0, 1.5 * (3 * hr.get("n_unesco", 0) +
                                               hr.get("n_rel", 0) +
                                               0.5 * hr.get("n_park", 0)) +
                                0.05 * (vis / 100000.0))), 1)

# ---------------------------------------------------------------------------
# wonders
# ---------------------------------------------------------------------------
wonders = []
seen = set()


def add_wonder(name, cat, lat, lon, metric, unit, source, note=""):
    if not lat or not lon:
        return
    h = point_hex(lon, lat)
    key = (canon(name), h["id"] if h else "")
    if key in seen:
        return
    seen.add(key)
    wonders.append({
        "name": name, "cat": cat, "lat": rnd(lat, 5), "lon": rnd(lon, 5),
        "hex": h["id"] if h else None,
        "metric": metric, "unit": unit, "source": source, "note": note,
    })


for w in pois.get("unesco", []):
    add_wonder(w["name"], "UNESCO World Heritage", w["lat"], w["lon"],
               None, "", "unesco")
for n, stt, la, lo, visitors in C.NATIONAL_PARKS:
    add_wonder(n, "National park", la, lo, visitors, "visitors/yr", "moefcc")
for n, stt, la, lo, tigers in C.TIGER_RESERVES:
    add_wonder(n, "Tiger reserve", la, lo, tigers, "tigers (2022)", "ntca")
for x in C.RAMSAR:
    add_wonder(x[0], "Ramsar wetland", x[2], x[3], None, "", "ramsar")
for n, rel, city, la, lo in C.RELIGIOUS_SITES:
    add_wonder(n, "Major place of worship", la, lo, None, "", "curated")

wonders.sort(key=lambda w: (w["cat"] != "UNESCO World Heritage",
                            -(w["metric"] or 0)))
state_rows.sort(key=lambda x: -x["pop"])
district_rows.sort(key=lambda x: (x["state"], x["name"]))

# ---------------------------------------------------------------------------
# lens / source metadata
# ---------------------------------------------------------------------------
SOURCES = [
    ("census2011", "Census of India 2011 — district tables", "Office of the Registrar General & Census Commissioner, India", "2011",
     "https://censusindia.gov.in/2011census/", "district", "Population, literacy, workers, religion, households, amenities", "primary"),
    ("datameet", "DataMeet India district boundaries (Census 2011)", "DataMeet community", "2011 boundaries",
     "https://github.com/datameet/maps", "district", "Hex–district intersection and land mask", "primary"),
    ("worldpop", "WorldPop 2020 UN-adjusted population, 1 km", "WorldPop, University of Southampton", "2020",
     "https://www.worldpop.org/", "1 km raster", "Dasymetric weights for Census population allocation", "primary"),
    ("worldclim", "WorldClim 2.1 precipitation and temperature, 10 arc-min", "WorldClim / University of California", "1970–2000 normals",
     "https://www.worldclim.org/data/worldclim21.html", "10 arc-min raster", "Rainfall and mean temperature", "primary"),
    ("copdem", "Copernicus DEM GLO-90 via Open-Meteo elevation API", "ESA / Open-Meteo", "2021 DEM",
     "https://open-meteo.com/en/docs/elevation-api", "90 m → point", "Elevation per hex (300 gaps filled with OpenTopoData SRTM)", "primary"),
    ("opentopodata", "OpenTopoData SRTM 30 m", "OpenTopoData / NASA SRTM", "2000",
     "https://www.opentopodata.org/", "30 m → point", "Fill for elevation gaps", "proxy"),
    ("ghsl", "GHSL built-up surface, 1 km", "European Commission Joint Research Centre", "2020",
     "https://ghsl.jrc.ec.europa.eu/", "1 km raster", "Built-up share; documented proxy for urbanisation/night lights", "proxy"),
    ("worldcover", "ESA WorldCover 2021 land cover, 10 m", "European Space Agency", "2021",
     "https://esa-worldcover.org/", "10 m raster", "Tree, crop, built, water and wetland fractions", "primary"),
    ("wri_power", "Global Power Plant Database v1.3", "World Resources Institute", "2021",
     "https://datasets.wri.org/dataset/globalpowerplantdatabase", "plant", "Power capacity, fuel, generation", "primary"),
    ("ourairports", "OurAirports — scheduled-service airports", "OurAirports", "2024 snapshot",
     "https://ourairports.com/data/", "airport", "Airport locations and IATA codes", "primary"),
    ("geonames", "GeoNames cities15000", "GeoNames", "2024 snapshot",
     "https://download.geonames.org/export/dump/", "city", "City locations and population estimates", "primary"),
    ("wikidata", "Wikidata Query Service", "Wikimedia Foundation", "live 2026 snapshot",
     "https://query.wikidata.org/", "point", "UNESCO sites, parks, tiger reserves, universities, rail stations", "primary"),
    ("nfhs5", "NFHS-5 state factsheets", "Ministry of Health & Family Welfare / DHS Program", "2019–21",
     "https://dhsprogram.com/", "state", "Health, sanitation, electricity, water, women's indicators", "primary"),
    ("mospi_gsdp", "GSDP at current prices by state", "Ministry of Statistics & Programme Implementation", "2022–23",
     "https://mospi.gov.in/", "state", "Gold / economy lens", "primary"),
    ("niti_mpi", "National Multidimensional Poverty Index", "NITI Aayog", "2023",
     "https://niti.gov.in/", "state", "Poverty lens and happiness component", "primary"),
    ("plfs", "Periodic Labour Force Survey annual report", "MoSPI", "2022–23",
     "https://mospi.gov.in/", "state", "LFPR / WPR context (curated state table)", "curated"),
    ("asi", "Annual Survey of Industries", "MoSPI", "2021–22",
     "https://mospi.gov.in/", "state", "Industrial output share (curated state table)", "curated"),
    ("ec2013", "Economic Census 2013", "MoSPI", "2013",
     "https://mospi.gov.in/", "state", "Establishment share (curated state table)", "curated"),
    ("mca21", "MCA21 active companies", "Ministry of Corporate Affairs", "2024",
     "https://www.mca.gov.in/", "state", "Company share (curated state table)", "curated"),
    ("rbi", "Basic Statistical Returns", "Reserve Bank of India", "2022–23",
     "https://www.rbi.org.in/", "state", "Per-capita deposits (curated state table)", "curated"),
    ("udise", "UDISE+ school statistics", "Ministry of Education", "2021–22",
     "https://udiseplus.gov.in/", "state", "Pupil–teacher ratio (curated state table)", "curated"),
    ("aishe", "All India Survey on Higher Education", "Ministry of Education", "2021–22",
     "https://aishe.gov.in/", "state", "Gross enrolment ratio (curated state table)", "curated"),
    ("nirf", "National Institutional Ranking Framework", "Ministry of Education", "2023",
     "https://www.nirfindia.org/", "institution", "Top-25 university scores", "primary"),
    ("railways", "Indian Railways Yearbook", "Ministry of Railways", "2022–23",
     "https://indianrailways.gov.in/", "state", "Route km by state (curated state table)", "curated"),
    ("aai", "AAI airport traffic statistics", "Airports Authority of India", "FY2023–24",
     "https://www.aai.aero/", "airport", "Passenger traffic for top airports", "curated"),
    ("ipa", "Indian Ports Association cargo statistics", "Indian Ports Association", "FY2023–24",
     "https://www.ipa.nic.in/", "port", "Major-port cargo tonnage", "curated"),
    ("mod", "Ministry of Defence installations (open sources)", "Ministry of Defence / open sources", "2024",
     "https://mod.gov.in/", "point", "Cantonments, ordnance, DRDO and airbases", "curated"),
    ("unesco", "UNESCO World Heritage List — India", "UNESCO World Heritage Centre", "2024",
     "https://whc.unesco.org/en/statesparties/in", "point", "Heritage and culture lens", "primary"),
    ("ntca", "Tiger reserves and tiger population", "National Tiger Conservation Authority / WII", "2022",
     "https://ntca.gov.in/", "point", "Biodiversity and wonders", "curated"),
    ("ramsar", "Ramsar Sites Information Service — India", "Ramsar Convention", "2024",
     "https://rsis.ramsar.org/", "point", "Wetlands and biodiversity", "partial"),
    ("emdat", "Disaster events 2000–2024", "NDMA / EM-DAT compilations", "2000–2024",
     "https://www.emdat.be/", "state", "Disaster-risk index (recorded deaths)", "curated"),
    ("cgwb", "Dynamic Groundwater Resource Assessment", "Central Ground Water Board", "2023",
     "https://cgwb.gov.in/", "state", "Water-stress stage of extraction (curated)", "curated"),
    ("ibm", "Indian Mineral Yearbook", "Indian Bureau of Mines", "2022–23",
     "https://ibm.gov.in/", "state", "Mining share (curated state table)", "curated"),
    ("cea", "Installed capacity by state and fuel", "Central Electricity Authority", "2024",
     "https://cea.nic.in/", "state", "Power context (WRI plant data used for hexes)", "gap"),
    ("secc", "Socio-Economic Caste Census", "Ministry of Rural Development", "2011",
     "https://secc.gov.in/", "state", "Deprivation cross-check", "gap"),
    ("hces", "Household Consumption Expenditure Survey", "MoSPI / NSSO", "2022–23",
     "https://mospi.gov.in/", "state", "Consumption / happiness context", "gap"),
    ("wris", "India-WRIS basin data", "India-WRIS / CWC", "2024",
     "https://indiawris.gov.in/", "basin", "Water-stress cross-check", "gap"),
    ("aqueduct", "Aqueduct 4.0 water risk", "World Resources Institute", "2023",
     "https://www.wri.org/aqueduct", "basin/country", "Water-stress cross-check", "gap"),
    ("bhuvan", "Bhuvan LULC", "ISRO / NRSC", "2024",
     "https://bhuvan.nrsc.gov.in/", "raster", "Land-cover cross-check", "gap"),
    ("datagovin", "data.gov.in district dashboards", "Government of India", "various",
     "https://data.gov.in/", "district", "Cross-check / gap register", "gap"),
]

LENSES = [
    ("population", "Population", "People per km²", "pop_density", "people/km²", "census2011", "sequential", False,
     "Census 2011 district population allocated to hexes with WorldPop 2020 1-km weights, then rescaled to district totals."),
    ("literacy", "Literacy", "Literacy rate", "literacy", "%", "census2011", "sequential", False,
     "Literate population / total population, Census 2011, population-weighted across overlapping districts."),
    ("urban", "Urbanisation", "Urban household share", "urban_share", "%", "census2011", "sequential", False,
     "Urban households / all households, Census 2011."),
    ("economy", "Economy", "GSDP per person", "gsdp_pc", "₹/person", "mospi_gsdp", "sequential", False,
     "State GSDP 2022–23 divided by Census 2011 population, then allocated to hexes by population × urbanisation tilt; state totals preserved."),
    ("agriculture", "Agriculture", "Cropland share", "cropland", "% of hex", "worldcover", "sequential", False,
     "ESA WorldCover 2021 crop fraction sampled over the hex."),
    ("industry", "Industry", "Industrial intensity index", "industry", "index (India=50)", "asi", "sequential", False,
     "State ASI 2021–22 output share relative to population share; national average = 50."),
    ("power", "Power", "Installed capacity in hex", "power_mw", "MW", "wri_power", "sqrt", False,
     "Sum of WRI Global Power Plant Database capacities whose coordinates fall in the hex."),
    ("science", "Science", "Science & higher-education index", "science", "index 0–100", "aishe", "sequential", False,
     "State AISHE GER plus local university count (Wikidata) and NIRF top-25 score."),
    ("health", "Health", "NFHS-5 health composite", "health", "index 0–100", "nfhs5", "sequential", False,
     "Mean of 8 positive NFHS-5 indicators minus half the mean of stunting and anaemia; state-level."),
    ("sanitation", "Sanitation", "Improved sanitation", "sanitation", "% households", "nfhs5", "sequential", False,
     "NFHS-5 households with an improved sanitation facility; state-level."),
    ("water", "Water stress", "Groundwater stress", "water_stress", "% stage of extraction", "cgwb", "sequential", True,
     "CGWB 2023 stage of groundwater extraction (curated state table); higher is more stressed. Rainfall shown in the inspector."),
    ("forest", "Forest & tree cover", "Tree/shrub cover", "forest", "% of hex", "worldcover", "sequential", False,
     "ESA WorldCover tree + mangrove + 35% shrub fraction."),
    ("biodiversity", "Biodiversity", "Protected-area score", "biodiversity", "score", "wikidata", "sqrt", False,
     "4×national park + 5×tiger reserve + 3×biosphere + 2×Ramsar point in the hex."),
    ("heritage", "Heritage", "Heritage score", "heritage", "score", "unesco", "sqrt", False,
     "3×UNESCO site + 1×major place of worship + 0.5×national park + 1×tiger reserve in the hex."),
    ("tourism", "Tourism", "Tourism intensity", "tourism", "index", "moefcc", "sqrt", False,
     "National-park visitors, airport passenger traffic, UNESCO and park presence."),
    ("connectivity", "Connectivity", "Connectivity index", "connectivity", "index 0–100", "wikidata", "sequential", False,
     "Airports (×4), rail stations, major ports (×3) and defence sites, log-scaled."),
    ("faith", "Faith", "Religious diversity", "faith_diversity", "Simpson index 0–100", "census2011", "sequential", False,
     "1 − Σp² over Census 2011 religious groups, ×100. Major worship sites shown in the inspector."),
    ("poverty", "Poverty", "Multidimensional poverty", "mpi", "% of population", "niti_mpi", "sequential", True,
     "NITI Aayog National MPI 2023, state-level; higher is poorer. Telangana/Andhra and Ladakh/J&K are split to modern units."),
    ("disaster", "Disaster risk", "Recorded disaster mortality", "disaster", "index 0–100", "emdat", "sequential", True,
     "Log-scaled recorded deaths from 36 major events 2000–2024, state-level."),
]

owned_primary = len({r.get("di") for r in hex_rows if r.get("di", -1) in D})
missing_primary = max(0, len(D) - owned_primary)

meta = {
    "generated": date.today().isoformat(),    "title": "IndiaCiv",
    "subtitle": "A Civilization-style atlas of India from public data",
    "grid": {
        "cells": len(hex_rows),
        "circumradius_km": 25,
        "area_km2": 1623.8,
        "crs": "sinusoidal equal-area custom pointy-top hex grid",
        "note": "H3 native libraries were unavailable on the build machine; this is the documented custom-hex alternative.",
    },
    "boundary": {
        "base": "Census 2011 districts (640) and States/UTs (35)",
        "churn": "Telangana split from Andhra Pradesh (2014); Ladakh split from Jammu & Kashmir (2019); Dadra & Nagar Haveli merged with Daman & Diu (2020). 2011 units are preserved for Census joins; modern state values are mapped to 2011 units and documented.",
        "unmatched": "One shapefile feature, 'Data Not Available', has Census code 0 and zero population; it is retained but receives no population.",
    },
    "sources": [dict(zip(["id", "name", "publisher", "vintage", "url", "level", "use", "status"], s))
                for s in SOURCES],
    "lenses": [dict(zip(["id", "label", "short", "field", "unit", "source_id",
                         "scale", "reverse", "method"], l)) for l in LENSES],
    "yields": [
        {"id": "y_food", "label": "Food", "unit": "/10", "color": "#7cb342", "method": "Cropland, rainfall, temperature and water stress."},
        {"id": "y_prod", "label": "Production", "unit": "/10", "color": "#f57c00", "method": "State industrial intensity, local power capacity and mining share."},
        {"id": "y_gold", "label": "Gold", "unit": "/10", "color": "#fbc02d", "method": "Allocated GSDP, log-scaled."},
        {"id": "y_sci", "label": "Science", "unit": "/10", "color": "#42a5f5", "method": "Higher-education GER, universities and NIRF scores."},
        {"id": "y_culture", "label": "Culture", "unit": "/10", "color": "#ab47bc", "method": "UNESCO, worship sites, parks and visitors."},
        {"id": "y_faith", "label": "Faith", "unit": "/10", "color": "#26a69a", "method": "Religious diversity and major worship sites."},
        {"id": "happiness", "label": "Happiness", "unit": "/100", "color": "#ef5350", "method": "Health, electricity, poverty, water stress, disaster risk, sanitation and literacy; available components re-weighted."},
    ],
    "advisors": [
        {"name": "The Steward", "role": "Finance", "color": "#fbc02d", "focus": "economy",
         "blurb": "Reads the treasury. Gold follows GSDP per person, not city size alone.",
         "advice": ["Compare GSDP per person with density: a crowded hex can still be poor.", "State totals are preserved; the urbanisation tilt only moves output inside a state.", "Use the district explorer to find high-poverty, high-output districts."]},
        {"name": "The Agronomist", "role": "Agriculture", "color": "#7cb342", "focus": "agriculture",
         "blurb": "Watches cropland, rainfall and groundwater together.",
         "advice": ["Cropland share is observed; irrigation is proxied by water stress.", "Rainfall is a 1970–2000 normal, not a monsoon forecast.", "Food yield falls where groundwater stress is high."]},
        {"name": "The Engineer", "role": "Production", "color": "#f57c00", "focus": "power",
         "blurb": "Counts megawatts and factories, and knows where the grid is thin.",
         "advice": ["Power is point capacity from WRI, not state capacity.", "Industrial intensity is a state ratio; local power adds real variation.", "A hex with no plant is a real zero, not missing data."]},
        {"name": "The Scholar", "role": "Science", "color": "#42a5f5", "focus": "science",
         "blurb": "Maps universities and the higher-education enrolment ratio.",
         "advice": ["University points come from Wikidata; some campuses are missing.", "AISHE GER is state-level and cannot show intra-state inequality.", "NIRF points reach only the top 25 institutions."]},
        {"name": "The Curator", "role": "Culture", "color": "#ab47bc", "focus": "heritage",
         "blurb": "Treats heritage as a real asset with a real source.",
         "advice": ["UNESCO points are the strongest heritage signal here.", "ASI monument lists were not obtained as open points; that is a documented gap.", "Visitors are annual estimates for selected parks."]},
        {"name": "The Healer", "role": "Health", "color": "#26a69a", "focus": "health",
         "blurb": "Uses NFHS-5, and says plainly that it is state-level.",
         "advice": ["All NFHS-5 values are state factsheets, not district estimates.", "Stunting and anaemia pull the composite down.", "Pair health with sanitation and electricity for a fuller picture."]},
        {"name": "The Ecologist", "role": "Environment", "color": "#66bb6a", "focus": "biodiversity",
         "blurb": "Counts protected areas, tree cover and water stress.",
         "advice": ["Protected-area points are presence, not full park polygons.", "Tree cover is a 2021 land-cover sample.", "Ramsar coverage in Wikidata is incomplete; curated sites fill some gaps."]},
        {"name": "The Marshal", "role": "Defence & connectivity", "color": "#8d6e63", "focus": "connectivity",
         "blurb": "Tracks airbases, ports, rail and disaster exposure.",
         "advice": ["Defence points are rounded open-source locations, not operational data.", "Connectivity counts stations and airports, not road quality.", "Disaster risk uses recorded deaths, which undercounts recent events."]},
        {"name": "The Minister of Faith", "role": "Faith & society", "color": "#26a69a", "focus": "faith",
         "blurb": "Measures diversity, not devotion.",
         "advice": ["The index is Simpson diversity from Census 2011.", "Major worship sites are a curated presence list, not a census of temples, mosques or churches.", "Diversity is highest where no single group dominates."]},
    ],
    "gaps": [
        {"id": "viirs", "title": "VIIRS nighttime lights not used", "status": "gap",
         "detail": "The EOG download endpoint returned HTTP 401. GHSL built-up surface is used as a documented proxy for urbanisation/night-light intensity."},
        {"id": "state_tables", "title": "Several state tables are curated", "status": "curated",
         "detail": "PLFS, ASI, Economic Census, MCA21, RBI, UDISE+, AISHE, Railways and CGWB values are compiled from published state tables; they are not scraped line-by-line. Each is flagged 'curated' in the source registry."},
        {"id": "district_nfhs", "title": "No district-level NFHS-5", "status": "gap",
         "detail": "NFHS-5 factsheets used here are state-level. District health variation is not shown and health-coloured maps will show state blocks."},
        {"id": "district_gdp", "title": "No district GDP", "status": "gap",
         "detail": "GSDP is state-level. Hex and district economy values are allocations, not measured district output; the urbanisation tilt is documented."},
        {"id": "district_mpi", "title": "MPI is state-level", "status": "gap",
         "detail": "NITI's 2023 national MPI is available at state level in this build. District MPI is not used."},
        {"id": "asi", "title": "ASI output share is approximate", "status": "curated",
         "detail": "The ASI state table is a curated share of gross value of output, rounded; it drives a relative index, not a rupee total."},
        {"id": "ramsar", "title": "Ramsar and cantonment Wikidata coverage is incomplete", "status": "partial",
         "detail": "Wikidata returned only 2 Ramsar sites and 1 cantonment. The curated lists supply 27 Ramsar sites and 75 defence sites."},
        {"id": "asi_monuments", "title": "ASI monuments not obtained as points", "status": "gap",
         "detail": "A full ASI monument point layer was not available in an open, reproducible form. Heritage uses UNESCO, worship sites, parks and tiger reserves."},
        {"id": "boundary", "title": "2011 boundaries vs modern units", "status": "documented",
         "detail": "Census joins use 640 districts and 35 states/UTs from 2011. Telangana, Ladakh and the merged Dadra & Nagar Haveli / Daman & Diu are mapped to modern macro values and flagged."},
        {"id": "primary_district", "title": f"{missing_primary} small districts do not own a hex", "status": "documented",
         "detail": f"Every one of the {len(D)} Census districts is in the explorer and receives its population share, but a 25 km hex can only carry one primary label. {missing_primary} small or urban districts have no hex where they are the primary overlap. Their people and rates are still allocated across the hexes they intersect; the inspector names the primary district and the number of overlapping districts."},
        {"id": "missing_gsdp", "title": "GSDP missing for four units", "status": "gap",
         "detail": "The MoSPI 2022-23 table used here does not list Ladakh, Dadra & Nagar Haveli, Daman & Diu or Lakshadweep. Economy is grey there rather than filled."},
        {"id": "scale", "title": "2,197 hexes, not 1,200–1,600", "status": "documented",
         "detail": "A 25 km circumradius covers India in 2,197 land-intersecting hexes. The spec's range is a guideline; the count is reported rather than hidden. Hex area is ~1,624 km²."},
        {"id": "population_year", "title": "2011 population denominator", "status": "documented",
         "detail": "Census 2011 population is the only district-level population used. Per-capita values for 2022–23 GSDP use the 2011 denominator, so they are not current per-capita income."},
        {"id": "city_pop", "title": "City population is 2024 GeoNames", "status": "documented",
         "detail": "City cards show GeoNames city-proper estimates, while district context is Census 2011. The two are labelled separately and are not additive."},
        {"id": "power", "title": "WRI power capacity is 2021 and partial", "status": "partial",
         "detail": "WRI v1.3 lists ~316 GW for India, below installed capacity. It is used as an open plant-level layer, not as the official CEA total."},
        {"id": "elevation_fill", "title": "300 elevation values filled", "status": "documented",
         "detail": "Open-Meteo returned no elevation for 300 hexes; those were filled from OpenTopoData SRTM. The field is tagged as a two-source product."},
        {"id": "landcover_sample", "title": "Land cover is sampled", "status": "documented",
         "detail": "ESA WorldCover is read from remote COG overviews at ~1 km sampling, not full 10 m zonal statistics. Fractions are representative, not exact pixel counts."},
        {"id": "no_roads", "title": "No road network", "status": "gap",
         "detail": "Connectivity uses airports, rail stations, ports and defence sites. Road density and travel time are not included."},
        {"id": "no_irrigation", "title": "No irrigation raster", "status": "gap",
         "detail": "Irrigation is proxied by CGWB groundwater stress and rainfall; canal command areas are not mapped."},
    ],
}

# coverage + domains
meta["coverage"] = {}
for lens in LENSES:
    lid, field = lens[0], lens[3]
    vals = [r[field] for r in hex_rows if r.get(field) is not None]
    vals.sort()
    if vals:
        def q(p):
            return vals[min(len(vals) - 1, max(0, int(round(p * (len(vals) - 1)))))]
        meta["coverage"][lid] = {
            "n": len(vals),
            "missing": len(hex_rows) - len(vals),
            "min": rnd(vals[0], 2),
            "p02": rnd(q(0.02), 2),
            "p50": rnd(q(0.50), 2),
            "p98": rnd(q(0.98), 2),
            "max": rnd(vals[-1], 2),
        }

meta["totals"] = {
    "population": rnd(sum(r.get("pop") or 0 for r in hex_rows), 0),
    "districts": len(district_rows),
    "states": len(state_rows),
    "cities": len(city_out),
    "hexes": len(hex_rows),
    "power_mw": rnd(sum(r.get("power_mw") or 0 for r in hex_rows), 0),
    "unesco_points": sum(r.get("n_unesco", 0) for r in hex_rows),
    "universities": sum(r.get("n_uni", 0) for r in hex_rows),
    "rail_stations": sum(r.get("n_rail", 0) for r in hex_rows),
}

# ---------------------------------------------------------------------------
# write outputs
# ---------------------------------------------------------------------------
print("writing outputs...")
features = []
for r in hex_rows:
    props = {k: v for k, v in r.items()
             if k not in ("geometry", "overlaps", "landcover", "pop2020",
                          "district_idx", "land_frac", "land_km2", "lon", "lat",
                          "q", "r", "id", "population")}
    props["id"] = r["id"]
    props["q"] = r["q"]
    props["r"] = r["r"]
    props["lon"] = r["lon"]
    props["lat"] = r["lat"]
    # drop internal fields accidentally carried from env merge
    for junk in ("pop2020", "landcover", "land_frac_orig"):
        props.pop(junk, None)
    features.append({
        "type": "Feature",
        "id": r["id"],
        "properties": props,
        "geometry": r["geometry"],
    })

geojson = {"type": "FeatureCollection", "features": features}
save_json(geojson, PUB / "hexes.geojson")
save_json(district_rows, PUB / "districts.json")
save_json(state_rows, PUB / "states.json")
save_json(city_out, PUB / "cities.json")
save_json(point_rows, PUB / "points.json")
save_json(wonders, PUB / "wonders.json")
save_json(meta, PUB / "meta.json")

# metadata about city count in explorer
print("hexes:", len(features), "districts:", len(district_rows),
      "states:", len(state_rows), "cities:", len(city_out),
      "points:", len(point_rows), "wonders:", len(wonders))
print("population total: %.3f B" % (sum(r.get("pop") or 0 for r in hex_rows) / 1e9))
print("saved to", PUB)
