#!/usr/bin/env python3
"""Aggregate the 25 February 2026 native ECOSTRESS LST to Kampala 200/500 m grids.

Inputs: original aligned 70 m LST, cloud and QC GeoTIFFs in raw/ and the
Kampala Capital City boundary in raw/modis_20200225/. Outputs: two WGS84
GeoJSON layers in data/. Requires NumPy, rasterio and Shapely. Mean °C is
weighted by the area of best-quality clear pixels inside each city-clipped
grid cell. Cells with less than 50% valid area are left blank.
"""
import json
import math
from contextlib import ExitStack

import numpy as np
import rasterio
from rasterio.warp import transform_geom
from rasterio.windows import from_bounds
from shapely.geometry import box, mapping, shape

from build_pilot_ecostress import GRANULE, ROOT

MIN_COVERAGE = .5


def aggregate(source, temperatures, city, size):
    west, south, east, north = city.bounds
    features = []
    measured_area = displayed_area = 0
    for y in range(math.floor(south / size) * size, math.ceil(north / size) * size, size):
        for x in range(math.floor(west / size) * size, math.ceil(east / size) * size, size):
            cell = city.intersection(box(x, y, x + size, y + size))
            if cell.area == 0:
                continue
            window = from_bounds(*cell.bounds, transform=source.transform)
            top = max(0, math.floor(window.row_off))
            left = max(0, math.floor(window.col_off))
            bottom = min(source.height, math.ceil(window.row_off + window.height))
            right = min(source.width, math.ceil(window.col_off + window.width))
            area = total = 0
            for row in range(top, bottom):
                for col in range(left, right):
                    value = temperatures[row, col]
                    if not np.isfinite(value):
                        continue
                    x0, y1 = source.transform * (col, row)
                    x1, y0 = source.transform * (col + 1, row + 1)
                    overlap = cell.intersection(box(x0, y0, x1, y1)).area
                    area += overlap
                    total += float(value) * overlap
            measured_area += area
            fraction = area / cell.area
            if fraction < MIN_COVERAGE:
                continue
            displayed_area += cell.area
            features.append({
                "type": "Feature",
                "geometry": transform_geom(source.crs, "EPSG:4326", mapping(cell), precision=7),
                "properties": {"lst_c": round(total / area, 2), "valid_pct": round(100 * fraction, 1)},
            })
    return features, 100 * measured_area / city.area, 100 * displayed_area / city.area


def main():
    boundary_path = ROOT / "raw/modis_20200225/kampala_boundary.geojson"
    boundary = json.loads(boundary_path.read_text())["features"][0]
    with ExitStack() as stack:
        source, cloud, quality = [stack.enter_context(rasterio.open(ROOT / "raw" / f"{GRANULE}_{band}.tif"))
                                  for band in ("LST", "cloud", "QC")]
        if len({(s.crs, s.transform, s.shape) for s in (source, cloud, quality)}) != 1 or source.crs.to_epsg() != 32636:
            raise ValueError("ECOSTRESS inputs must align on the native UTM grid")
        city = shape(transform_geom("EPSG:4326", source.crs, boundary["geometry"])).buffer(0)
        values = source.read(1)
        valid = np.isfinite(values) & (values > 0) & (cloud.read(1) == 0) & ((quality.read(1) & 3) == 0)
        temperatures = np.where(valid, values - 273.15, np.nan)
        for size in (200, 500):
            features, measured, displayed = aggregate(source, temperatures, city, size)
            data = {"type": "FeatureCollection", "features": features, "boundary": boundary,
                    "grid_m": size, "valid_area_pct": round(measured, 1), "display_area_pct": round(displayed, 1)}
            path = ROOT / f"data/kampala_ecostress_{size}m.geojson"
            path.write_text(json.dumps(data, separators=(",", ":")) + "\n")
            print(f"{size} m: {len(features)} cells, {measured:.1f}% city area with valid native LST, "
                  f"{displayed:.1f}% in displayed cells")


if __name__ == "__main__":
    main()
