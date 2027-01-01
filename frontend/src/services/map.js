import {
  LngLatBounds,
  Map,
  NavigationControl,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";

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
