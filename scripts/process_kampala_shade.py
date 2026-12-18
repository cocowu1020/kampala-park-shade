#!/usr/bin/env python3
"""Build a real-data residential shade-coverage grid for Kampala Central Division.

Run scripts/fetch_kampala_real_data.sh first to populate raw/ with:
  - raw/kampala_central_canopy_height.tif: Meta/WRI global canopy height, cropped
    to the Kampala Central Division bbox (source: dataforgood-fb-data S3 bucket,
    forests/v1/alsgedi_global_v6_float/chm/122323332.tif).
  - raw/buildings_122323332.csv.gz: Microsoft Global ML Building Footprints,
    quadkey 122323332 (covers greater Kampala), filtered to the same bbox here.
Both are real, public datasets — nothing in this script is synthetic.

Output (written to data/): kampala_shade_grid.geojson, a uniform grid (default
50 m cells) over the bbox with, per cell:
  - canopy_pct: % of cell area with canopy height >= 1 m (real)
  - building_pct: % of cell area covered by a building footprint (real)
  - overhead_cover_pct: canopy_pct + building_pct, capped at 100 (real, but a
    simple union proxy for "something overhead at midday" — NOT a time-of-day
    shadow simulation, since Microsoft's Uganda building records have no height
    values to cast directional shadows from).

No synthetic/jittered values anywhere in this script.
"""
import gzip
import json
import math
import os
import sys

import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import shape, box
from shapely.prepared import prep

BBOX = (32.555, 0.295, 32.615, 0.355)  # lon_min, lat_min, lon_max, lat_max
CELL_DEG = 50.0 / 111320.0  # ~50 m cells (approx, fine near the equator)

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CANOPY_TIF = os.path.join(ROOT, "raw", "kampala_central_canopy_height.tif")
BUILDINGS_GZ = os.path.join(ROOT, "raw", "buildings_122323332.csv.gz")
OUT_GEOJSON = os.path.join(ROOT, "data", "kampala_shade_grid.geojson")
OUT_BUILDINGS_GEOJSON = os.path.join(ROOT, "data", "kampala_buildings_clip.geojson")


def load_canopy_mask():
    with rasterio.open(CANOPY_TIF) as src:
        arr = src.read(1)
        transform = src.transform
        crs = src.crs
        shape_ = arr.shape
    mask = (arr >= 1).astype(np.uint8)
    return mask, transform, crs, shape_


def load_building_geoms(bbox):
    bbox_poly = box(*bbox)
    prepared = prep(bbox_poly)
    geoms = []
    count_total = 0
    count_kept = 0
    with gzip.open(BUILDINGS_GZ, "rt") as f:
        for line in f:
            count_total += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            geom = rec.get("geometry")
            if not geom:
                continue
            coords = geom.get("coordinates")
            if not coords or not coords[0]:
                continue
            first_pt = coords[0][0]
            lon, lat = first_pt[0], first_pt[1]
            if not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
                continue
            try:
                geom_shape = shape(geom)
            except Exception:
                continue
            if not prepared.intersects(geom_shape):
                continue
            geoms.append(geom_shape)
            count_kept += 1
    print(f"Buildings scanned: {count_total}, kept in bbox: {count_kept}", file=sys.stderr)
    return geoms


def rasterize_buildings(geoms, transform, out_shape):
    if not geoms:
        return np.zeros(out_shape, dtype=np.uint8)
    burned = rasterize(
        [(g, 1) for g in geoms],
        out_shape=out_shape,
        transform=transform,
        fill=0,
        dtype=np.uint8,
        all_touched=False,
    )
    return burned


def build_grid(canopy_mask, building_mask, transform, crs):
    height_px, width_px = canopy_mask.shape
    # Pixel size in degrees
    px_w = transform.a
    px_h = -transform.e
    cell_px = max(1, round(CELL_DEG / px_w))

    features = []
    lon0 = transform.c
    lat0 = transform.f  # top-left lat (max lat, since north-up)

    for row0 in range(0, height_px, cell_px):
        row1 = min(row0 + cell_px, height_px)
        for col0 in range(0, width_px, cell_px):
            col1 = min(col0 + cell_px, width_px)
            canopy_block = canopy_mask[row0:row1, col0:col1]
            building_block = building_mask[row0:row1, col0:col1]
            n = canopy_block.size
            if n == 0:
                continue
            canopy_pct = float(canopy_block.sum()) / n * 100.0
            building_pct = float(building_block.sum()) / n * 100.0
            overhead_pct = min(100.0, canopy_pct + building_pct)

            lon_min = lon0 + col0 * px_w
            lon_max = lon0 + col1 * px_w
            lat_max = lat0 - row0 * px_h
            lat_min = lat0 - row1 * px_h

            features.append({
                "type": "Feature",
                "properties": {
                    "canopy_pct": round(canopy_pct, 2),
                    "building_pct": round(building_pct, 2),
                    "overhead_cover_pct": round(overhead_pct, 2),
                    "data_quality": "Real data (Meta canopy height v1 + Microsoft Building Footprints)",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [lon_min, lat_min],
                        [lon_max, lat_min],
                        [lon_max, lat_max],
                        [lon_min, lat_max],
                        [lon_min, lat_min],
                    ]],
                },
            })
    return features


def round_coords(coords, nd=6):
    if isinstance(coords[0], (int, float)):
        return [round(c, nd) for c in coords]
    return [round_coords(c, nd) for c in coords]


def main():
    print("Loading canopy mask...", file=sys.stderr)
    canopy_mask, transform, crs, out_shape = load_canopy_mask()

    print("Loading + filtering building footprints (this scans ~1.4M records)...", file=sys.stderr)
    geoms = load_building_geoms(BBOX)

    print("Rasterizing buildings onto canopy grid...", file=sys.stderr)
    building_mask = rasterize_buildings(geoms, transform, out_shape)

    print("Aggregating to output grid cells...", file=sys.stderr)
    features = build_grid(canopy_mask, building_mask, transform, crs)

    for feat in features:
        feat["geometry"]["coordinates"] = round_coords(feat["geometry"]["coordinates"])
    fc = {"type": "FeatureCollection", "name": "kampala_shade_grid", "features": features}
    with open(OUT_GEOJSON, "w") as f:
        json.dump(fc, f, separators=(",", ":"))
    print(f"Wrote {len(features)} grid cells to {OUT_GEOJSON}", file=sys.stderr)

    building_features = []
    for g in geoms:
        geom = json.loads(json.dumps(g.__geo_interface__))
        geom["coordinates"] = round_coords(geom["coordinates"])
        building_features.append({"type": "Feature", "properties": {}, "geometry": geom})
    with open(OUT_BUILDINGS_GEOJSON, "w") as f:
        json.dump({"type": "FeatureCollection", "features": building_features}, f, separators=(",", ":"))
    print(f"Wrote {len(building_features)} building footprints to {OUT_BUILDINGS_GEOJSON}", file=sys.stderr)


if __name__ == "__main__":
    main()
