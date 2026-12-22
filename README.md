# Kampala Shade Explorer

A standalone static web map of Kampala Central Division with two distinct
layers, built as a first version of the Kampala counterpart to the
[Tainan Park Shade Explorer](https://cocowu1020.github.io/tainan-park-shade/):

1. **Residential shade grid (real data).** A 50 m grid over the whole Central
   Division bbox, built from two real, public datasets: Meta/WRI global
   canopy height and GlobalBuildingAtlas real per-building heights (see
   "Why GlobalBuildingAtlas, not Microsoft" below). Every value in this
   layer — tree canopy %, building footprint %, tree-shadow %, building-
   shadow % — is a genuine measurement or a real physics-based simulation,
   not a synthetic placeholder. This followed a scope change from the
   original 4-park comparison: Kampala Central Division has few formal
   parks, so a residential overhead-shade grid is more useful than ranking
   a handful of parks against each other. The grid lets you view **tree
   canopy** or **buildings** (static overhead presence), **tree shadow** or
   **building shadow by hour** (a real sun-angle shadow cast from each
   tree's/building's own measured height — both genuinely vary morning to
   afternoon), or **combined** (tree shadow + building shadow by hour).
2. **Illustrative 4-park demo.** The original first-version deliverable —
   4 demo park points with a morning/afternoon toggle and hourly shade
   shapes. **Every value in this layer is synthetic** (see "How the
   illustrative data was generated" below) because Kampala has no real
   tree-canopy-at-park-level, building-height, or shadow dataset. The UI,
   legend, popups and CSV download all say "illustrative" wherever a
   synthetic value is shown.

The two layers are visually and textually distinguished throughout — the
on-map banner, section headers, legends, and popups all say which tier a
given number belongs to.

## Run locally

From this folder:

```bash
python3 -m http.server 8000
```

Then open `http://localhost:8000/index.html`. The page only needs a plain
static file server (no build step) because it loads `data/*.geojson` with
`fetch()`, which most browsers block on a bare `file://` URL.

Network dependency: the page loads Leaflet and MapLibre GL JS (JS/CSS) from
`unpkg.com` and basemap tiles from `server.arcgisonline.com` (Esri) — the
MapLibre load only matters if the "3D shadows" toggle is used. Everything
else — `index.html`, `styles.css`, `app.js`, and everything in `data/` and
`downloads/` — is served from this folder; no other third-party service is
called.

## Deploying to GitHub Pages

Live demo: **https://cocowu1020.github.io/kampala-park-shade/**

This folder's contents are pushed to
[github.com/cocowu1020/kampala-park-shade](https://github.com/cocowu1020/kampala-park-shade)
(`main` branch, repo root), matching the Tainan demo's one-repo-per-site
pattern, with GitHub Pages serving directly from that branch/path. To
redeploy after local changes:

```bash
git add -A
git commit -m "describe the change"
git push
```

Pages rebuilds automatically a short while after each push to `main`.

## Park points used in this demo

| Park | Lat | Lon | Source |
| --- | ---: | ---: | --- |
| Centenary Park | 0.31821 | 32.59397 | [Mapcarta / OSM way 116488353](https://mapcarta.com/W116488353) |
| City Square | 0.31480 | 32.57879 | [Mapcarta / OSM way 198712090](https://mapcarta.com/W198712090) |
| Constitution Square | 0.31538 | 32.57920 | [Pacer](https://www.mypacer.com/parks/207266/constitution-square-kampala) · [OSM way 198712119](https://www.openstreetmap.org/way/198712119) |
| Kololo Gardens | 0.34029 | 32.59269 | [Mapcarta / OSM way 335664053](https://mapcarta.com/W335664053) |

City Square and Constitution Square overlap in some sources (see the handoff
note `Kampala_交接清單.md`). Both OSM features are kept as separate,
independently clickable polygons in this first version; their boundaries,
official naming, and possible double-counting still need to be checked
before any real analysis.

## Residential shade grid: sources and method (real data)

**Study area.** A bounding box approximating Kampala Central Division —
`32.555–32.615°E, 0.295–0.355°N` — chosen to contain the 4 demo park points
and central landmarks (Old Kampala, Nakasero, Kololo, City Centre). This is
a rectangular bbox, **not an official KCCA division boundary**; replacing it
with a real boundary polygon is listed under "What's still missing."

**Sources (all real, public, no API key or Google Earth Engine needed):**

- **Canopy height**: Meta/WRI "Global Canopy Height Maps" v1, ~1 m
  resolution, from the public `dataforgood-fb-data` S3 bucket
  (`forests/v1/alsgedi_global_v6_float/chm/122323332.tif` — quadkey
  122323332 is the Bing/Microsoft tile, zoom 9, covering greater Kampala).
  Citation: Tolan et al. (2023), "Sub-meter resolution canopy height maps
  using self-supervised learning and a vision transformer trained on Aerial
  and GEDI Lidar." A cropped copy for this bbox is kept at
  `raw/kampala_central_canopy_height.tif` (2.6 MB).
- **Building footprints + heights**: GlobalBuildingAtlas (Zhu, Chen, Zhang,
  Shi & Wang, 2025, *Earth System Science Data* 17(12), 6647–6668,
  `zhu-xlab/GBA.LoD1` on HuggingFace). 122,917 real buildings fall inside
  the Central Division bbox, each with a real machine-learning-estimated
  height (max ~49 m in this area). License: CC BY-NC 4.0 (non-commercial —
  fine for this demo; flag before any commercial reuse).

**Why GlobalBuildingAtlas, not Microsoft Global ML Building Footprints.**
This project started with Microsoft's dataset (quadkey 122323332, CDLA
Permissive 2.0, 34,467 buildings in the bbox), but **every one of its Uganda
records has `height: null`** — Microsoft's height model only covers regions
with Vexcel/Maxar stereo imagery, which doesn't extend to Uganda yet. That
meant buildings could only ever show a static footprint, never a real
shadow. GlobalBuildingAtlas's heights are machine-learning estimates (not
survey-grade) but they genuinely exist for this area (confirmed: non-null,
plausible 2–49 m values) and let buildings get the same real hourly-shadow
treatment as the canopy layer. The Microsoft-derived files are no longer
used, but `scripts/fetch_kampala_real_data.sh` and
`scripts/process_kampala_shade.py` are kept for the canopy half of the
pipeline (they still produce `canopy_pct` and the base grid) and as a record
of this decision.

GlobalBuildingAtlas's practical catch: there is no API or bbox query — the
whole Africa region ships as a handful of 5°×5° mega-tiles with no finer
spatial index (the tile covering Kampala is `Polygon/africa/e030_n05_e035_n00.geojson`,
~9.1 GB, plus the matching height table, ~2.2 GB), and its records are
**not geographically sorted** (sampling the "region" field at 5/10/.../95%
through the file came back `UGA/COD/KEN/UGA/UGA/UGA/KEN/KEN/UGA/UGA/UGA` —
scattered, not clustered), so getting Kampala's buildings out means a full
streaming pass over both files — see `scripts/fetch_gba_buildings.py`.

**Method:**

1. `scripts/process_kampala_shade.py` crops the canopy GeoTIFF to the bbox
   with `gdalwarp` (reprojected to WGS84), thresholds it to a binary canopy
   mask (height ≥ 1 m), and builds the 50 m grid with `canopy_pct` per cell.
2. `scripts/fetch_gba_buildings.py` streams both GlobalBuildingAtlas files
   (line-by-line for the 9.1 GB polygon file; `ijson` key-by-key for the
   2.2 GB height table), keeping only features whose region is `UGA` and
   whose geometry (reprojected from EPSG:3857) falls in a generous bbox
   around Kampala — then joins each kept building to its real height.
3. `scripts/build_gba_building_layer.py` clips those buildings to the exact
   Central Division bbox (122,917 buildings — about 3.5× more than Microsoft's
   data showed here, since GlobalBuildingAtlas detects buildings more
   densely), rasterizes both a footprint mask (→ `building_pct`) and a
   per-pixel height raster onto the same grid as the canopy mask, and writes
   the clipped building GeoJSON with each building's real height.
4. Both `canopy_pct` and `building_pct` are time-invariant: they say what's
   directly overhead at any time, not when or how it shades the ground.

**Real hourly shadow simulation for BOTH canopy and buildings**
(`scripts/compute_canopy_shadow.py` and the second half of
`scripts/build_gba_building_layer.py`), added after feedback that shade
should vary by time of day and that canopy/building contributions should be
shown separately:

1. Each raster (canopy height 0–38 m measured; building height 1–49 m
   measured, rounded to the nearest metre) is grouped into real height
   buckets.
2. For each hour (09:00–18:00 EAT) and each height bucket, compute the sun's
   real altitude/azimuth for the bbox center (NOAA-style formula, same as
   the illustrative generator, but here driving a real geometric shadow
   instead of a fabricated one) on an illustrative calendar date (15 Jan
   2026 — the date is a modeling choice, standard for any shadow study; the
   heights and the geometry are both real).
3. Shift that bucket's binary mask by `height / tan(altitude)` in the
   anti-solar direction (flat-ground assumption, no terrain/occlusion), and
   union all buckets' shifted masks into one hourly shadow mask — separately
   for canopy and for buildings.
4. Aggregate both into the same 50 m cells as the static grid, giving real,
   time-varying `tree_shadow_pct` and `building_shadow_pct` per cell per
   hour (`data/kampala_canopy_shadow_by_hour.json` and
   `data/kampala_building_shadow_by_hour.json` — values only, reusing the
   main grid's geometry/order rather than duplicating it 10×).

The "Grid shows" selector lets you view canopy / tree-shadow-by-hour /
buildings / building-shadow-by-hour / combined (tree + building shadow),
each clearly labeled for what it actually is.

**Reproducing it**: run `scripts/fetch_kampala_real_data.sh` (canopy crop;
no longer needs the Microsoft building file), then
`python3 scripts/process_kampala_shade.py` (static grid + canopy_pct),
`python3 scripts/compute_canopy_shadow.py` (hourly tree-shadow),
`python3 scripts/fetch_gba_buildings.py` (streams the two GlobalBuildingAtlas
mega-tiles into `raw/` — not committed, large and reproducible; budget
~45–50 minutes depending on connection speed), and
`python3 scripts/build_gba_building_layer.py` (real building footprints +
`building_pct` + hourly building-shadow). All scripts are deterministic;
nothing in this pipeline is synthetic or jittered.

## How the illustrative park-demo data was generated

`scripts/generate_kampala_data.py` (pure Python, no dependencies) produces
everything in `data/` and the CSV in `downloads/`:

- **Real**: the 4 park coordinates above, and solar altitude/azimuth computed
  for those coordinates with a standard NOAA-style formula, for 09:00–18:00
  EAT on an illustrative date (15 Jan 2026, chosen as a representative
  Kampala dry-season day — not a measured event).
- **Synthetic**: an assumed per-park "canopy share" (not measured), combined
  with the solar position to produce a plausible but fabricated shade % per
  hour, a heat-risk score (`100 − shade %`), and a shade-direction polygon
  sized from an assumed generic 9 m obstacle height. These numbers move
  through the day in a directionally sensible way (shadows swing from
  west-ish in the morning to east-ish in the afternoon, and lengthen near
  sunrise/sunset) but do not represent any real building, tree, or measured
  shadow in Kampala.
- Each park's polygon ("footprint") is a 70 m-radius illustrative circle
  around its point — not a real park boundary.

Re-running the script regenerates the same files deterministically (the only
randomness is a small seeded jitter per park/hour, seeded by
`park_id * 100 + hour`).

## What was built

- Leaflet map (SVG rendering — see "A Leaflet click-handling bug" below),
  initial view framed on the 4 demo points, with basemap attribution, zoom
  control, and a mobile-collapsible sidebar.
- **Real-data layer**: a toggleable 50 m residential shade grid (17,956
  cells) colored by overhead-cover %, with its own legend and per-cell
  popups (canopy %, building %, combined %), plus a toggleable raw
  building-footprint overlay (34,467 real footprints). Both labeled "real
  data" throughout.
- **Illustrative-demo layer**: park selector + map-click popups (selecting a
  park zooms/focuses it; "All parks" returns to the full extent, each popup
  links to its point source), morning/afternoon heat-risk toggle, ranking
  list, dynamic legend, and an hourly (09:00–18:00 EAT) shade-shape layer —
  all driven by the synthetic dataset and consistently labeled
  "illustrative."
- Park selector, time-period toggle, hour selector, and the CSV download all
  share the same fields/units (`morn_/aft_` shade %, risk score 0–100, rank
  out of 4) within the illustrative layer.
- A persistent on-map banner plus section headers, legends, popups and the
  CSV reiterate which tier each number belongs to.
- **3D shadow pilots** let you tilt and rotate around buildings and canopy
  in the Kololo Gardens, Kisenyi and Namuwongo areas, and compare their hourly shadows.

## The 3D shadow pilots

Select **3D shadows** on the map, pick **Kololo Gardens area** or
**Kisenyi pilot area**, or **Namuwongo pilot area**, and change **Time (EAT)**. Buildings are ochre and
canopy is green. Purple is building shadow and teal is canopy shadow.
Use **Buildings** and **Tree canopy** to show or hide the 3D objects.
The two shadow checkboxes control their ground shadows independently. **Street map** is the default
3D basemap, with **Satellite imagery** available in the same panel. Select **2D map** to
return to the Central Division overview.

The 50 m grid summarizes shade across the wider study area. Each 3D scene
covers a 500 m radius, shown by the dashed line. The centers are Kololo
Gardens (0.34029° N, 32.59269° E) and an approximate Kisenyi pilot center
(0.30800° N, 32.57100° E) in Central Division
([settlement profile](https://sdinet.org/wp-content/uploads/2015/10/THIS.IS_.KISENYI.pdf)).
The Namuwongo pilot in Makindye Division is centered near the wetland-side
settlement (0.31100° N, 32.60970° E). [Kampala International University study area](https://irbackend.kiu.ac.ug/server/api/core/bitstreams/f759d3d0-63a3-4e5c-8568-7b4c117e3886/content#page=22).
Load one scene at a time. Each site file includes roughly 150 m of extra
source data beyond the pilot radius for shadows that cross the boundary.

Buildings retain their GlobalBuildingAtlas LoD1 footprints and estimated
heights. Buildings touching the pilot circle display with complete
footprints. Green blocks are a canopy surface made from 2 × 2 source
pixels (approximately 2.4 m cells), using maximum canopy height and
displaying cells at or above 2 m. The raster does not identify individual
trunks or tree crowns. Building and tree ground shadows are drawn separately at the native canopy
raster spacing (approximately 1.2 m pixels) and clipped to the circle.
Building projections start from vector footprints and their height estimates. Shadows are flat-ground projections for 15 January 2026 from
09:00 to 18:00 EAT and omit shadows on roofs and other raised surfaces.
Long shadows originating beyond the source buffer may be missing. The existing
canopy and building source crop covers the full Namuwongo circle, but truncates
about 45–60 m of its eastern buffer. Shade from obstacles in that strip is absent.

Regenerate the site files with `python -B scripts/build_3d_pilots.py`
using NumPy, rasterio and Shapely. The script reads the existing GBA
GeoJSON and canopy GeoTIFF. The website uses MapLibre GL JS and
Esri World Street Map and World Imagery for the 3D view.

## Satellite surface temperature in the 3D pilots

Enable **Land surface temperature** and choose an **Overpass** in the 3D controls.
The Landsat option uses Landsat 9 Collection 2 Level 2 scene
`LC09_L2SP_171060_20260116_02_T1`, acquired 16 January 2026 at
08:01:39.645808 UTC (11:01:39.645808 EAT). The checkbox locks the shadow
time to that acquisition and uses site-specific NOAA solar angles. Turning
the layer off restores the preceding January 15 hourly selection. The
color classes (°C) are shared across all three sites for the selected pass.

The source is USGS ST_B10 as cataloged by
[Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2).
The QA mask excludes fill, dilated cloud, cirrus, cloud, cloud shadow and
snow. Cloud-related flags were absent in all three pilot circles on this
pass. ST_B10 valid coverage is 80.0% in Kololo, 89.4% in Kisenyi and 19.2%
in Namuwongo. Missing retrievals stay transparent. Consequently the layer
cannot support a whole-neighborhood comparison for Namuwongo. The thermal
measurement has 100 m native resolution, is distributed at 30 m spacing
and is rendered here with nearest-neighbor reprojection. It measures land
surface temperature at the satellite overpass. Building/tree shadow detail
remains approximately 1.2 m, and the shadows are modeled on flat ground.

The STAC item and aligned ST_B10 and QA_PIXEL source windows are in
`raw/landsat_20260116/`. They were cropped to cover the WGS84 rectangle
32.563–32.617° E, 0.300–0.348° N with a one-to-two-pixel edge allowance,
retaining the original EPSG:32636 grid and encoded values. Rebuild the
display layers and acquisition metadata using
`python -B scripts/build_pilot_lst.py` (NumPy, Pillow, rasterio and Shapely).
The raster colors use the documented ST_B10 gain and offset from the item,
followed by kelvin-to-Celsius conversion.

### ECOSTRESS alternative

The NASA ECOSTRESS option uses granule
`ECOv002_L2T_LSTE_43322_018_36NVF_20260225T081958_0713_01`.
Its acquisition interval is 08:19:58.125–08:20:50.094 UTC on 25 February
2026. The shadow model uses the granule interval midpoint
(11:20:24.110 EAT) because the provided rasters have no per-pixel timestamp.
Each site uses its own sun angles for this time. [NASA granule metadata](https://cmr.earthdata.nasa.gov/search/granules.json?concept_id=G4063186461-LPCLOUD).

Coverage counts include native 70 m pixel centers inside each 500 m circle,
with finite LST, cloud-mask value zero, and ECOSTRESS mandatory QA bits
0–1 equal to zero (best quality). All sampled cloud-mask values were zero.
Kisenyi contains 63 pixels with missing LST and two nominal-quality
retrievals. Namuwongo has 23 nominal-quality retrievals, masked here.
The Landsat percentages use its 30 m delivered product grid.

| Pilot | Landsat valid | ECOSTRESS best quality |
| --- | ---: | ---: |
| Kololo | 80.0% | 100.0% (162/162) |
| Kisenyi | 89.4% | 59.9% (97/162) |
| Namuwongo | 19.2% | 85.6% (137/160) |

The two passes show different days. A cross-site comparison should use a
single pass. Rebuild the ECOSTRESS overlay with
`python -B scripts/build_pilot_ecostress.py` using the LST, cloud and QC
files in `raw/`. The Web Mercator map redisplays the 70 m product with
nearest-neighbor sampling.

## A Leaflet click-handling bug (and the fix)

Early testing found that clicking the shade grid did nothing. Root cause:
the map used Leaflet's `preferCanvas: true`, which gives every pane its own
full-map-sized `<canvas>` element. A `<canvas>` always captures clicks across
its whole bounding box, even where nothing is drawn — so the "shadows" pane
(stacked above the grid's pane) was silently swallowing every click meant
for the grid underneath it, anywhere on the map. The fix was to drop
`preferCanvas` and let Leaflet fall back to its default SVG renderer, where
empty space doesn't intercept clicks meant for a layer underneath. Verified
afterward: grid-cell popups, park popups (including the two overlapping
City Square / Constitution Square polygons), and the building-footprint
layer all respond to real clicks, at both 17,956 and 34,467 feature counts,
with no console errors.

## What's still missing (real data/method work needed before this is a research tool)

- **Official Central Division boundary** — the current bbox is a rough
  rectangle, not a KCCA/OSM administrative polygon. Needed: a confirmed
  Kampala admin-boundary source (KCCA division/parish or similar) to clip
  the grid to the real division shape, and to decide whether the study area
  should instead be Kampala Capital City or Greater Kampala.
  (`overpass-api.de` and one alternate Overpass mirror were both unreachable
  when this was built — Nominatim search also didn't return the division
  polygon — so this is still open.)
- **Administrative population, income, and cooling-access-gap layers** — the
  Tainan prototype's village/district population, income and indoor/outdoor
  cooling-gap layers have no Kampala equivalent yet. Needed: population and
  income data at a unit comparable to the admin boundary above, and a
  cooling-place inventory with fields like the Tainan `cooling_places.geojson`
  (type, hours, amenities).
- **Building heights are ML-estimated, not survey-grade** — DONE in the sense
  that buildings now get real hourly shadows (see "Why GlobalBuildingAtlas,
  not Microsoft"), but GlobalBuildingAtlas's heights come from a monocular
  height-estimation model (HTC-DC Net per the paper), not a survey or lidar.
  The paper reports ~97%+ height completeness globally and validates
  accuracy in the paper's own benchmarks, but a real deliverable should
  spot-check a sample of Kampala buildings against independent sources
  (survey, stereo imagery, or site visits) before relying on absolute height
  values, not just relative shade patterns.
- **Real park boundaries** — the 4 demo park polygons are illustrative
  circles, not surveyed/digitized boundaries. Need reproducible park
  boundary polygons (e.g. verified OSM ways, or a KCCA parks layer), plus
  resolution of the City Square / Constitution Square overlap noted above.
- **Grid resolution/extent decisions** — 50 m cells and the hand-picked bbox
  were chosen for a fast first version; a real deliverable should confirm
  cell size against the question being asked (e.g. per-building vs.
  per-block shade) and extend coverage to the final confirmed study area.
- **Projected-CRS math** — this build did all aggregation on a WGS84 raster
  (pixels are ~1.19 m at this latitude, so the error is small but not zero);
  a real deliverable should reproject to a verified metric CRS for area math
  and reproject back to WGS84 only for the web output.
- **R-based analysis pipeline** (e.g. `sf`, `terra`) separate from this web
  front end, with spot-checks against independent sources for a few cells
  and parks.

## Acceptance testing done for this version

- Desktop and mobile (375×812) widths for both layers.
- Real-data layer: shade grid (17,956 cells) and building footprints
  (122,917 real GlobalBuildingAtlas polygons) both load, render, and respond
  to clicks with correct per-cell/per-building popups (building popups show
  each building's real measured height); verified against the raw pipeline
  output via the browser console, not just visually. The "Grid shows"
  selector (canopy / tree-shadow-by-hour / building-shadow-by-hour /
  buildings / combined) and its hour selector were each exercised and
  confirmed to change the grid's colors, legend title, and popup values
  correctly, including the hourly values genuinely changing with the
  selected hour for both tree shadow and building shadow.
- Illustrative layer: all 4 points selectable from the dropdown and the
  ranking list; both overlapping City Square and Constitution Square
  polygons are independently clickable with correct popups; morning/
  afternoon toggle updates legend, park fill colors, and ranking order/
  values; shade-hour selector (09:00–18:00) reloads the shade-shape layer
  per hour.
- Found and fixed a real click-handling bug (see "A Leaflet click-handling
  bug" above) during this testing, not before it — worth knowing if a
  future change reintroduces `preferCanvas`.
- Verified via a local `python3 -m http.server` session: relative paths
  resolve, no browser console errors, and the page only requests Leaflet
  (unpkg.com), Esri basemap tiles, and its own `data/`/`downloads/` files —
  no other external service.
- Published to GitHub Pages — see "Deploying to GitHub Pages" above.

## File locations

- `index.html`, `styles.css`, `app.js` — the site.
- `data/kampala_shade_grid.geojson` — residential shade grid (static
  `canopy_pct`/`building_pct` per cell, both real).
- `data/kampala_buildings_clip.geojson` — real GlobalBuildingAtlas building
  footprints clipped to the bbox, each with a real `height_m`.
- `data/kampala_canopy_shadow_by_hour.json`,
  `data/kampala_building_shadow_by_hour.json` — real hourly tree-shadow %
  and building-shadow % per grid cell (09:00–18:00 EAT), each keyed by
  index into the grid above.
- `data/parks.geojson`, `data/shadows_HHMM.geojson` (09:00–18:00) —
  generated illustrative park-demo data.
- `downloads/kampala_park_shade_demo.csv` — illustrative park data as a flat
  download.
- `raw/kampala_central_canopy_height.tif` — cropped canopy-height GeoTIFF
  (the GlobalBuildingAtlas raw extraction files are not committed — large
  and reproducible; see `.gitignore`).
- `scripts/fetch_kampala_real_data.sh` — downloads the canopy crop into
  `raw/`.
- `scripts/process_kampala_shade.py` — turns the canopy crop into the base
  grid (`canopy_pct`).
- `scripts/compute_canopy_shadow.py` — turns the canopy raster into the
  hourly tree-shadow JSON above.
- `scripts/fetch_gba_buildings.py` — streams GlobalBuildingAtlas's Africa
  mega-tile (~9.1 GB + ~2.2 GB) to extract real Kampala building footprints
  and heights into `raw/`.
- `scripts/build_gba_building_layer.py` — turns that extraction into the
  real building footprints, `building_pct`, and hourly building-shadow JSON
  above.
- `scripts/generate_kampala_data.py` — regenerates the illustrative park-demo
  data.
- `Kampala_交接清單.md` — the original handoff checklist this build follows.

## Kampala-wide historical MODIS layer

In the 2D map, enable **Daytime surface temperature** and choose **MODIS · 1 km (historical)** for the 25 February 2020 snapshot. The example date uses the same month and day as the
2026 ECOSTRESS pass. It uses the gap-filled daytime series of Zhang et al.
([paper](https://essd.copernicus.org/articles/14/651/2022/index.html),
[2020 daytime files](https://doi.org/10.25380/iastate.14885825.v2)).
The source is day 056, `gf_Day2020_056.tif`
([Figshare download](https://ndownloader.figshare.com/files/28664124)),
sampled in its native sinusoidal grid. The display uses the original
~926.6 m cells clipped to Kampala Capital City using the
[2024 census-aligned district layer](https://www.arcgis.com/home/item.html?id=d8abf958ed9043608928f7e7c1d86d67).
Source temperatures are encoded in tenths of a degree Celsius. The
layer is suitable for broad spatial patterns and represents a different
date and daily observation time than both 3D overpasses.

The two small source extracts are in `raw/modis_20200225/`. Rebuild the
258-cell GeoJSON using `python -B scripts/build_city_lst.py` with NumPy,
rasterio and Shapely.


### Kampala-wide ECOSTRESS grids

In the same 2D control, choose **ECOSTRESS · 200 m** or **ECOSTRESS · 500 m**.
Both use the 25 February 2026 overpass and share one temperature scale.
Each UTM 36N grid cell is clipped to Kampala Capital City, and its display
value is the mean of the valid native 70 m pixels weighted by intersection
area. Cloudy or non-best-quality pixels are excluded. A cell with less than
50% valid area is transparent. Click a displayed cell to see its mean and
valid-area percentage.

Valid native pixels cover 86.0% of the city. Displayed cells cover 86.9%
at 200 m (4,083 cells) and 91.8% at 500 m (738 cells), because an eligible
larger cell can contain both valid and missing pixels. The extra displayed
area does not imply additional temperature observations.

Rebuild both grids with `python -B scripts/build_city_ecostress.py` from
the original ECOSTRESS GeoTIFFs and the same city boundary as the MODIS map.

### Informal settlement markers

The 2D map includes illustrative locations for Kisenyi and Namuwongo at
the 3D pilot centers and a Bwaise III point at the rounded coordinates
reported in the location source. The selection is illustrative and
does not represent all Kampala informal settlements or their boundaries.
Click a marker to see the temperature and valid coverage of the selected
grid cell at that point. A missing grid cell is reported explicitly.
