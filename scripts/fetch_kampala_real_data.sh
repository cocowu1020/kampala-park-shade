#!/usr/bin/env bash
# Fetch real, public Kampala Central Division datasets:
#   - Meta/WRI global canopy height v1 (1 m, from the dataforgood-fb-data
#     public S3 bucket) -> cropped GeoTIFF in raw/
#   - Microsoft Global ML Building Footprints (quadkey 122323332, which
#     covers greater Kampala) -> raw .csv.gz (geojsonl) in raw/
#
# Requires: curl, gdalwarp (GDAL). No API keys or Google Earth Engine needed.
#
# The Kampala quadkey (122323332) was derived by converting the Kampala
# Central Division bbox (see BBOX below) to a Bing/Microsoft tile quadkey
# at zoom 9 — see the comment in process_kampala_shade.py.
#
# Re-run anytime to refresh raw/ from source; outputs are not committed
# raw (the building footprint file is ~110 MB, over GitHub's comfortable
# file-size range) — only the cropped, clipped results in data/ are.

set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p raw

BBOX_W=32.555
BBOX_S=0.295
BBOX_E=32.615
BBOX_N=0.355

CANOPY_URL="https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/122323332.tif"
BUILDINGS_LINKS_URL="https://bfppub.blob.core.windows.net/%24web/2026-11-12/dataset-links.csv"

echo "== Cropping canopy height (Meta/WRI v1, quadkey 122323332) =="
export GDAL_HTTP_UNSAFESSL=YES
gdalwarp -t_srs EPSG:4326 \
  -te "$BBOX_W" "$BBOX_S" "$BBOX_E" "$BBOX_N" -te_srs EPSG:4326 \
  -r near \
  -co COMPRESS=DEFLATE -co PREDICTOR=2 -co TILED=YES \
  -overwrite \
  "/vsicurl/${CANOPY_URL}" \
  raw/kampala_central_canopy_height.tif

echo "== Looking up the Microsoft Building Footprints download URL for quadkey 122323332 =="
curl -sL --max-time 60 "$BUILDINGS_LINKS_URL" -o raw/_ms_dataset_links.csv
BUILD_URL=$(grep "^Uganda,122323332," raw/_ms_dataset_links.csv | cut -d, -f3)
if [ -z "$BUILD_URL" ]; then
  echo "Could not find the Uganda/122323332 row in dataset-links.csv — Microsoft may have"
  echo "repartitioned tiles since this script was written. Open $BUILDINGS_LINKS_URL and"
  echo "find the current URL for RegionName=Uganda quadkey=122323332 manually." >&2
  exit 1
fi
rm -f raw/_ms_dataset_links.csv

echo "== Downloading building footprints (~100+ MB, Uganda tile 122323332) =="
curl -sL --max-time 300 "$BUILD_URL" -o raw/buildings_122323332.csv.gz

echo "Done. Now run: python3 scripts/process_kampala_shade.py"
