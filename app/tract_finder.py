"""Helpers for the 'Find your tract' tab. No Streamlit or Plotly here, so they can be tested on their own.
 - geocode(address): US Census Bureau geocoder (free, no key) -> matched address, longitude, latitude, tract GEOID
 - tract_at_point(geojson, lon, lat): which tract polygon contains a point (used if the geocoder's own tract is not one of ours)
 - percentile_rank(series, value): where a value falls among all Boston tracts (0-100, ties count half)
 - phrase(label, pct): a plain-language comparison sentence"""
import json
import urllib.parse, urllib.request
import numpy as np
import pandas as pd

CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"


def prepare_address(text):
    """Add 'Boston, MA' when the person typed only a street address."""
    t = " ".join(str(text).split())
    low = t.lower()
    if not t: return t
    if "boston" in low or ", ma" in low or " massachusetts" in low or low.endswith(" ma"): return t
    return t + ", Boston, MA"


def geocode(address, timeout=15):
    """Returns dict(ok, message, matched, lon, lat, geoid). The address is sent to the US Census Bureau geocoder and is not stored."""
    addr = prepare_address(address)
    if not addr: return dict(ok=False, message="Type a street address first.")
    q = urllib.parse.urlencode({"address": addr, "benchmark": "Public_AR_Current", "vintage": "Current_Current", "format": "json"})
    try:
        req = urllib.request.Request(CENSUS_URL + "?" + q, headers={"User-Agent": "boston-bike-library-thesis-app"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            js = json.loads(r.read().decode("utf-8"))
    except Exception as e:                                                   # no internet, service down, timeout, bad response
        return dict(ok=False, message=f"The Census address service could not be reached ({type(e).__name__}). Try again, or pick your tract number below.")
    matches = js.get("result", {}).get("addressMatches", [])
    if not matches: return dict(ok=False, message="The Census geocoder found no match for that address. Check the spelling, or add the street number and 'Boston, MA'.")
    m = matches[0]; geos = m.get("geographies", {}); geoid = None
    for key, rows in geos.items():
        if "Census Tract" in key and rows: geoid = str(rows[0].get("GEOID", "")).zfill(11); break
    c = m.get("coordinates", {})
    return dict(ok=True, message="", matched=m.get("matchedAddress", addr), lon=c.get("x"), lat=c.get("y"), geoid=geoid)


def _in_ring(lon, lat, ring):
    inside = False; n = len(ring); j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]; xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-300) + xi: inside = not inside
        j = i
    return inside


def _polygons(geom):
    if geom["type"] == "Polygon": return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon": return geom["coordinates"]
    return []


def tract_at_point(geojson, lon, lat):
    """GEOID of the tract polygon containing the point, or None (point-in-polygon, holes respected)."""
    if geojson is None or lon is None or lat is None: return None
    for f in geojson["features"]:
        for poly in _polygons(f["geometry"]):
            if _in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, h) for h in poly[1:]):
                return str(f["properties"]["GEOID"])
    return None


def tract_center(geojson, geoid):
    """(lat, lon) of the middle of a tract's largest polygon, for centring the map."""
    for f in geojson["features"]:
        if str(f["properties"]["GEOID"]) == str(geoid):
            best = max(_polygons(f["geometry"]), key=lambda p: len(p[0])); xs = [p[0] for p in best[0]]; ys = [p[1] for p in best[0]]
            return float(np.mean(ys)), float(np.mean(xs))
    return None


def percentile_rank(series, value):
    """Share of Boston tracts below this value (ties count half), 0-100."""
    s = pd.Series(series).dropna()
    if len(s) == 0 or pd.isna(value): return np.nan
    return float(((s < value).sum() + 0.5 * (s == value).sum()) / len(s) * 100)


def phrase(label, pct):
    if pd.isna(pct): return f"{label}: no data for this tract."
    return f"{label}: higher than {pct:.0f}% of Boston tracts." if pct >= 50 else f"{label}: lower than {100 - pct:.0f}% of Boston tracts."


def branch_sizes(values, lo=9, hi=34):
    """Marker diameters (pixels) for library branches: area grows with use, so the radius follows the square root of the value; a missing value gets the smallest size."""
    v = pd.Series(values, dtype=float).clip(lower=0); m = v.max()
    if not np.isfinite(m) or m <= 0: return np.full(len(v), float(lo))
    return (lo + (hi - lo) * np.sqrt(v.fillna(0) / m)).to_numpy()
