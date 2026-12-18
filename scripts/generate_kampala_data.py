#!/usr/bin/env python3
"""Generate illustrative demo GeoJSON data for the Kampala Park Shade Explorer.

ALL numeric shade/heat-risk values and shadow polygons here are SYNTHETIC
placeholders, not measurements of real tree canopy, building footprints or
heights in Kampala. Solar altitude/azimuth are computed from a standard
NOAA-style formula for the real park coordinates and are the only
"real" quantities used; they drive the direction/length of the illustrative
shadow shapes so the demo behaves plausibly through the day.

Run: python3 generate_kampala_data.py
Outputs into ../data/ relative to this script's assumed location
(Uganda demo/scripts/generate_kampala_data.py -> Uganda demo/data/).
"""
import json
import math
import os
import random

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

TIMEZONE = 3  # EAT, UTC+3
DEMO_DATE = "2026-01-15"  # illustrative dry-season date used for the sun-position demo
DAY_OF_YEAR = 15  # Jan 15

HOURS = ["0900", "1000", "1100", "1200", "1300", "1400", "1500", "1600", "1700", "1800"]

PARKS = [
    {
        "park_id": 1,
        "park_name": "Centenary Park",
        "lat": 0.31821,
        "lon": 32.59397,
        "source_url": "https://mapcarta.com/W116488353",
        "source_note": "Mapcarta / OSM way 116488353",
        "canopy_baseline": 38.0,  # assumed, not measured
    },
    {
        "park_id": 2,
        "park_name": "City Square",
        "lat": 0.31480,
        "lon": 32.57879,
        "source_url": "https://mapcarta.com/W198712090",
        "source_note": "Mapcarta / OSM way 198712090",
        "canopy_baseline": 14.0,
    },
    {
        "park_id": 3,
        "park_name": "Constitution Square",
        "lat": 0.31538,
        "lon": 32.57920,
        "source_url": "https://www.openstreetmap.org/way/198712119",
        "source_note": "Pacer / OSM way 198712119 (overlaps City Square in some sources)",
        "canopy_baseline": 12.0,
    },
    {
        "park_id": 4,
        "park_name": "Kololo Gardens",
        "lat": 0.34029,
        "lon": 32.59269,
        "source_url": "https://mapcarta.com/W335664053",
        "source_note": "Mapcarta / OSM way 335664053",
        "canopy_baseline": 22.0,
    },
]

PARK_RADIUS_M = 70  # illustrative placeholder park footprint radius (not a real boundary)


def solar_position(lat_deg, lon_deg, day_of_year, hour_local, tz_offset):
    """Return (altitude_deg, azimuth_deg) using a standard NOAA-style approximation."""
    lat = math.radians(lat_deg)
    b = math.radians(360.0 / 365.0 * (day_of_year - 81))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)  # minutes
    time_correction = 4.0 * (lon_deg - 15.0 * tz_offset) + eot  # minutes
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


def meters_to_degrees(lat_deg):
    m_per_deg_lat = 111320.0
    m_per_deg_lon = 111320.0 * math.cos(math.radians(lat_deg))
    return m_per_deg_lat, m_per_deg_lon


def circle_polygon(lat, lon, radius_m, n=24):
    m_lat, m_lon = meters_to_degrees(lat)
    coords = []
    for i in range(n + 1):
        theta = 2 * math.pi * i / n
        dx_m = radius_m * math.cos(theta)
        dy_m = radius_m * math.sin(theta)
        coords.append([lon + dx_m / m_lon, lat + dy_m / m_lat])
    return coords


def shadow_ellipse_polygon(lat, lon, length_m, width_m, azimuth_deg, n=20):
    """Ellipse pointing away from the sun (anti-solar azimuth), one end anchored near the park centre."""
    anti_az = math.radians((azimuth_deg + 180.0) % 360.0)
    m_lat, m_lon = meters_to_degrees(lat)
    # centre offset halfway along the shadow so the near edge sits at the park centre
    cx_m = (length_m / 2.0) * math.sin(anti_az)
    cy_m = (length_m / 2.0) * math.cos(anti_az)
    coords = []
    for i in range(n + 1):
        theta = 2 * math.pi * i / n
        local_x = (length_m / 2.0) * math.cos(theta)
        local_y = (width_m / 2.0) * math.sin(theta)
        # rotate so the major axis points along anti_az
        rot_x = local_x * math.sin(anti_az) - local_y * math.cos(anti_az)
        rot_y = local_x * math.cos(anti_az) + local_y * math.sin(anti_az)
        dx_m = cx_m + rot_x
        dy_m = cy_m + rot_y
        coords.append([lon + dx_m / m_lon, lat + dy_m / m_lat])
    return coords


def shade_pct_for(canopy_baseline, shadow_len_m, seed_offset):
    rng = random.Random(seed_offset)
    jitter = rng.uniform(-2.0, 2.0)
    shadow_contrib = min(26.0, shadow_len_m / 4.0)
    pct = canopy_baseline * 0.55 + shadow_contrib + jitter
    return max(3.0, min(96.0, pct))


def risk_class(value):
    if value <= 20:
        return 1
    if value <= 40:
        return 2
    if value <= 60:
        return 3
    if value <= 80:
        return 4
    return 5


