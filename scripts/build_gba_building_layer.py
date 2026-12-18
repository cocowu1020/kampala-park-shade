#!/usr/bin/env python3
"""Replace the Microsoft-derived building layer with GlobalBuildingAtlas,
which has REAL per-building heights for Uganda (Microsoft's are all null
there — see README). This gives buildings the same real hourly shadow
treatment the canopy layer already has.

Requires raw/gba_kampala_buildings.ndjson + raw/gba_kampala_heights.json
(from scripts/fetch_gba_buildings.py, run against a generous bbox).

Outputs:
  - data/kampala_buildings_clip.geojson: GBA building footprints clipped to
    the exact Central Division BBOX, each with a real height property.
  - data/kampala_shade_grid.geojson: building_pct recomputed from GBA
    footprints (replaces the Microsoft-derived value).
  - data/kampala_building_shadow_by_hour.json: real per-cell, per-hour
    building-shadow %, same technique and grid alignment as
    compute_canopy_shadow.py (height-bucketed raster mask shifts by real
    solar position).
"""
import json
import math
import os
import sys

import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import Polygon, box
from shapely.prepared import prep

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CANOPY_TIF = os.path.join(ROOT, "raw", "kampala_central_canopy_height.tif")
BUILDINGS_NDJSON = os.path.join(ROOT, "raw", "gba_kampala_buildings.ndjson")
HEIGHTS_JSON = os.path.join(ROOT, "raw", "gba_kampala_heights.json")
GRID_GEOJSON = os.path.join(ROOT, "data", "kampala_shade_grid.geojson")
OUT_BUILDINGS_GEOJSON = os.path.join(ROOT, "data", "kampala_buildings_clip.geojson")
OUT_SHADOW_JSON = os.path.join(ROOT, "data", "kampala_building_shadow_by_hour.json")

BBOX = (32.555, 0.295, 32.615, 0.355)
CELL_DEG = 50.0 / 111320.0
TIMEZONE = 3
DEMO_DATE = "2026-01-15"
DAY_OF_YEAR = 15
HOURS = ["0900", "1000", "1100", "1200", "1300", "1400", "1500", "1600", "1700", "1800"]
MAX_SHADOW_M = 60.0
MIN_ALT_DEG = 4.0


def solar_position(lat_deg, lon_deg, day_of_year, hour_local, tz_offset):
    lat = math.radians(lat_deg)
    b = math.radians(360.0 / 365.0 * (day_of_year - 81))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    time_correction = 4.0 * (lon_deg - 15.0 * tz_offset) + eot
    local_solar_time = hour_local + time_correction / 60.0
    hour_angle_deg = 15.0 * (local_solar_time - 12.0)
    hour_angle = math.radians(hour_angle_deg)
    decl = math.radians(23.45 * math.sin(math.radians(360.0 / 365.0 * (284 + day_of_year))))
    sin_alt = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(hour_angle)
    sin_alt = max(-1.0, min(1.0, sin_alt))
    alt = math.asin(sin_alt)
    cos_az = (math.sin(decl) - math.sin(alt) * math.sin(lat)) / (math.cos(alt) * math.cos(lat) + 1e-12)
    cos_az = max(-1.0, min(1.0, cos_az))
    az = math.acos(cos_az)
    az_deg = math.degrees(az)
    if hour_angle_deg > 0:
        az_deg = 360.0 - az_deg
    return math.degrees(alt), az_deg


def shift2d(mask, dy, dx):
    h, w = mask.shape
    out = np.zeros_like(mask)
    y_src0, y_src1 = max(0, -dy), h - max(0, dy)
    x_src0, x_src1 = max(0, -dx), w - max(0, dx)
    y_dst0, y_dst1 = max(0, dy), h - max(0, -dy)
    x_dst0, x_dst1 = max(0, dx), w - max(0, -dx)
    if y_src1 <= y_src0 or x_src1 <= x_src0:
        return out
    out[y_dst0:y_dst1, x_dst0:x_dst1] = mask[y_src0:y_src1, x_src0:x_src1]
    return out


def round_coords(coords, nd=6):
    if isinstance(coords[0], (int, float)):
        return [round(c, nd) for c in coords]
    return [round_coords(c, nd) for c in coords]


def load_buildings_with_heights():
    with open(HEIGHTS_JSON) as f:
        heights = json.load(f)
    bbox_poly = box(*BBOX)
    prepared = prep(bbox_poly)
    kept = []
    total = 0
    no_height = 0
    with open(BUILDINGS_NDJSON) as f:
        for line in f:
            total += 1
            rec = json.loads(line)
            ring = rec["ring"]
            first_lon, first_lat = ring[0]
            if not (BBOX[0] <= first_lon <= BBOX[2] and BBOX[1] <= first_lat <= BBOX[3]):
                continue
            poly = Polygon(ring)
            if not prepared.intersects(poly):
                continue
            h = heights.get(rec["id"])
            if h is None:
                no_height += 1
                continue
            kept.append((poly, float(h["height"])))
    print(f"Buildings scanned: {total}, kept in tight bbox: {len(kept)} (no-height: {no_height})", file=sys.stderr)
    return kept


