import {
  LngLatBounds,
  Map,
  Marker,
  NavigationControl,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import "./map.css";

// Only import this from components that load when they're needed, because the map library is large.

// The library can't find its own worker after Vite renames the files.
setWorkerUrl(workerUrl);

// A map that shows all of these [longitude, latitude] points, or the whole world without any. Null if the browser can't
// draw maps, which needs WebGL. Other options are MapLibre's.
export function createMap(container, style, points, options) {
  const bounds = points.reduce((box, at) => box.extend(at), new LngLatBounds());
  try {
    const map = new Map({
      container,
      style,
      ...(points.length
        ? { bounds, fitBoundsOptions: { padding: 40, maxZoom: 16 } }
        : { center: [0, 25], zoom: 1 }),
      cooperativeGestures: true,
      ...options,
    });
    map.addControl(new NavigationControl({ showCompass: false }));
    return map;
  } catch {
    return null;
  }
}

const layout = { "line-cap": "round", "line-join": "round" };

// A line with a white edge, in two layers called route-edge and route. The map has to have loaded.
export function addRoute(map, data, color) {
  map.addSource("route", { type: "geojson", lineMetrics: true, data });
  map.addLayer({
    id: "route-edge",
    type: "line",
    source: "route",
    layout,
    paint: { "line-color": "#ffffff", "line-width": 8 },
  });
  map.addLayer({
    id: "route",
    type: "line",
    source: "route",
    layout,
    paint: { "line-color": color, "line-width": 4 },
  });
}

// Shows a dot at a [longitude, latitude] place, or nowhere. Pass the marker that it gave last time.
export function movePoint(map, marker, at) {
  if (!at) {
    marker?.remove();
    return null;
  }
  if (marker) {
    return marker.setLngLat(at);
  }
  const element = document.createElement("div");
  element.className = "map-point";
  return new Marker({ element }).setLngLat(at).addTo(map);
}

// Calls back with each place that's clicked. The map also hears clicks on its markers, which don't count.
export function onPlaceClick(map, callback) {
  map.on("click", (event) => {
    if (!event.originalEvent.target.closest(".maplibregl-marker")) {
      callback(event);
    }
  });
}

// Turns Google's encoded polyline format into [longitude, latitude] points.
export function decodePath(text) {
  const points = [];
  const position = [0, 0];
  let index = 0;
  while (index < text.length) {
    for (const axis of [0, 1]) {
      let bits = 0;
      let shift = 0;
      let part;
      do {
        part = text.charCodeAt(index++) - 63;
        bits |= (part & 0x1f) << shift;
        shift += 5;
      } while (part >= 0x20);
      position[axis] += bits & 1 ? ~(bits >> 1) : bits >> 1;
    }
    points.push([position[1] / 1e5, position[0] / 1e5]);
  }
  return points;
}
