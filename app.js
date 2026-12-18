// Kampala Park Shade Explorer — demo build.
// All shade/heat-risk values and shade-shape polygons in data/ are SYNTHETIC
// (see scripts/generate_kampala_data.py and README.md). Only the park
// coordinates and source links are real.

const DATA = {
  parks: "data/parks.geojson?v=1",
  shadow: (hour) => `data/shadows_${hour}.geojson?v=1`,
};

const palettes = {
  morning: ["#1a9850", "#91cf60", "#fee08b", "#fc8d59", "#d73027"],
  afternoon: ["#1a9850", "#91cf60", "#fee08b", "#fc8d59", "#d73027"],
};

const state = {
  metric: "morning",
  parksData: null,
  parksLayer: null,
  parkLayersById: new Map(),
  shadowLayers: new Map(),
  currentShadowLayer: null,
};

const map = L.map("map", {
  preferCanvas: true,
  zoomControl: false,
  minZoom: 10,
}).setView([0.325, 32.588], 14);

L.control.zoom({ position: "bottomright" }).addTo(map);

const street = L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
  {
    maxZoom: 19,
    attribution: "Tiles © Esri; data providers listed by Esri",
  },
).addTo(map);

const imagery = L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
  {
    maxZoom: 19,
    attribution: "Imagery © Esri and contributors",
  },
);

L.control.layers(
  { "Esri streets": street, "Esri imagery": imagery },
  {},
  { position: "topright", collapsed: true },
).addTo(map);

map.createPane("shadows");
map.getPane("shadows").style.zIndex = 430;
map.createPane("parks");
map.getPane("parks").style.zIndex = 400;

const statusElement = document.getElementById("loading-status");
const legendElement = document.getElementById("legend");
const parkSearch = document.getElementById("park-search");

function setStatus(message) {
  if (!message) {
    statusElement.classList.add("hidden");
    return;
  }
  statusElement.textContent = message;
  statusElement.classList.remove("hidden");
}

