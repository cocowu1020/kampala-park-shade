# Kampala Park Shade Explorer (demo)

A standalone static web map covering 4 demonstration park points in Kampala's
Central Division, built as a first version of the Kampala counterpart to the
[Tainan Park Shade Explorer](https://cocowu1020.github.io/tainan-park-shade/).

**All shade %, heat-risk scores, ranks and shade-shape polygons in this demo
are synthetic / illustrative.** Kampala has no real tree-canopy, building
footprint/height, or shadow dataset yet (see "What's still missing" below).
The UI, labels, legend, popups and the CSV download all say "Illustrative
demo data" wherever a synthetic value is shown. Only the 4 park coordinates
and their point-source links are real.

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

## How the illustrative data was generated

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

## What was built (first version)

- Leaflet map, initial view framed on the 4 demo points, with basemap
  attribution, zoom control, and a mobile-collapsible sidebar.
- Park selector + map-click popups. Selecting a park zooms/focuses it; the
  "All parks" option returns to the full extent. Each popup links to its
  point source.
- Morning/afternoon heat-risk toggle, ranking list, dynamic legend, and an
  hourly (09:00–18:00 EAT) shade-shape layer, all driven by the same
  synthetic dataset and consistently labeled "Illustrative demo data".
- Park selector, time-period toggle, hour selector, and the CSV download all
  share the same fields/units (`morn_/aft_` shade %, risk score 0–100, rank
  out of 4).
- A persistent on-map banner plus labels in the header, legend, popups and
  CSV reiterate that the data is illustrative.

## What's still missing (real data needed before this is a research tool)

- **Administrative boundaries, population, income, and cooling-access-gap
  layers** — the Tainan prototype's village/district population, income and
  indoor/outdoor cooling-gap layers have no Kampala equivalent yet. They are
  intentionally left out of this version's UI rather than shown with fake
  numbers. Needed before adding them: confirmed Kampala admin-boundary
  source (KCCA division/parish or similar), population and income data at a
  comparable unit, and a cooling-place inventory with the same fields as the
  Tainan `cooling_places.geojson` (type, hours, amenities).
- **Real park boundaries** — current polygons are illustrative circles, not
  surveyed/digitized boundaries. Need reproducible park boundary polygons
  (e.g. verified OSM ways, or a KCCA parks layer), plus resolution of the
  City Square / Constitution Square overlap noted above.
- **Tree canopy and building data** — no canopy height/extent or building
  footprint/height data for Kampala yet (unlike Tainan's `trees_ge2m` and
  `buildings` layers). Needed for any real shade calculation: a canopy
  source with height class, and building footprints with height (or a
  usable DSM/DTM).
- **Confirmed analysis parameters** — study boundary (Kampala Capital City,
  Greater Kampala, or Central Division first), park inclusion criteria,
  analysis date/hours, solar-position method, shade-area denominator,
  overlap handling between tree and building shadow, and the projected CRS
  for area/distance math (reproject to WGS84 only for the web output).
- **Heat-exposure/heat-risk method** — if only shade % ends up supportable,
  the real deliverable should plot/rank by shade %, not a fabricated "heat
  risk" score like this demo's.
- **R-based analysis pipeline** (e.g. `sf`, `terra`) separate from this web
  front end, with spot-checks against independent sources for a few parks
  and time periods.

## Acceptance testing done for this version

- Desktop and mobile (375×812) widths: all 4 points selectable from the
  dropdown and the ranking list; both overlapping City Square and
  Constitution Square polygons are independently clickable with correct
  popups.
- Morning/afternoon toggle updates legend, park fill colors, and ranking
  order/values.
- Shade-hour selector (09:00–18:00) reloads the shade-shape layer per hour;
  verified shadow direction/length changes plausibly across the day.
- Verified via a local `python3 -m http.server` session: relative paths
  resolve, no browser console errors, and the page only requests Leaflet
  (unpkg.com), Esri basemap tiles, and its own `data/`/`downloads/` files —
  no other external service.
- Not yet done: publishing to a GitHub repo (no target repo has been
  confirmed yet — see "Deploying to GitHub Pages" above).

## File locations

- `index.html`, `styles.css`, `app.js` — the site.
- `data/parks.geojson`, `data/shadows_HHMM.geojson` (09:00–18:00) —
  generated illustrative data.
- `downloads/kampala_park_shade_demo.csv` — same data as a flat download.
- `scripts/generate_kampala_data.py` — regenerates everything above.
- `Kampala_交接清單.md` — the original handoff checklist this build follows.