def main():
    hour_ints = [int(h[:2]) for h in HOURS]
    per_park_hourly = {p["park_id"]: {} for p in PARKS}

    shadow_features_by_hour = {h: [] for h in HOURS}

    for park in PARKS:
        for hour_str, hour_int in zip(HOURS, hour_ints):
            alt, az = solar_position(park["lat"], park["lon"], DAY_OF_YEAR, hour_int, TIMEZONE)
            alt_clamped = max(alt, 4.0)  # avoid absurd lengths near the horizon
            assumed_height_m = 9.0
            shadow_len_m = assumed_height_m / math.tan(math.radians(alt_clamped))
            shadow_len_m = max(6.0, min(55.0, shadow_len_m))
            shade_pct = shade_pct_for(park["canopy_baseline"], shadow_len_m, park["park_id"] * 100 + hour_int)
            per_park_hourly[park["park_id"]][hour_str] = {
                "alt": alt,
                "az": az,
                "shadow_len_m": shadow_len_m,
                "shade_pct": shade_pct,
            }

            coords = shadow_ellipse_polygon(park["lat"], park["lon"], shadow_len_m, 18.0, az)
            shadow_features_by_hour[hour_str].append({
                "type": "Feature",
                "properties": {
                    "park_id": park["park_id"],
                    "park_name": park["park_name"],
                    "scenario": f"{DEMO_DATE} {hour_str[:2]}:00 EAT",
                    "solar_alt": alt,
                    "solar_az": az,
                    "display_method": "Illustrative demo data: synthetic shade shape (assumed 9 m obstacle height), not measured building/tree geometry",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [coords],
                },
            })

    # Write shadow files
    for hour_str in HOURS:
        fc = {
            "type": "FeatureCollection",
            "name": f"shadows_{hour_str}",
            "features": shadow_features_by_hour[hour_str],
        }
        with open(os.path.join(OUT_DIR, f"shadows_{hour_str}.geojson"), "w") as f:
            json.dump(fc, f)

    # Build park polygons + properties
    morning_hours = ["0900", "1000"]
    afternoon_hours = ["1400", "1500", "1600"]

    park_rows = []
    for park in PARKS:
        hourly = per_park_hourly[park["park_id"]]
        morn_shade = sum(hourly[h]["shade_pct"] for h in morning_hours) / len(morning_hours)
        aft_shade = sum(hourly[h]["shade_pct"] for h in afternoon_hours) / len(afternoon_hours)
        morn_risk = max(0.0, min(100.0, 100.0 - morn_shade))
        aft_risk = max(0.0, min(100.0, 100.0 - aft_shade))
        park_rows.append({
            "park": park,
            "morn_shade": morn_shade,
            "aft_shade": aft_shade,
            "morn_risk": morn_risk,
            "aft_risk": aft_risk,
        })

    morn_ranked = sorted(park_rows, key=lambda r: -r["morn_risk"])
    aft_ranked = sorted(park_rows, key=lambda r: -r["aft_risk"])
    morn_rank_map = {row["park"]["park_id"]: i + 1 for i, row in enumerate(morn_ranked)}
    aft_rank_map = {row["park"]["park_id"]: i + 1 for i, row in enumerate(aft_ranked)}

    features = []
    for row in park_rows:
        park = row["park"]
        coords = circle_polygon(park["lat"], park["lon"], PARK_RADIUS_M)
        features.append({
            "type": "Feature",
            "properties": {
                "park_id": park["park_id"],
                "park_name": park["park_name"],
                "source_url": park["source_url"],
                "source_note": park["source_note"],
                "data_quality": "Illustrative demo data",
                "morn_shade": row["morn_shade"],
                "morn_unshade": 100.0 - row["morn_shade"],
                "morn_risk": row["morn_risk"],
                "morn_rank": morn_rank_map[park["park_id"]],
                "morn_class": risk_class(row["morn_risk"]),
                "aft_shade": row["aft_shade"],
                "aft_unshade": 100.0 - row["aft_shade"],
                "aft_risk": row["aft_risk"],
                "aft_rank": aft_rank_map[park["park_id"]],
                "aft_class": risk_class(row["aft_risk"]),
                "tree_pct_assumed": park["canopy_baseline"],
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords],
            },
        })

    parks_fc = {
        "type": "FeatureCollection",
        "name": "kampala_parks_demo",
        "features": features,
    }
    with open(os.path.join(OUT_DIR, "parks.geojson"), "w") as f:
        json.dump(parks_fc, f, indent=None)

    # CSV export for the download link
    csv_lines = [
        "park_id,park_name,source_url,data_quality,morn_shade_pct,morn_risk,morn_rank,"
        "aft_shade_pct,aft_risk,aft_rank,tree_pct_assumed"
    ]
    for row in park_rows:
        park = row["park"]
        csv_lines.append(",".join([
            str(park["park_id"]),
            f'"{park["park_name"]}"',
            park["source_url"],
            "Illustrative demo data",
            f"{row['morn_shade']:.1f}",
            f"{row['morn_risk']:.1f}",
            str(morn_rank_map[park["park_id"]]),
            f"{row['aft_shade']:.1f}",
            f"{row['aft_risk']:.1f}",
            str(aft_rank_map[park["park_id"]]),
            f"{park['canopy_baseline']:.1f}",
        ]))
    with open(os.path.join(OUT_DIR, "..", "downloads", "kampala_park_shade_demo.csv"), "w") as f:
        f.write("\n".join(csv_lines) + "\n")

    print("Wrote parks.geojson, shadow hourly files, and demo CSV.")
    for row in park_rows:
        p = row["park"]
        print(f"{p['park_name']}: morn_risk={row['morn_risk']:.1f} aft_risk={row['aft_risk']:.1f}")


if __name__ == "__main__":
    main()
