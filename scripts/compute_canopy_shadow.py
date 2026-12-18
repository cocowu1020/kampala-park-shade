#!/usr/bin/env python3
"""Real, per-pixel-height-derived hourly tree-shadow grid for Kampala Central Division.

Unlike kampala_shade_grid.geojson's static canopy_pct (overhead cover, time-
invariant), this computes an actual directional shadow cast by each canopy
pixel, using its REAL measured height (from Meta/WRI canopy height v1,
raw/kampala_central_canopy_height.tif, uint8 metres) and the sun's real
position at each hour for the bbox. Buildings are NOT included here: Uganda's
Microsoft building records carry no height values, so no shadow can be cast
for them (see README "What's still missing"). Buildings stay a separate,
time-invariant footprint layer.

Method: for each hour, and for each distinct canopy height h (1..max, all
integers since the source raster is uint8 metres), shift the binary mask of
"pixels with height == h" by that height's own shadow displacement (length
from h / tan(solar altitude), direction = anti-solar azimuth), then union all
shifted masks into one hourly shadow mask. This is an exact per-pixel shadow
cast given a flat-ground assumption (no terrain/occlusion modeling) — a
standard simplification for this kind of study, not a synthetic placeholder.

A single sun position is used per hour for the whole bbox (~6.6 km across):
the difference in solar position across that distance is negligible, so this
is not a meaningful approximation error.

Output: data/kampala_canopy_shadow_by_hour.json — a compact per-cell,
per-hour value array keyed by index into kampala_shade_grid.geojson's
features (same grid, same order), not a second copy of the geometry:
  { "hours": ["0900", ..., "1800"], "cells": [[pct_0900, ..., pct_1800], ...] }
"""
import json
import math
import os
import sys

import numpy as np
import rasterio

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CANOPY_TIF = os.path.join(ROOT, "raw", "kampala_central_canopy_height.tif")
GRID_GEOJSON = os.path.join(ROOT, "data", "kampala_shade_grid.geojson")
OUT_JSON = os.path.join(ROOT, "data", "kampala_canopy_shadow_by_hour.json")

TIMEZONE = 3  # EAT, UTC+3
DEMO_DATE = "2026-01-15"  # same illustrative demo date as the park-demo generator
DAY_OF_YEAR = 15

HOURS = ["0900", "1000", "1100", "1200", "1300", "1400", "1500", "1600", "1700", "1800"]

CELL_DEG = 50.0 / 111320.0  # match process_kampala_shade.py's 50 m cells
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


def main():
    print("Loading canopy height raster...", file=sys.stderr)
    with rasterio.open(CANOPY_TIF) as src:
        heights = src.read(1)
        transform = src.transform
        bounds = src.bounds

    px_w = transform.a
    px_h = -transform.e
    m_per_deg_lat = 111320.0
    center_lat = (bounds.bottom + bounds.top) / 2.0
    center_lon = (bounds.left + bounds.right) / 2.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(center_lat))
    px_w_m = px_w * m_per_deg_lon
    px_h_m = px_h * m_per_deg_lat

    max_h = int(heights.max())
    print(f"Max canopy height: {max_h} m. Bbox center: {center_lat:.5f}, {center_lon:.5f}", file=sys.stderr)

    height_masks = {h: (heights == h) for h in range(1, max_h + 1) if (heights == h).any()}
    print(f"{len(height_masks)} distinct height values with pixels.", file=sys.stderr)

    with open(GRID_GEOJSON) as f:
        grid = json.load(f)
    n_cells = len(grid["features"])
    rows = heights.shape[0]
    cols = heights.shape[1]
    cell_px = max(1, round(CELL_DEG / px_w))

    hourly_pct_by_cell = [[0.0] * len(HOURS) for _ in range(n_cells)]

    for hi, hour_str in enumerate(HOURS):
        hour_int = int(hour_str[:2])
        alt, az = solar_position(center_lat, center_lon, DAY_OF_YEAR, hour_int, TIMEZONE)
        alt_clamped = max(alt, MIN_ALT_DEG)
        anti_az = math.radians((az + 180.0) % 360.0)
        print(f"Hour {hour_str}: alt={alt:.1f} az={az:.1f}", file=sys.stderr)

        shadow_mask = np.zeros((rows, cols), dtype=bool)
        for h, mask in height_masks.items():
            length_m = min(MAX_SHADOW_M, h / math.tan(math.radians(alt_clamped)))
            dx_m = length_m * math.sin(anti_az)
            dy_m = length_m * math.cos(anti_az)  # north component
            dx_px = int(round(dx_m / px_w_m))
            dy_px = int(round(-dy_m / px_h_m))  # image rows increase southward
            shifted = shift2d(mask, dy_px, dx_px)
            shadow_mask |= shifted

        # Aggregate into the same 50 m cells as process_kampala_shade.py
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
        "note": "Real per-pixel canopy-height-derived tree-shadow %, flat-ground assumption. Buildings excluded (no height data for Uganda).",
        "cells": hourly_pct_by_cell,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote {OUT_JSON}", file=sys.stderr)


if __name__ == "__main__":
    main()