def main():
    print("Loading canopy raster for grid transform...", file=sys.stderr)
    with rasterio.open(CANOPY_TIF) as src:
        transform = src.transform
        out_shape = src.read(1).shape

    print("Loading + clipping GBA buildings with real heights...", file=sys.stderr)
    buildings = load_buildings_with_heights()

    print("Writing clipped buildings GeoJSON...", file=sys.stderr)
    features = []
    for poly, h in buildings:
        geom = json.loads(json.dumps(poly.__geo_interface__))
        geom["coordinates"] = round_coords(geom["coordinates"], nd=5)
        features.append({
            "type": "Feature",
            "properties": {"height_m": round(h, 2), "data_quality": "Real data (GlobalBuildingAtlas, ESSD 2025)"},
            "geometry": geom,
        })
    with open(OUT_BUILDINGS_GEOJSON, "w") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, separators=(",", ":"))
    print(f"Wrote {len(features)} building footprints to {OUT_BUILDINGS_GEOJSON}", file=sys.stderr)

    print("Rasterizing building footprint mask + height raster...", file=sys.stderr)
    footprint_mask = rasterize(
        [(poly, 1) for poly, h in buildings], out_shape=out_shape, transform=transform, fill=0, dtype=np.uint8,
    )
    height_raster = rasterize(
        [(poly, max(1, round(h))) for poly, h in buildings],
        out_shape=out_shape, transform=transform, fill=0, dtype=np.uint8,
    )
    max_h = int(height_raster.max())
    print(f"Max building height (rounded): {max_h} m", file=sys.stderr)

    print("Recomputing building_pct in the grid...", file=sys.stderr)
    with open(GRID_GEOJSON) as f:
        grid = json.load(f)
    px_w = transform.a
    cell_px = max(1, round(CELL_DEG / px_w))
    rows, cols = out_shape
    idx = 0
    for row0 in range(0, rows, cell_px):
        row1 = min(row0 + cell_px, rows)
        for col0 in range(0, cols, cell_px):
            col1 = min(col0 + cell_px, cols)
            block = footprint_mask[row0:row1, col0:col1]
            n = block.size
            if n == 0 or idx >= len(grid["features"]):
                idx += 1
                continue
            building_pct = float(block.sum()) / n * 100.0
            props = grid["features"][idx]["properties"]
            props["building_pct"] = round(building_pct, 2)
            props["overhead_cover_pct"] = round(min(100.0, props["canopy_pct"] + building_pct), 2)
            props["data_quality"] = "Real data (Meta canopy height v1 + GlobalBuildingAtlas building heights)"
            idx += 1
    with open(GRID_GEOJSON, "w") as f:
        json.dump(grid, f, separators=(",", ":"))
    print(f"Updated building_pct for {idx} grid cells in {GRID_GEOJSON}", file=sys.stderr)

    print("Computing real hourly building-shadow grid...", file=sys.stderr)
    with rasterio.open(CANOPY_TIF) as src:
        bounds = src.bounds
    center_lat = (bounds.bottom + bounds.top) / 2.0
    center_lon = (bounds.left + bounds.right) / 2.0
    m_per_deg_lat = 111320.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))
    px_h = -transform.e
    px_w_m = px_w * m_per_deg_lon
    px_h_m = px_h * m_per_deg_lat

    height_masks = {h: (height_raster == h) for h in range(1, max_h + 1) if (height_raster == h).any()}
    print(f"{len(height_masks)} distinct building-height buckets.", file=sys.stderr)

    n_cells = len(grid["features"])
    hourly_pct_by_cell = [[0.0] * len(HOURS) for _ in range(n_cells)]

    for hi, hour_str in enumerate(HOURS):
        hour_int = int(hour_str[:2])
        alt, az = solar_position(center_lat, center_lon, DAY_OF_YEAR, hour_int, TIMEZONE)
        alt_clamped = max(alt, MIN_ALT_DEG)
        anti_az = math.radians((az + 180.0) % 360.0)
        print(f"Hour {hour_str}: alt={alt:.1f} az={az:.1f}", file=sys.stderr)

        shadow_mask = np.zeros(out_shape, dtype=bool)
        for h, mask in height_masks.items():
            length_m = min(MAX_SHADOW_M, h / math.tan(math.radians(alt_clamped)))
            dx_m = length_m * math.sin(anti_az)
            dy_m = length_m * math.cos(anti_az)
            dx_px = int(round(dx_m / px_w_m))
            dy_px = int(round(-dy_m / px_h_m))
            shadow_mask |= shift2d(mask, dy_px, dx_px)

        cell_idx = 0
        for row0 in range(0, rows, cell_px):
            row1 = min(row0 + cell_px, rows)
            for col0 in range(0, cols, cell_px):
                col1 = min(col0 + cell_px, cols)
                block = shadow_mask[row0:row1, col0:col1]
                n = block.size
                if n == 0:
                    cell_idx += 1
                    continue
                pct = float(block.sum()) / n * 100.0
                if cell_idx < n_cells:
                    hourly_pct_by_cell[cell_idx][hi] = round(pct, 2)
                cell_idx += 1

    out = {
        "hours": HOURS,
        "demo_date": DEMO_DATE,
        "timezone": "EAT (UTC+3)",
        "note": "Real per-building-height-derived shadow %, flat-ground assumption. Source: GlobalBuildingAtlas (zhu-xlab/GBA.LoD1).",
        "cells": hourly_pct_by_cell,
    }
    with open(OUT_SHADOW_JSON, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote {OUT_SHADOW_JSON}", file=sys.stderr)


if __name__ == "__main__":
    main()
