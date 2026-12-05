"""Fetch point features: power plants, airports, cities, and Wikidata POIs."""
from __future__ import annotations
import json, time, re, sys
import pandas as pd
import requests
from geom import RAW, PROC, save_json

S = requests.Session()
S.headers["User-Agent"] = "IndiaCiv/1.0 (open-data atlas; github.com/ajaybe-ops/indiaciv)"

# ---------------- power plants (WRI) ----------------
pp = pd.read_csv(RAW / "global_power_plant_database.csv", low_memory=False)
pp = pp[pp["country"] == "India"].copy()
plants = []
for _, r in pp.iterrows():
    if pd.isna(r.get("latitude")) or pd.isna(r.get("longitude")):
        continue
    plants.append({
        "name": str(r["name"]),
        "lat": float(r["latitude"]), "lon": float(r["longitude"]),
        "mw": float(r["capacity_mw"]) if pd.notna(r["capacity_mw"]) else None,
        "fuel": str(r.get("primary_fuel") or "Other"),
        "year": int(r["commissioning_year"]) if pd.notna(r.get("commissioning_year")) else None,
        "owner": str(r.get("owner") or "")[:120],
        "gen_gwh": float(r["estimated_generation_gwh_2017"]) if pd.notna(r.get("estimated_generation_gwh_2017")) else None,
        "source": "WRI Global Power Plant Database v1.3 (2021)",
    })
print("power plants", len(plants))
save_json(plants, PROC / "power_plants.json")

# ---------------- airports (OurAirports) ----------------
ap = pd.read_csv(RAW / "airports.csv", low_memory=False)
ap = ap[(ap["iso_country"] == "IN") & (ap["scheduled_service"] == "yes")].copy()
airports = []
for _, r in ap.iterrows():
    if pd.isna(r.get("latitude_deg")) or pd.isna(r.get("longitude_deg")):
        continue
    airports.append({
        "name": str(r["name"]), "city": str(r.get("municipality") or ""),
        "iata": str(r.get("iata_code") or ""), "type": str(r["type"]),
        "lat": float(r["latitude_deg"]), "lon": float(r["longitude_deg"]),
        "source": "OurAirports (2024 snapshot), scheduled service only",
    })
print("airports", len(airports))
save_json(airports, PROC / "airports.json")

# ---------------- cities (GeoNames cities15000) ----------------
cols = ["geonameid", "name", "asciiname", "alternatenames", "lat", "lon", "fclass",
        "fcode", "country", "cc2", "admin1", "admin2", "admin3", "admin4", "population",
        "elevation", "dem", "timezone", "moddate"]
geo = pd.read_csv(RAW / "cities15000.txt", sep="\t", names=cols, low_memory=False)
geo = geo[(geo["country"] == "IN") & (geo["population"] >= 20000)].copy()
geo = geo.sort_values("population", ascending=False)
cities = []
for _, r in geo.iterrows():
    cities.append({
        "name": str(r["name"]), "lat": float(r["lat"]), "lon": float(r["lon"]),
        "population": int(r["population"]), "admin1": str(r["admin1"] or ""),
        "fcode": str(r["fcode"] or ""), "geonameid": int(r["geonameid"]),
        "source": "GeoNames cities15000 (2024 snapshot); population estimate",
    })
print("cities", len(cities))
save_json(cities, PROC / "cities.json")

# ---------------- Wikidata POIs ----------------
def sparql(q, retries=3):
    for attempt in range(retries):
        try:
            r = S.get("https://query.wikidata.org/sparql",
                      params={"query": q, "format": "json"}, timeout=120)
            r.raise_for_status()
            out = []
            for b in r.json()["results"]["bindings"]:
                coord = b.get("coord", {}).get("value", "")
                m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", coord)
                if not m:
                    continue
                out.append({
                    "qid": b["item"]["value"].rsplit("/", 1)[-1],
                    "name": b.get("itemLabel", {}).get("value", ""),
                    "lon": float(m.group(1)), "lat": float(m.group(2)),
                    "desc": b.get("desc", {}).get("value", ""),
                })
            return out
        except Exception as e:
            print("sparql retry", e); time.sleep(5 + attempt * 5)
    return []

LABEL = 'SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }'
queries = {
    "unesco": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P1435 wd:Q9259; wdt:P17 wd:Q668; wdt:P625 ?coord.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 500''',
    "national_parks": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      VALUES ?cls {{ wd:Q46169 wd:Q14545628 }}
      ?item wdt:P31 ?cls; wdt:P17 wd:Q668; wdt:P625 ?coord.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 500''',
    "tiger_reserves": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P17 wd:Q668; wdt:P625 ?coord; rdfs:label ?lab.
      FILTER(LANG(?lab)="en" && CONTAINS(LCASE(?lab), "tiger reserve"))
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 200''',
    "ramsar": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31 wd:Q19683138; wdt:P17 wd:Q668; wdt:P625 ?coord.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 300''',
    "biosphere": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31 wd:Q158454; wdt:P17 wd:Q668; wdt:P625 ?coord.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 100''',
    "universities": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31/wdt:P279* wd:Q3918; wdt:P17 wd:Q668; wdt:P625 ?coord.
      ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 1500''',
    "rail_stations": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31 wd:Q55488; wdt:P17 wd:Q668; wdt:P625 ?coord.
      ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 3000''',
    "cantonments": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31 wd:Q2543279; wdt:P17 wd:Q668; wdt:P625 ?coord.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 200''',
    "ports": f'''SELECT ?item ?itemLabel ?coord ?desc WHERE {{
      ?item wdt:P31/wdt:P279* wd:Q44782; wdt:P17 wd:Q668; wdt:P625 ?coord.
      ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>.
      OPTIONAL {{ ?item schema:description ?desc. FILTER(LANG(?desc)="en") }}
      {LABEL} }} LIMIT 300''',
}
pois = {}
for key, q in queries.items():
    print("query", key, flush=True)
    rows = sparql(q)
    # dedupe by qid
    seen = {}
    for r in rows:
        seen[r["qid"]] = r
    pois[key] = list(seen.values())
    print("  ->", len(pois[key]), flush=True)
    time.sleep(1.0)
save_json(pois, PROC / "wikidata_pois.json")
print("done")
