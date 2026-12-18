# Kampala Shade Explorer

A standalone static web map of Kampala Central Division with two distinct
layers, built as a first version of the Kampala counterpart to the
[Tainan Park Shade Explorer](https://cocowu1020.github.io/tainan-park-shade/):

1. **Residential shade grid (real data).** A 50 m grid over the whole Central
   Division bbox, built from two real, public datasets: Meta/WRI global
   canopy height and Microsoft Global ML Building Footprints. Every value in
   this layer — canopy %, building footprint %, combined overhead cover % —
   is a genuine measurement, not a synthetic placeholder. This followed a
   scope change from the original 4-park comparison: Kampala Central Division
   has few formal parks, so a residential overhead-shade grid is more useful
   than ranking a handful of parks against each other.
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

Network dependency: the page loads Leaflet (JS/CSS) from `unpkg.com` and
basemap tiles from `server.arcgisonline.com` (Esri). Everything else —
`index.html`, `styles.css`, `app.js`, and everything in `data/` and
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

**Sources (both real, public, no API key or Google Earth Engine needed):**

- **Canopy height**: Meta/WRI "Global Canopy Height Maps" v1, ~1 m
  resolution, from the public `dataforgood-fb-data` S3 bucket
  (`forests/v1/alsgedi_global_v6_float/chm/122323332.tif` — quadkey
  122323332 is the Bing/Microsoft tile, zoom 9, covering greater Kampala).
  Citation: Tolan et al. (2023), "Sub-meter resolution canopy height maps
  using self-supervised learning and a vision transformer trained on Aerial
  and GEDI Lidar." A cropped copy for this bbox is kept at
  `raw/kampala_central_canopy_height.tif` (2.6 MB).
- **Building footprints**: Microsoft Global ML Building Footprints, Uganda,
  quadkey 122323332, from `bfppub.blob.core.windows.net` (dataset-links.csv
  index). License: CDLA Permissive 2.0. 1,437,159 building records in that
  tile; 34,467 fall inside the Central Division bbox. **Uganda's records
  carry no height values** (`height: null` for every building in this tile)
  — Microsoft's height estimates are concentrated in regions with Vexcel/
  Maxar coverage that doesn't yet extend to Uganda. This is why the grid
  shows overhead cover, not a sun-angle shadow.

**Method** (`scripts/process_kampala_shade.py`):

1. Crop the canopy GeoTIFF to the bbox with `gdalwarp` (reprojected to
   WGS84), then threshold to a binary canopy mask (height ≥ 1 m).
2. Stream-parse the building footprints (gzipped line-delimited GeoJSON),
   keep only records inside the bbox, and rasterize them onto the same grid
   as the canopy mask.
3. Aggregate both masks into 50 m cells, computing per cell: `canopy_pct`
   (% of the cell with canopy ≥1 m), `building_pct` (% covered by a building
   footprint), and `overhead_cover_pct` (`canopy_pct + building_pct`, capped
   at 100%).

**What this is not**: an hourly shadow simulation. "Overhead cover" means
something is directly above that point at midday (a tree canopy or a roof),
not that it is shaded at a specific time of day from a specific sun angle —
that would need building heights, which aren't available for Uganda yet.

**Reproducing it**: run `scripts/fetch_kampala_real_data.sh` (downloads the
canopy crop and the ~100+ MB building footprint file into `raw/`, not
committed — see `.gitignore`), then `python3 scripts/process_kampala_shade.py`
(writes `data/kampala_shade_grid.geojson` and
`data/kampala_buildings_clip.geojson`). Both scripts are deterministic;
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
- **Building heights for Uganda** — Microsoft's dataset carries `height: null`
  for every building in this tile, so the grid can't cast a sun-angle shadow,
  only report overhead cover. A height source (survey, stereo imagery, or a
  usable DSM/DTM) would upgrade this to a real hourly shadow layer like
  Tainan's.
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
  (34,467 real polygons) both load, render, and respond to clicks with
  correct per-cell/per-building popups; verified against the raw pipeline
  output via the browser console, not just visually.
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
- `data/kampala_shade_grid.geojson`, `data/kampala_buildings_clip.geojson` —
  real-data residential shade grid and clipped building footprints.
- `data/parks.geojson`, `data/shadows_HHMM.geojson` (09:00–18:00) —
  generated illustrative park-demo data.
- `downloads/kampala_park_shade_demo.csv` — illustrative park data as a flat
  download.
- `raw/kampala_central_canopy_height.tif` — cropped canopy-height GeoTIFF
  (the building-footprint raw file is not committed; see `.gitignore`).
- `scripts/fetch_kampala_real_data.sh` — downloads the two real sources into
  `raw/`.
- `scripts/process_kampala_shade.py` — turns `raw/` into the real-data
  `data/` files above.
- `scripts/generate_kampala_data.py` — regenerates the illustrative park-demo
  data.
- `Kampala_交接清單.md` — the original handoff checklist this build follows.
