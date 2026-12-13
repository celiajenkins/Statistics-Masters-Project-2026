"""Run ONCE on your own computer (needs geopandas, pygris and an internet connection) to build the light-weight map files the app uses.
    python prepare_app_data.py
Reads : A_cross_section_health_bike.csv (tract list), infrastructure.geojson (the city's bike file), B_library_panel_quarterly.csv
Also reads (from your merge notebook output folder): branches_geocoded.csv and library_quarterly_branch_clean.csv
Writes: data/tracts.geojson, data/bike_lanes.geojson, data/branches.csv (library branch locations + average use), and copies the two CSVs into data/ (the app reads everything from data/).
Nothing here changes your original files."""
import shutil, numpy as np, pandas as pd, geopandas as gpd
from pathlib import Path

# ------------------------------ EDIT if your files live elsewhere ------------------------------
TRACT_FILE, PANEL_FILE, INFRA_FILE = "A_cross_section_health_bike.csv", "B_library_panel_quarterly.csv", "infrastructure.geojson"
BRANCH_FILE, BRANCH_USE_FILE = "branches_geocoded.csv", "library_quarterly_branch_clean.csv"   # written by the merge notebook (steps 4 and 5)
SEARCH_DIRS = [Path("."), Path(".."), Path("../.."), Path("output"), Path("../output"), Path("../data"), Path("../data/output")]
STATE, COUNTY, TRACT_YEAR = "MA", "025", 2022
SIMPLIFY_DEG = 0.00003            # about 3 m: keeps files small without visibly changing shapes
FACILITY_GROUPS = {               # same grouping as the map cells in the notebooks
    "SBL": "separated", "CFSBL": "separated", "SBLBL": "separated", "SBLSL": "separated",
    "BL": "bike_lane", "BFBL": "bike_lane", "BLSL": "bike_lane", "CFBL": "bike_lane", "CFBS": "bike_lane", "BL-PEAKBUS": "bike_lane",
    "SLM": "shared_lane", "SLMTC": "shared_lane", "SUP": "path", "SUPM": "path", "SUPN": "path",
}
# -----------------------------------------------------------------------------------------------

def find(name):
    for d in SEARCH_DIRS:
        if (d / name).exists(): return d / name
    raise FileNotFoundError(f"could not find {name}: run this from the folder that holds it, or add its folder to SEARCH_DIRS")

out = Path("data"); out.mkdir(exist_ok=True)
tab_path = find(TRACT_FILE); tab = pd.read_csv(tab_path, dtype={"GEOID": str}); tab["GEOID"] = tab["GEOID"].str.zfill(11)
shutil.copy(tab_path, out / TRACT_FILE); shutil.copy(find(PANEL_FILE), out / PANEL_FILE)

from pygris import tracts as pygris_tracts
poly = pygris_tracts(state=STATE, county=COUNTY, year=TRACT_YEAR, cb=True)[["GEOID", "geometry"]]
poly["GEOID"] = poly["GEOID"].astype(str); poly = poly[poly["GEOID"].isin(tab["GEOID"])].to_crs("EPSG:4326")
assert len(poly) == len(tab), f"only {len(poly)} of {len(tab)} tracts matched outlines - check TRACT_YEAR"
poly["geometry"] = poly.geometry.simplify(SIMPLIFY_DEG, preserve_topology=True)
poly[["GEOID", "geometry"]].to_file(out / "tracts.geojson", driver="GeoJSON"); print("tracts:", len(poly))

gj = gpd.read_file(find(INFRA_FILE)); gj["group"] = gj["ExisFacil"].map(FACILITY_GROUPS)
gj["year"] = pd.to_numeric(gj["InstallDat"], errors="coerce").replace(0, np.nan)
bikes = gj[gj["group"].notna() & gj.geometry.notna() & ~gj.geometry.is_empty][["group", "year", "geometry"]].to_crs("EPSG:4326")
outline = poly.geometry.union_all() if hasattr(poly.geometry, "union_all") else poly.geometry.unary_union
bikes = gpd.clip(bikes, outline.buffer(0.0005)); bikes["geometry"] = bikes.geometry.simplify(SIMPLIFY_DEG, preserve_topology=True)
bikes = bikes[~bikes.geometry.is_empty]; bikes.to_file(out / "bike_lanes.geojson", driver="GeoJSON")
print("bike segments:", bikes["group"].value_counts().to_dict())

# ---- library branches: location + average use per quarter over the same pre-pandemic quarters the models use
try:
    pn = pd.read_csv(find(PANEL_FILE), usecols=["quarter_id", "period"]); pre = sorted(pn.loc[pn["period"] == "pre_pandemic", "quarter_id"].unique())
    br = pd.read_csv(find(BRANCH_FILE)); use = pd.read_csv(find(BRANCH_USE_FILE)); use = use[use["quarter_id"].isin(pre)]
    avg = use.groupby("branch_key")[["programs", "visitors", "items_checked_out", "reach"]].mean().round(1).reset_index()      # NaN-aware mean over open quarters
    out_b = br[["branch_key", "address", "lat", "lon"]].merge(avg, on="branch_key", how="left")
    out_b.insert(1, "name", out_b["branch_key"].str.title())
    out_b.to_csv(out / "branches.csv", index=False); print(f"branches: {len(out_b)} written to data/branches.csv (use averaged over {len(pre)} pre-pandemic quarters: {pre[0]} to {pre[-1]})")
except FileNotFoundError as e:
    print("Branch files not found, so the branch layer will be skipped:", e)
print("Done. Now run:  streamlit run app.py")
