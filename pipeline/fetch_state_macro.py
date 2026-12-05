import pandas as pd, requests, io, json, re
from geom import PROC, save_json
H = {"User-Agent": "IndiaCiv/1.0 (open data atlas)"}

def get_tables(page):
    h = requests.get("https://en.wikipedia.org/wiki/" + page, headers=H, timeout=90).text
    return pd.read_html(io.StringIO(h), flavor="html5lib")

# GSDP 2022-23 (₹ billion, current prices)
ts = get_tables("List_of_Indian_states_and_union_territories_by_GDP")
gsdp_t = None
for t in ts:
    cols = [str(c) for c in t.columns]
    if any("2022" in c and "23" in c for c in cols) and any("State" in c for c in cols):
        gsdp_t = t; break
print(gsdp_t.columns.tolist() if gsdp_t is not None else "NO GSDP")
gsdp = {}
if gsdp_t is not None:
    ycol = [c for c in gsdp_t.columns if "2022" in str(c) and "23" in str(c)][0]
    scol = [c for c in gsdp_t.columns if "State" in str(c)][0]
    for _, r in gsdp_t.iterrows():
        name = str(r[scol]).replace("*", "").strip()
        val = pd.to_numeric(str(r[ycol]).replace(",", ""), errors="coerce")
        if pd.notna(val):
            gsdp[name] = float(val)  # ₹ billion
print("gsdp states", len(gsdp), list(gsdp.items())[:3])

# MPI 2023 (NITI)
ts2 = get_tables("List_of_Indian_states_and_union_territories_by_poverty_rate")
mpi = {}
for t in ts2:
    flat = [" ".join(str(x) for x in c) if isinstance(c, tuple) else str(c) for c in t.columns]
    if any("Multidimensional" in c for c in flat):
        for _, r in t.iterrows():
            vals = list(r.values)
            name = None
            for v in vals[:3]:
                if isinstance(v, str) and v.strip() and not v.strip().isdigit():
                    name = v.strip(); break
            if not name: continue
            # last numeric column is MPI 2023
            nums = [pd.to_numeric(v, errors="coerce") for v in vals]
            nums = [n for n in nums if pd.notna(n)]
            if nums:
                mpi[name] = float(nums[-1])
        break
print("mpi states", len(mpi), list(mpi.items())[:5])

save_json({"gsdp_2022_23_bn_inr": gsdp, "mpi_2023_pct": mpi,
           "sources": {
               "gsdp": "MoSPI GSDP 2022-23 (current prices), via Wikipedia table",
               "mpi": "NITI Aayog National MPI 2023, via Wikipedia table"}},
          PROC / "state_macro.json")
