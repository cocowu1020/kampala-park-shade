#!/usr/bin/env python3
"""Generate the 25 February ECOSTRESS overlay and a quality-coverage audit.

Inputs: aligned 70 m LST, cloud and QC GeoTIFFs in raw/, EPSG:32636.
Output: data/3d/lst/ecostress.json, using nearest-neighbor display reprojection.
Requires NumPy, rasterio and the shared Landsat overlay export dependencies.
"""
from datetime import datetime

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject, transform
from rasterio.transform import from_bounds
from rasterio.windows import Window

from build_pilot_lst import METERS_PER_DEGREE, OUT, RADIUS_M, ROOT, SITES, write_overpass

GRANULE = "ECOv002_L2T_LSTE_43322_018_36NVF_20260225T081958_0713_01"
START = datetime.fromisoformat("2026-02-25T08:19:58.125000+00:00")
END = datetime.fromisoformat("2026-02-25T08:20:50.094000+00:00")


def sample_pilot(lst, cloud, quality, longitude, latitude):
    x, y = transform("EPSG:4326", lst.crs, [longitude], [latitude])
    row, col = lst.index(x[0], y[0])
    window = Window(col - 10, row - 10, 21, 21)
    src_transform = lst.window_transform(window)
    kelvin = lst.read(1, window=window)
    clear = cloud.read(1, window=window) == 0
    best_quality = (quality.read(1, window=window) & 0b11) == 0
    celsius = np.where(clear & best_quality & np.isfinite(kelvin) & (kelvin > 0),
                       kelvin - 273.15, np.nan)
    rows, cols = np.indices(kelvin.shape)
    pixel_x, pixel_y = src_transform * (cols + .5, rows + .5)
    inside = np.hypot(pixel_x - x[0], pixel_y - y[0]) <= RADIUS_M
    native_valid = int(np.count_nonzero(inside & np.isfinite(celsius)))
    native_total = int(inside.sum())
    clear_fraction = int(np.count_nonzero(inside & clear)) / native_total
    print(f"  {native_valid}/{native_total} native pixels with best-quality LST")

    # A fine display grid preserves the original square-pixel edges after reprojection.
    lon_radius = RADIUS_M / (METERS_PER_DEGREE * np.cos(np.radians(latitude)))
    lat_radius = RADIUS_M / METERS_PER_DEGREE
    west, south, east, north = (
        longitude - lon_radius, latitude - lat_radius, longitude + lon_radius, latitude + lat_radius,
    )
    size = 200
    display = np.full((size, size), np.nan, dtype=np.float32)
    reproject(celsius, display, src_transform=src_transform, src_crs=lst.crs,
              src_nodata=np.nan, dst_transform=from_bounds(west, south, east, north, size, size),
              dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.nearest)
    rows, cols = np.ogrid[:size, :size]
    within = np.hypot(cols + .5 - size / 2, rows + .5 - size / 2) <= size / 2
    return (display, within & np.isfinite(display), native_valid / native_total, clear_fraction,
            [[west, north], [east, north], [east, south], [west, south]])


def main():
    # The granule supplies a time interval and no per-pixel time in the downloaded TIFFs.
    acquired = START + (END - START) / 2
    paths = [ROOT / "raw" / f"{GRANULE}_{band}.tif" for band in ("LST", "cloud", "QC")]
    with rasterio.open(paths[0]) as lst, rasterio.open(paths[1]) as cloud, rasterio.open(paths[2]) as quality:
        grids = {(src.crs, src.transform, src.shape) for src in (lst, cloud, quality)}
        if len(grids) != 1 or lst.crs.to_epsg() != 32636:
            raise ValueError("ECOSTRESS bands must share the source UTM Zone 36N grid")
        scenes = {}
        for key, center in SITES.items():
            print(key)
            scenes[key] = sample_pilot(lst, cloud, quality, *center)
    metadata = {
        "scene_id": GRANULE,
        "product": "NASA ECOSTRESS",
        "thermal_resolution_m": 70,
        "acquired_utc": acquired.isoformat(),
        "acquisition_start": START.isoformat(),
        "acquisition_end": END.isoformat(),
        "time_note": "granule midpoint",
        "source": "https://cmr.earthdata.nasa.gov/search/granules.json?concept_id=G4063186461-LPCLOUD",
    }
    write_overpass(scenes, acquired, metadata, OUT / "ecostress.json")


if __name__ == "__main__":
    main()
