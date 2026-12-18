#!/usr/bin/env python3
"""Stream-filter GlobalBuildingAtlas's Africa mega-tile for Kampala Central Division.

GBA.LoD1 (https://huggingface.co/datasets/zhu-xlab/GBA.LoD1) gives real,
machine-learning-estimated per-building heights with apparent coverage for
Uganda (unlike Microsoft Global ML Building Footprints, whose height field is
null everywhere in Uganda — no Vexcel/Maxar stereo imagery there yet). The
tile covering Kampala (Polygon/africa/e030_n05_e035_n00.geojson, ~9.1 GB; and
the matching LoD1/africa/e030_n05_e035_n00.json height table, ~2.2 GB) has no
finer spatial sub-tiling and its features are NOT geographically sorted
(sampled "region" values at 5/10/...95% through the Polygon file came back
UGA/COD/KEN/UGA/UGA/UGA/KEN/KEN/UGA/UGA/UGA — scattered, not clustered), so
there is no way to bisect to just our bbox: this does a full streaming pass
over both files, keeping only matching UGA-region features inside the bbox.

Each feature is one line of the Polygon file's features array (confirmed by
inspection), letting this filter line-by-line without ever holding the whole
9+ GB file in memory. The LoD1 height file is one flat JSON object (not
newline-delimited) so it's filtered differently: its keys end in the region
code ("...UGA"), so we keep only those and only looking up an id already
known to be in-bbox from the Polygon pass is memory-light enough (tens of
thousands of ids, not millions).

Geometry is in EPSG:3857; converted to EPSG:4326 here with closed-form Web
Mercator inverse (no pyproj dependency).
"""
import json
import math
import os
import sys
import time

import requests

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAW_DIR = os.path.join(ROOT, "raw")
POLY_URL = "https://huggingface.co/datasets/zhu-xlab/GBA.LoD1/resolve/main/Polygon/africa/e030_n05_e035_n00.geojson"
HEIGHT_URL = "https://huggingface.co/datasets/zhu-xlab/GBA.LoD1/resolve/main/LoD1/africa/e030_n05_e035_n00.json"

OUT_BUILDINGS = os.path.join(RAW_DIR, "gba_kampala_buildings.ndjson")
OUT_HEIGHTS = os.path.join(RAW_DIR, "gba_kampala_heights.json")

# A bit more generous than the grid bbox so buildings straddling the edge
# aren't clipped oddly; the grid build step clips to the exact bbox.
BBOX = (32.45, 0.15, 32.75, 0.50)  # lon_min, lat_min, lon_max, lat_max
R = 6378137.0


def merc_to_lonlat(x, y):
    lon = (x / R) * (180.0 / math.pi)
    lat = (2.0 * math.atan(math.exp(y / R)) - math.pi / 2.0) * (180.0 / math.pi)
    return lon, lat


def bbox_m():
    def lonlat_to_merc(lon, lat):
        x = lon * (math.pi / 180.0) * R
        y = math.log(math.tan(math.pi / 4.0 + lat * (math.pi / 360.0))) * R
        return x, y
    x0, y0 = lonlat_to_merc(BBOX[0], BBOX[1])
    x1, y1 = lonlat_to_merc(BBOX[2], BBOX[3])
    return x0, y0, x1, y1


def fetch_buildings():
    x0, y0, x1, y1 = bbox_m()
    print(f"Scanning Polygon tile for bbox in EPSG:3857: ({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f})", file=sys.stderr)
    kept = 0
    scanned = 0
    t0 = time.time()
    with requests.get(POLY_URL, stream=True) as resp:
        resp.raise_for_status()
        with open(OUT_BUILDINGS, "w") as out:
            buf = b""
            for chunk in resp.iter_content(chunk_size=1 << 20):
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    text = line.strip().rstrip(b",").decode("utf-8", "ignore")
                    if not text.startswith('{ "type": "Feature"'):
                        continue
                    scanned += 1
                    if '"region": "UGA"' not in text:
                        continue
                    try:
                        feature = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    coords = feature["geometry"]["coordinates"][0]
                    # cheap bbox test on raw mercator coords before reprojecting
                    xs = [c[0] for c in coords]
                    ys = [c[1] for c in coords]
                    if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
                        continue
                    ring = [list(merc_to_lonlat(c[0], c[1])) for c in coords]
                    rec = {"id": feature["properties"]["source"] + feature["properties"]["id"] + feature["properties"]["region"], "ring": ring}
                    out.write(json.dumps(rec) + "\n")
                    kept += 1
                    if kept % 500 == 0:
                        elapsed = time.time() - t0
                        print(f"  kept {kept} (scanned {scanned}, {elapsed:.0f}s elapsed)", file=sys.stderr)
    print(f"Done. Scanned {scanned} features, kept {kept} in bbox. Wrote {OUT_BUILDINGS}", file=sys.stderr)


def fetch_heights():
    print("Loading kept building ids...", file=sys.stderr)
    wanted_ids = set()
    with open(OUT_BUILDINGS) as f:
        for line in f:
            wanted_ids.add(json.loads(line)["id"])
    print(f"{len(wanted_ids)} ids to match against the height table.", file=sys.stderr)

    try:
        import ijson
    except ImportError:
        print("ijson not installed; run: pip install ijson", file=sys.stderr)
        raise

    heights = {}
    t0 = time.time()
    n = 0
    with requests.get(HEIGHT_URL, stream=True) as resp:
        resp.raise_for_status()
        resp.raw.decode_content = True
        for key, value in ijson.kvitems(resp.raw, "", use_float=True):
            n += 1
            if key in wanted_ids:
                heights[key] = value
            if n % 2_000_000 == 0:
                elapsed = time.time() - t0
                print(f"  scanned {n} height entries, matched {len(heights)}, {elapsed:.0f}s elapsed", file=sys.stderr)
    with open(OUT_HEIGHTS, "w") as f:
        json.dump(heights, f)
    print(f"Done. Scanned {n} height entries, matched {len(heights)}. Wrote {OUT_HEIGHTS}", file=sys.stderr)


if __name__ == "__main__":
    os.makedirs(RAW_DIR, exist_ok=True)
    fetch_buildings()
    fetch_heights()
