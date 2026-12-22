#!/usr/bin/env python3
"""Export a shared Landsat LST legend, three pilot images, and matched sun angles.

Inputs: original STAC item and aligned ST_B10/QA_PIXEL crops in raw/landsat_20260116/.
Outputs: data/3d/lst/overpass.json (including the three embedded pilot images).
Dependencies: NumPy, Pillow, rasterio, and build_3d_pilots.py's dependencies.
The exported raster uses a ~30 m WGS84 grid and nearest-neighbor resampling.
"""
import base64
import io
import json
import math
from datetime import datetime, timedelta, timezone

import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject

from build_3d_pilots import METERS_PER_DEGREE, RADIUS_M, ROOT, SITES

RAW = ROOT / "raw/landsat_20260116"
OUT = ROOT / "data/3d/lst"
EAT = timezone(timedelta(hours=3))
COLORS = ["#274690", "#3976b9", "#91c6df", "#f6e7a3", "#f9aa59", "#e95636", "#9d2035"]


def solar_angles(latitude, longitude, acquired):
    """NOAA fractional-year solar equations, geometric angles in degrees."""
    local = acquired.astimezone(EAT)
    hour = local.hour + local.minute / 60 + (local.second + local.microsecond / 1e6) / 3600
    days = (local.date().replace(month=12, day=31) - local.date().replace(month=1, day=1)).days + 1
    gamma = 2 * math.pi / days * (local.timetuple().tm_yday - 1 + (hour - 12) / 24)
    c, s = math.cos, math.sin
    equation = 229.18 * (.000075 + .001868*c(gamma) - .032077*s(gamma)
                         - .014615*c(2*gamma) - .040849*s(2*gamma))
    declination = (.006918 - .399912*c(gamma) + .070257*s(gamma)
                   - .006758*c(2*gamma) + .000907*s(2*gamma)
                   - .002697*c(3*gamma) + .00148*s(3*gamma))
    lat = math.radians(latitude)
    angle = math.radians((hour * 60 + equation + 4 * longitude - 180) / 4 - 180)
    altitude = math.asin(s(lat)*s(declination) + c(lat)*c(declination)*c(angle))
    azimuth = math.atan2(s(angle), c(angle)*s(lat) - math.tan(declination)*c(lat))
    return [math.degrees(altitude), (math.degrees(azimuth) + 180) % 360]


def pilot_temperature(source, qa, longitude, latitude, band):
    meters_lon = METERS_PER_DEGREE * math.cos(math.radians(latitude))
    lon_radius, lat_radius = RADIUS_M / meters_lon, RADIUS_M / METERS_PER_DEGREE
    west, south, east, north = (
        longitude - lon_radius, latitude - lat_radius, longitude + lon_radius, latitude + lat_radius,
    )
    size = round(2 * RADIUS_M / 30)
    transform = from_bounds(west, south, east, north, size, size)
    encoded = source.read(1)
    # Bits 0–5: fill, dilated cloud, cirrus, cloud, cloud shadow, snow.
    clear = (qa.read(1) & 0b111111) == 0
    celsius = np.where(clear & (encoded != source.nodata),
                       encoded * band["scale"] + band["offset"] - 273.15, np.nan)
    temperatures = np.full((size, size), np.nan, dtype=np.float32)
    reproject(celsius, temperatures, src_transform=source.transform, src_crs=source.crs,
              src_nodata=np.nan, dst_transform=transform, dst_crs="EPSG:4326",
              dst_nodata=np.nan, resampling=Resampling.nearest)
    y, x = np.ogrid[:size, :size]
    inside = np.hypot(x + .5 - size / 2, y + .5 - size / 2) <= size / 2
    valid = inside & np.isfinite(temperatures)
    clear_on_map = np.zeros((size, size), dtype=np.uint8)
    reproject(clear.astype(np.uint8), clear_on_map, src_transform=source.transform, src_crs=source.crs,
              dst_transform=transform, dst_crs="EPSG:4326", resampling=Resampling.nearest)
    coverage = int(valid.sum()) / int(inside.sum())
    clear_fraction = int(clear_on_map[inside].sum()) / int(inside.sum())
    return temperatures, valid, coverage, clear_fraction, [[west, north], [east, north], [east, south], [west, south]]


def write_overpass(scenes, acquired, metadata, output):
    low = min(float(values[valid].min()) for values, valid, *_ in scenes.values())
    high = max(float(values[valid].max()) for values, valid, *_ in scenes.values())
    step = max(1, math.ceil((high - math.floor(low)) / len(COLORS)))
    edges = [math.floor(low) + i * step for i in range(len(COLORS) + 1)]
    palette = np.array([tuple(bytes.fromhex(color[1:])) + (255,) for color in COLORS], dtype=np.uint8)
    metadata.update({
        "acquired_eat": acquired.astimezone(EAT).isoformat(),
        "edges_c": edges,
        "colors": COLORS,
        "sites": {},
    })
    output.parent.mkdir(parents=True, exist_ok=True)
    for key, (values, valid, coverage, clear_fraction, corners) in scenes.items():
        colors = np.zeros((*values.shape, 4), dtype=np.uint8)
        colors[valid] = palette[np.digitize(values[valid], edges[1:-1])]
        png = io.BytesIO()
        texture_size = colors.shape[0] * max(1, 500 // colors.shape[0])
        texture = Image.fromarray(colors).resize((texture_size, texture_size), Image.Resampling.NEAREST)
        texture.save(png, format="PNG")
        longitude, latitude = SITES[key]
        metadata["sites"][key] = {
            "coordinates": corners,
            "image": "data:image/png;base64," + base64.b64encode(png.getvalue()).decode("ascii"),
            "clear_pct": round(100 * clear_fraction, 1),
            "valid_pct": round(100 * coverage, 1),
            "range_c": [round(float(values[valid].min()), 1), round(float(values[valid].max()), 1)],
            "sun": solar_angles(latitude, longitude, acquired),
        }
        print(f"{key}: {coverage:.1%} valid, {clear_fraction:.1%} clear")
    output.write_text(json.dumps(metadata, indent=2) + "\n")


def main():
    item = json.loads((RAW / "item.json").read_text())
    acquired = datetime.fromisoformat(item["properties"]["datetime"].replace("Z", "+00:00"))
    band = item["assets"]["lwir11"]["raster:bands"][0]
    with rasterio.open(RAW / "ST_B10.tif") as source, rasterio.open(RAW / "QA_PIXEL.tif") as qa:
        if (source.crs, source.transform, source.shape) != (qa.crs, qa.transform, qa.shape):
            raise ValueError("Landsat temperature and QA grids must align")
        scenes = {key: pilot_temperature(source, qa, *center, band) for key, center in SITES.items()}
    metadata = {
        "scene_id": item["id"],
        "acquired_utc": item["properties"]["datetime"],
        "acquired_eat": acquired.astimezone(EAT).isoformat(),
        "scene_cloud_pct": item["properties"]["eo:cloud_cover"],
        "source": next(link["href"] for link in item["links"] if link["rel"] == "self"),
    }
    metadata.update({"product": "USGS Landsat 9", "thermal_resolution_m": 100})
    write_overpass(scenes, acquired, metadata, OUT / "overpass.json")


if __name__ == "__main__":
    main()
