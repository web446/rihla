/* The map on a country page (Leaflet + OpenStreetMap, both free).
 *
 * 1. Our places (monuments, restaurants, stays) come from the page itself:
 *    <script type="application/json" id="map-data"> written by Flask (public.py -> map_places()).
 * 2. "Find more restaurants" asks OpenStreetMap's search service (Nominatim),
 *    LIVE, for the restaurants in the visible part of the map. One request per
 *    click, which respects Nominatim's fair-use rules (no automatic requests).
 *
 * Popups are built with DOM elements + textContent, so names coming from
 * OpenStreetMap can't inject HTML into the page.
 */
(function () {
  "use strict";

  const box = document.getElementById("country-map");
  if (!box) return;
  if (!window.L) {                       // Leaflet could not be downloaded (offline?)
    box.textContent = "The map could not load. Check your internet connection.";
    return;
  }

  const places = JSON.parse(document.getElementById("map-data").textContent);
  const KINDS = {
    monument: { icon: "🏛️", label: "Monument" },
    restaurant: { icon: "🍽️", label: "Restaurant" },
    stay: { icon: "🛏️", label: "Stay" },
    live: { icon: "🍴", label: "Restaurant (OpenStreetMap)" },
  };

  // ---------- the map and its background tiles ----------
  const map = L.map(box, { scrollWheelZoom: false })   // the page scrolls normally over the map
    .setView([Number(box.dataset.lat), Number(box.dataset.lng)], 12);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  function pin(kind) {
    return L.divIcon({
      className: "map-pin pin-" + kind,
      html: "<span><i>" + KINDS[kind].icon + "</i></span>",   // fixed emoji only, never user text
      iconSize: [34, 34], iconAnchor: [17, 34], popupAnchor: [0, -30],
    });
  }

  function line(className, text) {
    const p = document.createElement("p");
    p.className = className;
    p.textContent = text;
    return p;
  }

  function safeLink(url, text) {
    if (!/^https?:\/\//.test(url || "")) return null;    // only real web links
    const a = document.createElement("a");
    a.href = url;
    a.textContent = text;
    a.target = "_blank";
    a.rel = "noopener";
    return a;
  }

  /** The content of a popup: name, type, details, address, hours, links */
  function popup(place) {
    const div = document.createElement("div");
    div.className = "map-popup";
    const name = document.createElement("strong");
    name.textContent = place.name;
    div.append(name, line("mp-kind", KINDS[place.kind].label + (place.city ? " · " + place.city : "")));
    if (place.detail) div.append(line("mp-detail", place.detail));
    if (place.address) div.append(line("mp-detail", "📍 " + place.address));
    if (place.hours) div.append(line("mp-detail", "🕒 " + place.hours));
    if (place.approx) div.append(line("mp-note", "Approximate location (neighbourhood)"));
    const links = document.createElement("p");
    links.className = "mp-links";
    const directions = safeLink("https://www.google.com/maps/dir/?api=1&destination=" + place.lat + "," + place.lng,
                                "Directions ↗");
    const website = safeLink(place.website, "Website ↗");
    [directions, website].forEach(function (a) { if (a) links.append(a, document.createTextNode(" ")); });
    div.append(links);
    return div;
  }

  // ---------- our places, one layer per kind (so they can be switched on/off) ----------
  const layers = { monument: L.layerGroup(), restaurant: L.layerGroup(), stay: L.layerGroup() };
  const markers = {};                         // "restaurant-12" -> marker (for "Show on map")
  places.forEach(function (place) {
    const marker = L.marker([place.lat, place.lng], { icon: pin(place.kind), title: place.name })
      .bindPopup(popup(place));
    layers[place.kind].addLayer(marker);
    markers[place.kind + "-" + place.id] = marker;
  });
  Object.values(layers).forEach(function (layer) { layer.addTo(map); });

  // Zoom so every place fits (a country can have places in several cities)
  if (places.length) {
    map.fitBounds(L.latLngBounds(places.map(function (p) { return [p.lat, p.lng]; })), { padding: [30, 30] });
  }

  // ---------- the checkboxes above the map ----------
  document.querySelectorAll("[data-map-filter]").forEach(function (checkbox) {
    checkbox.addEventListener("change", function () {
      const layer = layers[checkbox.dataset.mapFilter];
      if (checkbox.checked) layer.addTo(map); else map.removeLayer(layer);
    });
  });

  // ---------- "📍 Map" buttons on the cards ----------
  document.querySelectorAll("[data-show-on-map]").forEach(function (button) {
    button.addEventListener("click", function () {
      const key = button.dataset.showOnMap;              // e.g. "monument-3"
      const marker = markers[key];
      if (!marker) return;
      const kind = key.split("-")[0];
      const checkbox = document.querySelector('[data-map-filter="' + kind + '"]');
      if (checkbox && !checkbox.checked) { checkbox.checked = true; layers[kind].addTo(map); }
      box.scrollIntoView({ behavior: "smooth", block: "center" });
      map.setView(marker.getLatLng(), 16);
      marker.openPopup();
    });
  });

  // =====================================================================
  // Live: more restaurants from OpenStreetMap (Nominatim search)
  // =====================================================================
  const liveLayer = L.layerGroup().addTo(map);
  const button = document.getElementById("more-restaurants");
  const status = document.getElementById("more-status");

  /** Restaurants inside the visible rectangle of the map (at most 40). */
  async function findRestaurants(bounds) {
    // viewbox = left,top,right,bottom ; bounded=1 = only results INSIDE the box
    const box = [bounds.getWest(), bounds.getNorth(), bounds.getEast(), bounds.getSouth()]
      .map(function (n) { return n.toFixed(5); }).join(",");
    const url = "https://nominatim.openstreetmap.org/search?format=jsonv2&q=restaurant&bounded=1&limit=40" +
                "&extratags=1&addressdetails=1&viewbox=" + box;
    const response = await fetch(url, { signal: AbortSignal.timeout(15000) });   // give up after 15 s
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  if (button) {
    button.addEventListener("click", async function () {
      if (map.getZoom() < 13) {
        status.textContent = "Zoom in on one city or neighbourhood first (the visible area is too big).";
        return;
      }
      button.disabled = true;
      status.textContent = "Asking OpenStreetMap…";
      try {
        const results = await findRestaurants(map.getBounds());
        liveLayer.clearLayers();
        const ours = new Set(places.map(function (p) { return p.name.toLowerCase(); }));
        let count = 0;
        results.forEach(function (r) {
          if (!r.name || ours.has(r.name.toLowerCase())) return;
          if (!["restaurant", "fast_food", "cafe"].includes(r.type)) return;
          const tags = r.extratags || {}, address = r.address || {};
          const cuisine = tags.cuisine ? tags.cuisine.split(";").join(", ").replace(/_/g, " ") : "";
          const place = { kind: "live", name: r.name, lat: Number(r.lat), lng: Number(r.lon),
                          detail: cuisine ? "Cuisine: " + cuisine : "",
                          address: [address.road, address.house_number].filter(Boolean).join(" "),
                          hours: tags.opening_hours || "", website: tags.website || tags["contact:website"] || "" };
          L.marker([place.lat, place.lng], { icon: pin("live"), title: place.name }).bindPopup(popup(place))
            .addTo(liveLayer);
          count += 1;
        });
        status.textContent = count ? count + " more places to eat found, live from OpenStreetMap (🍴 pins)."
                                   : "OpenStreetMap has no other restaurants in this area.";
      } catch (error) {
        status.textContent = "OpenStreetMap is busy right now. Try again in a minute.";
      } finally {
        button.disabled = false;
      }
    });
  }
})();
