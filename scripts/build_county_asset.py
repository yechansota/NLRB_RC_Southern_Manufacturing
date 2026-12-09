"""Build scripts/assets/counties_5states.json, the county outlines used by scripts/exploratory_maps.py.

Source: U.S. Census Bureau cartographic boundary file cb_2016_us_county_500k (public domain), as shipped in the
plotly-geo package. Counties of AL, GA, NC, SC and TN are simplified (0.004 degree tolerance) and rounded to four
decimals; state outlines are dissolved from the counties. Run once; the maps need only the JSON it writes.

    pip install plotly-geo geopandas
    python scripts/build_county_asset.py
"""
from __future__ import annotations

import json
from importlib.util import find_spec
from pathlib import Path

import geopandas as gpd
from shapely.geometry import mapping

STATES = {"01": "AL", "13": "GA", "37": "NC", "45": "SC", "47": "TN"}
TOLERANCE = 0.004
OUT = Path(__file__).resolve().parent / "assets" / "counties_5states.json"


def rounded(geom) -> dict:
    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]
    g = mapping(geom)
    return {"type": g["type"], "coordinates": rnd(g["coordinates"])}


def main() -> int:
    pkg = Path(find_spec("_plotly_geo").origin).parent / "package_data" / "cb_2016_us_county_500k.shp"
    g = gpd.read_file(pkg)
    g = g[g["STATEFP"].isin(STATES)].copy()
    dissolve = (lambda s: s.union_all()) if hasattr(g.geometry, "union_all") else (lambda s: s.unary_union)
    states = [{"state": STATES[k], "geometry": rounded(dissolve(v.geometry).simplify(TOLERANCE, preserve_topology=True))}
              for k, v in g.groupby("STATEFP")]  # dissolve before simplifying, so no slivers become borders
    g["geometry"] = g.geometry.simplify(TOLERANCE, preserve_topology=True)
    counties = []
    for r in g.sort_values("GEOID").itertuples():
        pt = r.geometry.representative_point()
        counties.append({"fips": r.GEOID, "name": r.NAME, "state": STATES[r.STATEFP],
                         "label_xy": [round(pt.x, 4), round(pt.y, 4)], "geometry": rounded(r.geometry)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": "U.S. Census Bureau, cb_2016_us_county_500k (public domain), simplified",
                               "counties": counties, "states": states}, separators=(",", ":")))
    print(f"{len(counties)} counties, {len(states)} states -> {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