async function fetchGeoJSON(path, label) {
  setStatus(`Loading ${label}…`);
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${label} could not be loaded (${response.status}).`);
  const data = await response.json();
  setStatus("");
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function number(value, digits = 1) {
  const parsed = Number(value);
  return Number.isFinite(parsed)
    ? parsed.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits })
    : "—";
}

function classColor(classValue, palette) {
  const index = Math.max(0, Math.min(4, Number(classValue) - 1));
  return palette[index];
}

function parkClass(properties) {
  return Number(state.metric === "morning" ? properties.morn_class : properties.aft_class);
}

function parkStyle(feature) {
  return {
    pane: "parks",
    color: "#27434d",
    weight: 1,
    opacity: 0.9,
    fillColor: classColor(parkClass(feature.properties), palettes[state.metric]),
    fillOpacity: 0.72,
  };
}

function parkPopup(properties) {
  return `
    <div class="popup-title">${escapeHtml(properties.park_name)}</div>
    <div class="popup-grid">
      <span>Morning heat risk</span><strong>${number(properties.morn_risk)} / 100</strong>
      <span>Morning shade</span><strong>${number(properties.morn_shade)}%</strong>
      <span>Morning unshaded</span><strong>${number(properties.morn_unshade)}%</strong>
      <span>Morning rank (of 4)</span><strong>${number(properties.morn_rank, 0)}</strong>
      <span>Afternoon heat risk</span><strong>${number(properties.aft_risk)} / 100</strong>
      <span>Afternoon shade</span><strong>${number(properties.aft_shade)}%</strong>
      <span>Afternoon unshaded</span><strong>${number(properties.aft_unshade)}%</strong>
      <span>Afternoon rank (of 4)</span><strong>${number(properties.aft_rank, 0)}</strong>
      <span>Assumed canopy share</span><strong>${number(properties.tree_pct_assumed)}%</strong>
    </div>
    <div class="popup-note">Illustrative demo data — shade and risk values are synthetic, not measured. Source: ${escapeHtml(properties.source_note)}.</div>
    <a class="popup-link" href="${escapeHtml(properties.source_url)}" target="_blank" rel="noopener">Open point source ↗</a>`;
}

function updateParkStyle() {
  if (!state.parksLayer) return;
  state.parksLayer.setStyle(parkStyle);
  renderLegend();
}

function toggleParks(show) {
  if (!state.parksLayer) return;
  if (show) state.parksLayer.addTo(map);
  else map.removeLayer(state.parksLayer);
  legendElement.classList.toggle("hidden", !show);
}

function renderLegend() {
  const title = state.metric === "morning"
    ? "Morning heat risk (0–100, illustrative)"
    : "Afternoon heat risk (0–100, illustrative)";
  const labels = ["Lowest", "Low", "Middle", "High", "Highest"];
  const palette = palettes[state.metric];
  legendElement.innerHTML = `
    <div class="legend-title">${title}</div>
    ${labels.map((label, index) => `
      <div class="legend-row">
        <span class="legend-swatch" style="background:${palette[index]}"></span>
        <span>${label}</span>
      </div>`).join("")}
    <div class="legend-note">Synthetic demo values — see README.</div>`;
}

function populateParkControls(features) {
  const ordered = [...features].sort((a, b) =>
    String(a.properties.park_name).localeCompare(String(b.properties.park_name)),
  );
  const fragment = document.createDocumentFragment();
  ordered.forEach((feature) => {
    const option = document.createElement("option");
    option.value = feature.properties.park_id;
    option.textContent = feature.properties.park_name;
    fragment.append(option);
  });
  parkSearch.append(fragment);

  renderRanking(features);
}

function renderRanking(features = state.parksData?.features || []) {
  const rankField = state.metric === "morning" ? "morn_rank" : "aft_rank";
  const riskField = state.metric === "morning" ? "morn_risk" : "aft_risk";
  document.getElementById("ranking-period").textContent =
    state.metric === "morning" ? "09:00–10:00" : "14:00–16:00";
  const ranked = [...features]
    .sort((a, b) => Number(a.properties[rankField]) - Number(b.properties[rankField]));
  document.getElementById("ranking-list").innerHTML = ranked.map((feature) => `
    <li>
      <button type="button" data-park-id="${feature.properties.park_id}">
        <span class="rank-number">${feature.properties[rankField]}</span>
        <span class="rank-name">${escapeHtml(feature.properties.park_name)}</span>
        <span class="rank-value">${number(feature.properties[riskField], 0)}</span>
      </button>
    </li>`).join("");
}

function zoomToPark(parkId) {
  const layer = state.parkLayersById.get(String(parkId));
  if (!layer) return;
  map.fitBounds(layer.getBounds(), { padding: [60, 60], maxZoom: 17 });
  layer.openPopup();
  if (window.innerWidth <= 760) togglePanel(false);
}

function resetView() {
  if (state.parksLayer) map.fitBounds(state.parksLayer.getBounds(), { padding: [50, 50] });
}

async function loadParks() {
  state.parksData = await fetchGeoJSON(DATA.parks, "parks");
  state.parksLayer = L.geoJSON(state.parksData, {
    pane: "parks",
    style: parkStyle,
    onEachFeature(feature, layer) {
      const id = String(feature.properties.park_id);
      state.parkLayersById.set(id, layer);
      layer.bindPopup(parkPopup(feature.properties), { maxWidth: 340 });
      layer.on({
        mouseover: () => layer.setStyle({ weight: 2.5, color: "#ffffff" }),
        mouseout: () => state.parksLayer.resetStyle(layer),
      });
    },
  }).addTo(map);
  populateParkControls(state.parksData.features);
  renderLegend();
  resetView();
}

async function updateShadowLayer() {
  if (state.currentShadowLayer) {
    map.removeLayer(state.currentShadowLayer);
    state.currentShadowLayer = null;
  }
  if (!document.getElementById("show-shadows").checked) return;
  const hour = document.getElementById("shadow-hour").value;
  if (!state.shadowLayers.has(hour)) {
    const data = await fetchGeoJSON(DATA.shadow(hour), `${hour.slice(0, 2)}:00 shade shapes`);
    const layer = L.geoJSON(data, {
      pane: "shadows",
      style: {
        color: "#403653",
        weight: 0.4,
        opacity: 0.55,
        fillColor: "#403653",
        fillOpacity: 0.4,
        smoothFactor: 1.2,
      },
      onEachFeature(feature, item) {
        const p = feature.properties;
        item.bindPopup(`
          <div class="popup-title">${escapeHtml(p.park_name)} shade, ${hour.slice(0, 2)}:00 EAT</div>
          <div class="popup-grid">
            <span>Solar elevation</span><strong>${number(p.solar_alt)}°</strong>
            <span>Solar azimuth</span><strong>${number(p.solar_az)}°</strong>
          </div>
          <div class="popup-note">${escapeHtml(p.display_method)}.</div>`);
      },
    });
    state.shadowLayers.set(hour, layer);
  }
  state.currentShadowLayer = state.shadowLayers.get(hour);
  state.currentShadowLayer.addTo(map);
}

function togglePanel(open) {
  const sidebar = document.getElementById("sidebar");
  const button = document.getElementById("panel-toggle");
  sidebar.classList.toggle("open", open);
  button.setAttribute("aria-expanded", String(open));
}

document.querySelectorAll(".metric-button").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".metric-button").forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    state.metric = button.dataset.metric;
    updateParkStyle();
    renderRanking();
  });
});

parkSearch.addEventListener("change", () => {
  if (parkSearch.value) zoomToPark(parkSearch.value);
  else resetView();
});

document.getElementById("ranking-list").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-park-id]");
  if (button) zoomToPark(button.dataset.parkId);
});

document.getElementById("show-parks").addEventListener("change", (event) => {
  toggleParks(event.target.checked);
});
document.getElementById("show-shadows").addEventListener("change", () => {
  updateShadowLayer().catch(handleError);
});
document.getElementById("shadow-hour").addEventListener("change", () => {
  updateShadowLayer().catch(handleError);
});
document.getElementById("panel-toggle").addEventListener("click", () => {
  const sidebar = document.getElementById("sidebar");
  togglePanel(!sidebar.classList.contains("open"));
});

function handleError(error) {
  console.error(error);
  setStatus(error.message || "A map layer could not be loaded.");
}

Promise.all([loadParks(), updateShadowLayer()])
  .then(() => setStatus(""))
  .catch(handleError);
