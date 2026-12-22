#!/usr/bin/env python3
"""Export the 3D pilot scenes from local GBA GeoJSON and canopy GeoTIFF.

Inputs: data/kampala_buildings_clip.geojson and raw/kampala_central_canopy_height.tif.
Outputs: site-specific JSON in data/3d/, with WGS84 coordinates and heights in
metres. Requires NumPy, rasterio and Shapely. Canopy heights retain the source raster pixel spacing. Scene inputs extend past each 500 m display radius.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window
from shapely.affinity import scale
from shapely.geometry import Point, box, mapping, shape

from compute_canopy_shadow import DAY_OF_YEAR, HOURS, TIMEZONE, solar_position

ROOT = Path(__file__).resolve().parents[1]
SITES = {
    "kololo": (32.59269, 0.34029),
    "kisenyi": (32.57100, 0.30800),
    "namuwongo": (32.60970, 0.31100),
}
BLOCK = 2
RADIUS_M = 500
SHADOW_MARGIN_M = 150
METERS_PER_DEGREE = 111320


def make_scene(source, buildings, longitude, latitude):
    row, col = source.index(longitude, latitude)
    meters_lon = METERS_PER_DEGREE * math.cos(math.radians(latitude))
    pixel_meters = min(source.transform.a * meters_lon, -source.transform.e * METERS_PER_DEGREE)
    half_width = BLOCK * math.ceil((RADIUS_M + SHADOW_MARGIN_M) / (BLOCK * pixel_meters))
    width = 2 * half_width
    window = Window(col - half_width, row - half_width, width, width)
    boundary = scale(
        Point(longitude, latitude).buffer(1, resolution=64),
        xfact=RADIUS_M / meters_lon,
        yfact=RADIUS_M / METERS_PER_DEGREE,
    )
    west, south, east, north = source.window_bounds(window)
    extent = box(west, south, east, north)
    if not box(*source.bounds).covers(boundary):
        raise ValueError("Canopy source does not cover the full 500 m pilot circle")
    # Permit the outer shadow buffer to extend beyond the available source.
    heights = source.read(1, window=window, boundless=True, masked=True, fill_value=0).filled(0)
    local_buildings = []
    for feature, footprint, footprint_bounds in buildings:
        if not extent.intersects(footprint_bounds):
            continue
        properties = {**feature["properties"], "in_pilot": boundary.intersects(footprint)}
        local_buildings.append({**feature, "properties": properties})
    return {
        "center": [longitude, latitude],
        "bounds": [west, south, east, north],
        "radius_m": RADIUS_M,
        "boundary": mapping(boundary),
        "buildings": {"type": "FeatureCollection", "features": local_buildings},
        "canopy": heights.tolist(),
        "sun": {
            hour: solar_position(latitude, longitude, DAY_OF_YEAR, int(hour[:2]), TIMEZONE)
            for hour in HOURS
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", choices=SITES, help="Export only the selected pilot")
    selected = parser.parse_args().site
    data = json.loads((ROOT / "data/kampala_buildings_clip.geojson").read_text())
    buildings = []
    for feature in data["features"]:
        height = feature["properties"]["height_m"]
        if not isinstance(height, (int, float)) or not np.isfinite(height) or height <= 0:
            continue
        footprint = shape(feature["geometry"])
        if not footprint.is_valid:
            footprint = footprint.buffer(0)
        if footprint.is_empty:
            continue
        buildings.append((
            {"type": "Feature", "geometry": mapping(footprint), "properties": {"height_m": height}},
            footprint,
            box(*footprint.bounds),
        ))
    output = ROOT / "data/3d"
    output.mkdir(exist_ok=True)
    with rasterio.open(ROOT / "raw/kampala_central_canopy_height.tif") as source:
        if source.crs is None or not source.crs.is_geographic or not source.crs.to_wkt().startswith(
            ('GEOGCS["WGS 84"', 'GEOGCRS["WGS 84"')
        ):
            raise ValueError("Expected WGS84 canopy raster")
        keys = [selected] if selected else SITES
        for key in keys:
            longitude, latitude = SITES[key]
            scene = make_scene(source, buildings, longitude, latitude)
            path = output / f"{key}.json"
            path.write_text(json.dumps(scene, separators=(",", ":")) + "\n")
            print(f"{key}: {len(scene['buildings']['features'])} buildings, {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
