#!/usr/bin/env python3
"""Clip the 25 February 2020 gap-filled MODIS LST cells to Kampala Capital City.

Inputs: native sinusoidal MODIS crop in raw/modis_20200225/lst.tif
and the 2024 Kampala Capital City boundary in WGS84 GeoJSON alongside it.
Output: data/kampala_modis_lst.geojson with native ~1 km cells and °C.
Requires NumPy, rasterio and Shapely. Cell clipping preserves source values.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform_geom
from shapely.geometry import box, mapping, shape

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw/modis_20200225"


def main():
    boundary = json.loads((RAW / "kampala_boundary.geojson").read_text())["features"][0]
    features = []
    with rasterio.open(RAW / "lst.tif") as src:
        if not src.crs or "Sinusoidal" not in src.crs.to_wkt():
            raise ValueError("Expected the native MODIS sinusoidal grid")
        city = shape(transform_geom("EPSG:4326", src.crs, boundary["geometry"])).buffer(0)
        if not box(*src.bounds).covers(city):
            raise ValueError("MODIS crop must contain the whole city")
        values = src.read(1, masked=True)
        area = 0
        for row, col in zip(*np.where(~np.ma.getmaskarray(values))):
            left, top = src.transform * (col, row)
            right, bottom = src.transform * (col + 1, row + 1)
            clipped = city.intersection(box(left, bottom, right, top))
            if clipped.is_empty or clipped.area == 0:
                continue
            geometry = transform_geom(src.crs, "EPSG:4326", mapping(clipped), precision=7)
            features.append({"type": "Feature", "geometry": geometry,
                             "properties": {"lst_c": round(float(values[row, col]) / 10, 1)}})
            area += clipped.area
    data = {
        "type": "FeatureCollection",
        "features": features,
        "boundary": boundary,
        "date": "2020-02-25",
        "valid_area_pct": round(100 * area / city.area, 1),
        "source": "https://doi.org/10.25380/iastate.14885825.v2",
    }
    (ROOT / "data/kampala_modis_lst.geojson").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(len(features), data["valid_area_pct"], min(f["properties"]["lst_c"] for f in features),
          max(f["properties"]["lst_c"] for f in features))


if __name__ == "__main__":
    main()
