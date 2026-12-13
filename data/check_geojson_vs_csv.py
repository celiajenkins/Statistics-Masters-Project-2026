"""
Does the GeoJSON contain the geometry that the CSV is missing?  (standard library + pandas/numpy only)

    python3 check_geojson_vs_csv.py infrastructure.geojson infrastructure.csv
    (or just press the Run button in VS Code: with no arguments it looks for infrastructure.geojson and
     infrastructure.csv in the same folder as this script)

Reads the REAL `geometry` of every GeoJSON feature (not the `shape_wkt` text property, which is the
CSV's WKT column), matches features to CSV rows by id (OBJECTID == GISSegment), and reports what is
recovered and what is still missing. Works on a partial GeoJSON too (it says how many CSV rows it can't see).
"""
import json
import os
import sys
import numpy as np
import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
gj_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "infrastructure.geojson")
csv_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "infrastructure.csv")
for p in (gj_path, csv_path):
    if not os.path.exists(p):
        sys.exit(f"Can't find: {p}\n"
                 "Put infrastructure.geojson and infrastructure.csv in the same folder as this script, "
                 "or pass the two file paths:\n"
                 "    python3 check_geojson_vs_csv.py path/to/infrastructure.geojson path/to/infrastructure.csv")
pd.set_option("display.width", 160)
with open(gj_path) as f:
    gj = json.load(f)

def parts(geom):
    """list of coordinate lists, [] if there is no usable line"""
    if not geom or not geom.get("coordinates"):
        return []
    return {"LineString": lambda c: [c], "MultiLineString": lambda c: c}.get(geom["type"], lambda c: [])(geom["coordinates"])

def length_deg(ps):
    return sum(np.hypot(b[0] - a[0], b[1] - a[1]) for p in ps for a, b in zip(p, p[1:]))

rows = []
for ft in gj["features"]:
    pr, geom = ft["properties"], ft.get("geometry")
    ps = parts(geom)
    wkt = pr.get("shape_wkt") or ""
    rows.append({"id": pr.get("OBJECTID", ft.get("id")), "street": pr.get("STREET_NAM"), "facility": pr.get("ExisFacil"),
                 "shape_length": pr.get("Shape_Length"), "has_geometry": len(ps) > 0,
                 "geom_type": (geom or {}).get("type"), "n_vertices": sum(len(p) for p in ps),
                 "geom_len": length_deg(ps), "has_wkt": bool(wkt), "wkt_chars": len(wkt)})
g = pd.DataFrame(rows)

# ---------------------------------------------------------------- 1. what is in the GeoJSON
print(f"1. GEOJSON: {len(g)} features | geometry present: {g.has_geometry.sum()} | no geometry: {(~g.has_geometry).sum()}")
print(f"   geometry types: {g.geom_type.value_counts(dropna=False).to_dict()}")
print(f"   'shape_wkt' property present: {g.has_wkt.sum()} | blank: {(~g.has_wkt).sum()}")
rec = g[g.has_geometry & ~g.has_wkt]
print(f"   features with a real geometry but a BLANK shape_wkt (what the CSV loses): {len(rec)}")

# ---------------------------------------------------------------- 2. compare with the CSV
csv = pd.read_csv(csv_path)
csv["csv_has_geom"] = csv["GISGeometryField"].notna()
m = csv.merge(g, left_on="GISSegment", right_on="id", how="left", indicator=True)
m["has_geometry"] = m["has_geometry"].fillna(False).astype(bool)      # NaN for CSV rows this GeoJSON doesn't contain
missing = m[~m.csv_has_geom]
seen = missing[missing["_merge"] == "both"]
print(f"\n2. CSV rows with no geometry: {len(missing)} | of those, found in this GeoJSON: {len(seen)}"
      + (f" | NOT in this GeoJSON (partial file?): {len(missing) - len(seen)}" if len(seen) < len(missing) else ""))
print(f"   ...and have a real geometry here: {int(seen.has_geometry.sum())} "
      f"| still no geometry: {int((~seen.has_geometry).sum())}")
if len(seen):
    got = seen[seen.has_geometry]
    print(f"   share of the missing LENGTH recovered: {got.Length.sum() / seen.Length.sum():.1%}")
    by = pd.DataFrame({"missing_in_csv": seen.groupby("FacilityType").size(),
                       "recovered": got.groupby("FacilityType").size()}).fillna(0).astype(int)
    print(by.sort_values("missing_in_csv", ascending=False).head(10).to_string())
    left = seen[~seen.has_geometry][["GISSegment", "StreetName", "FacilityType", "Length"]]
    if len(left):
        print("   still missing after using the GeoJSON:")
        print(left.head(10).to_string(index=False))

# ---------------------------------------------------------------- 3. is the GeoJSON geometry the SAME line?
both = m[(m["_merge"] == "both") & m.has_geometry & (m.Length > 0)]
r = (both.geom_len / both.Length)
print(f"\n3. CONSISTENCY: GeoJSON line length / CSV 'Length' over {len(both)} matched segments: "
      f"median {r.median():.4f}, min {r.min():.4f}, max {r.max():.4f}  (1.0000 = same line)")
if ((r - 1).abs() > 1e-3).any():
    print("   WARNING: some segments disagree:", both.loc[((r - 1).abs() > 1e-3), "GISSegment"].tolist()[:10])

# ---------------------------------------------------------------- 4. why were they blank? a length ceiling on the WKT text field?
w, b = g[g.has_wkt], g[g.has_geometry & ~g.has_wkt]
ceiling = int(w.n_vertices.max())
print(f"\n4. WHY BLANK? the longest WKT that survived has {w.wkt_chars.max()} characters / {ceiling} vertices")
if len(b):
    over = b[b.n_vertices > ceiling]
    under = b[b.n_vertices <= ceiling]
    print(f"   {len(b)} segments have a real geometry but a blank WKT; vertices: min {b.n_vertices.min()}, "
          f"median {b.n_vertices.median():.0f}, max {b.n_vertices.max()}")
    print(f"   - {len(over)} ({len(over) / len(b):.0%}) have MORE than {ceiling} vertices -> consistent with a text-length cap")
    print(f"   - {len(under)} ({len(under) / len(b):.0%}) have {ceiling} or fewer -> the cap does NOT explain these "
          f"(harmless: the GeoJSON has their geometry)")
    if len(under):
        print(under[["id", "street", "facility", "n_vertices"]].head(8).to_string(index=False))
