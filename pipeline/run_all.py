"""IndiaCiv one-command pipeline.

Examples
--------
Full rebuild from the public downloads in ``data/raw`` and a Pages build::

    python pipeline/run_all.py

Fast rebuild of the site data from existing intermediates, no network::

    python pipeline/run_all.py --reuse --offline

Only rebuild the JSON payloads in ``public/data``::

    python pipeline/run_all.py --dataset-only

The raw files are not committed. See ``data/README.md`` for the expected
paths and download links.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

RAW_REQUIRED = [
    "boundaries/2011_Dist.shp",
    "census/india-districts-census-2011.csv",
    "ind_ppp_2020_1km.tif",
    "worldclim/wc2.1_10m_prec_01.tif",
    "worldclim/wc2.1_10m_tavg_01.tif",
    "global_power_plant_database.csv",
    "airports.csv",
    "cities15000.txt",
]

PROC_REQUIRED = [
    "hexes_base.json",
    "hexes_env.json",
    "cities.json",
    "airports.json",
    "power_plants.json",
    "wikidata_pois.json",
    "nfhs5.json",
    "state_macro.json",
]


def fail(message: str) -> None:
    print("\nERROR: " + message, file=sys.stderr)
    raise SystemExit(1)


def check(paths: list[str], base: Path, label: str) -> None:
    missing = [p for p in paths if not (base / p).exists()]
    if missing:
        print(f"Missing {label}:", file=sys.stderr)
        for p in missing:
            print(f"  {base / p}", file=sys.stderr)
        if base == RAW:
            fail("download the raw inputs listed in data/README.md, then rerun.")
        fail("run without --reuse/--offline, or rebuild the missing stage first.")


def stage(script: str) -> None:
    path = PIPE / script
    if not path.exists():
        fail(f"pipeline stage not found: {path}")
    print(f"\n==> {script}", flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    result = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env)
    if result.returncode != 0:
        fail(f"{script} exited with code {result.returncode}")


def web_build() -> None:
    web = ROOT / "web"
    if not (web / "node_modules").exists():
        print("\n==> npm ci", flush=True)
        result = subprocess.run(["npm", "ci"], cwd=web, shell=True)
        if result.returncode != 0:
            fail("npm ci failed")
    print("\n==> npm run build:pages", flush=True)
    result = subprocess.run(["npm", "run", "build:pages"], cwd=web, shell=True)
    if result.returncode != 0:
        fail("Pages build failed")
    print(f"\nStatic site: {ROOT / 'docs'}")
    print("Serve it with: python -m http.server 8000 --directory docs")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the IndiaCiv dataset and static site.")
    ap.add_argument("--reuse", action="store_true",
                    help="reuse data/processed intermediates; skip the hex and environment stages")
    ap.add_argument("--offline", action="store_true",
                    help="do not call Wikidata, Wikipedia, DHS, Open-Meteo or other APIs")
    ap.add_argument("--dataset-only", action="store_true",
                    help="only run build_dataset.py and stop")
    ap.add_argument("--no-web", action="store_true",
                    help="do not run the Vite Pages build")
    args = ap.parse_args()
    if args.offline:
        args.reuse = True

    print("IndiaCiv pipeline")
    print(f"  root: {ROOT}")
    print(f"  python: {sys.executable}")

    if args.dataset_only:
        check(["hexes_base.json", "hexes_env.json", "cities.json", "airports.json",
               "power_plants.json", "wikidata_pois.json", "nfhs5.json",
               "state_macro.json"], PROC, "processed inputs")
        stage("build_dataset.py")
    else:
        if args.reuse:
            check(["hexes_base.json", "hexes_env.json"], PROC, "hex intermediates")
        else:
            check(RAW_REQUIRED, RAW, "raw inputs")
            stage("build_hexes.py")
            stage("sample_environment.py")

        if args.offline:
            check(PROC_REQUIRED, PROC, "processed inputs")
            print("\n==> offline: reusing fetch outputs")
        else:
            if args.reuse and all((PROC / p).exists() for p in
                                  ("cities.json", "airports.json", "power_plants.json",
                                   "wikidata_pois.json", "nfhs5.json", "state_macro.json")):
                print("\n==> reuse: fetch outputs already present")
            else:
                stage("fetch_points.py")
                stage("fetch_state_macro.py")
                stage("fetch_nfhs5.py")

        stage("build_dataset.py")

    if not args.no_web and not args.dataset_only:
        web_build()

    print("\nDone.")
    print(f"  payloads: {ROOT / 'public' / 'data'}")
    if not args.no_web and not args.dataset_only:
        print(f"  pages:    {ROOT / 'docs'}")


if __name__ == "__main__":
    main()
