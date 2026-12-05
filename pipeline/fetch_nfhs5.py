"""Fetch NFHS-5 (2019-21) state indicators from the DHS Program API."""
import requests, json, time
from geom import PROC, save_json

IND = {
    "institutional_birth": "RH_DELP_C_DHF",
    "stunting": "CN_NUTS_C_HA2",
    "measles_vaccine": "CH_VACC_C_MSL",
    "anaemia_women": "AN_ANEM_W_ANY",
    "improved_sanitation": "WS_TLET_H_IMP",
    "women_bank_account": "CO_MOBB_W_BNK",
    "women_literacy": "ED_LITR_W_LIT",
    "electricity": "HC_ELEC_H_ELC",
    "improved_water": "WS_SRCE_H_IMP",
    "anc4": "RH_ANCN_W_N4P",
}
S = requests.Session(); S.headers["User-Agent"] = "IndiaCiv/1.0"
out = {}
meta = {}
for key, ind in IND.items():
    url = ("https://api.dhsprogram.com/rest/dhs/data?surveyIds=IA2020DHS"
           f"&indicatorIds={ind}&breakdown=subnational&f=json&perpage=1000")
    for attempt in range(3):
        try:
            d = S.get(url, timeout=90).json(); break
        except Exception as e:
            print("retry", key, e); time.sleep(3)
    rows = [r for r in d.get("Data", []) if r.get("CharacteristicCategory") == "Region"]
    # prefer overall region rows
    best = {}
    for r in rows:
        lab = r["CharacteristicLabel"].lstrip(".").strip()
        if lab not in best or (r.get("IsPreferred") == 1 and best[lab].get("IsPreferred") != 1):
            best[lab] = r
    out[key] = {lab: r["Value"] for lab, r in best.items()}
    meta[key] = {"indicator": rows[0]["Indicator"] if rows else "", "unit": "%"}
    print(key, len(out[key]), meta[key]["indicator"], flush=True)
    time.sleep(0.4)

save_json({"data": out, "meta": meta,
           "source": "NFHS-5 (2019-21), DHS Program API, subnational region breakdown"},
          PROC / "nfhs5.json")
