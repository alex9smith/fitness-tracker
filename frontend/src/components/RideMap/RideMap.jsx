import { useEffect, useRef, useState } from "react";
import {
  LngLatBounds,
  Map,
  Marker,
  NavigationControl,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { formatMeasure } from "../../services/measures";

import "./RideMap.css";

// The library can't find its own worker after Vite renames the files.
setWorkerUrl(workerUrl);

// One hue, from low to high. Maps don't use it for anything, unlike the blue of water.
const ramp = ["#f79ac8", "#e85aa0", "#c42a78", "#8c1653", "#4f0a2e"];
const plain = "#c42a78";
const STOPS = 300;

// The ends of the scale leave out the most extreme 5%, so that one odd reading doesn't wash out the rest.
function findRange(values) {
  const sorted = values
    .filter((value) => value !== null)
    .sort((a, b) => a - b);
  const at = (part) => sorted[Math.round(part * (sorted.length - 1))];
  return [at(0.05), at(0.95)];
}

function pickColour(value, [low, high]) {
  const part = high > low ? (value - low) / (high - low) : 0.5;
  const index = Math.floor(Math.min(1, Math.max(0, part)) * ramp.length);
  return ramp[Math.min(index, ramp.length - 1)];
}

// Each point's [longitude, latitude], its place in the recording, and how far along the line it is, from 0 to 1.
function findPoints({ latitude, longitude }) {
  const points = [];
  let length = 0;
  latitude.forEach((lat, index) => {
    if (lat === null) {
      return;
    }
    const previous = points.at(-1);
    if (previous) {
      const across =
        (longitude[index] - previous.at[0]) * Math.cos((lat * Math.PI) / 180);
      length += Math.hypot(across, lat - previous.at[1]);
    }
    points.push({ at: [longitude[index], lat], index, along: length });
  });
  points.forEach((point) => (point.along /= length || 1));
  return points;
}

function buildGradient(points, values, range) {
  const stops = [];
  let last = -1;
  for (const { index, along } of points) {
    const value = values[index];
    // MapLibre needs each stop to be further along than the one before.
    if (value !== null && along >= last + 1 / STOPS) {
      stops.push(along, pickColour(value, range));
      last = along;
    }
  }
  return stops.length
    ? ["interpolate", ["linear"], ["line-progress"], ...stops]
    : plain;
}

function RideMap({ recording, measures, styleUrl, units, point }) {
  const container = useRef(null);
  const [map, setMap] = useState(null);
  const [isDrawn, setIsDrawn] = useState(false);
  const [hasFailed, setHasFailed] = useState(false);
  const [points] = useState(() => findPoints(recording));
  const marker = useRef(null);
  const [key, setKey] = useState(measures[0]?.key);
  const measure = measures.find((item) => item.key === key);
  const range = measure && findRange(recording[key]);

  const hasRoute = points.length > 1;

  useEffect(() => {
    if (!hasRoute) {
      return;
    }
    const coordinates = points.map(({ at }) => at);
    const bounds = coordinates.reduce(
      (box, at) => box.extend(at),
      new LngLatBounds()
    );
    let newMap;
    try {
      newMap = new Map({
        container: container.current,
        style: styleUrl,
        bounds,
        fitBoundsOptions: { padding: 40, maxZoom: 16 },
        cooperativeGestures: true,
      });
    } catch {
      // The browser can't draw maps, which needs WebGL.
      setHasFailed(true);
      return;
    }
    newMap.addControl(new NavigationControl({ showCompass: false }));
    newMap.once("load", () => {
      newMap.addSource("route", {
        type: "geojson",
        lineMetrics: true,
        data: {
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates },
        },
      });
      const layout = { "line-cap": "round", "line-join": "round" };
      newMap.addLayer({
        id: "route-edge",
        type: "line",
        source: "route",
        layout,
        paint: { "line-color": "#ffffff", "line-width": 8 },
      });
      newMap.addLayer({
        id: "route",
        type: "line",
        source: "route",
        layout,
        paint: { "line-color": plain, "line-width": 4 },
      });
      setMap(newMap);
      // Idle means that the worker has prepared the route and it has been drawn.
      newMap.once("idle", () => setIsDrawn(true));
    });
    return () => {
      setMap(null);
      setIsDrawn(false);
      newMap.remove();
    };
  }, [points, styleUrl]);

  useEffect(() => {
    if (map && measure) {
      map.setPaintProperty(
        "route",
        "line-gradient",
        buildGradient(points, recording[key], range)
      );
    }
  }, [map, key]);

  useEffect(() => {
    // The position may be missing for this moment, so this uses the last one before it.
    const found =
      point !== null && points.findLast(({ index }) => index <= point);
    if (!map || !found) {
      marker.current?.remove();
      marker.current = null;
      return;
    }
    if (!marker.current) {
      const element = document.createElement("div");
      element.className = "ride-map-marker";
      marker.current = new Marker({ element }).setLngLat(found.at).addTo(map);
    }
    marker.current.setLngLat(found.at);
  }, [map, point]);

  if (!hasRoute) {
    return null;
  }
  return (
    <section className="panel stack" aria-label="Map">
      {measure && (
        <div className="row">
          <label className="row ride-map-choice">
            Colour by
            <select
              className="input"
              value={key}
              onChange={(e) => setKey(e.target.value)}
            >
              {measures.map((item) => (
                <option key={item.key} value={item.key}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <span className="row muted ride-map-legend">
            {formatMeasure(measure, range[0], units)}
            <span
              className="ride-map-ramp"
              style={{ background: `linear-gradient(90deg, ${ramp.join()})` }}
            />
            {formatMeasure(measure, range[1], units)}
          </span>
        </div>
      )}
      {hasFailed ? (
        <p>This browser can't show the map.</p>
      ) : (
        <div
          ref={container}
          className="ride-map"
          data-drawn={isDrawn}
        />
      )}
    </section>
  );
}

export default RideMap;
