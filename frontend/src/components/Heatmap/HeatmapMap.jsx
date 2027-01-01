import { useEffect, useRef, useState } from "react";
import { createMap, decodePath } from "../../services/map";

import "./Heatmap.css";

// In degrees, which is about 100 km.
const NEARBY = 1;

// The newest activity and those that start near it, so that one holiday doesn't zoom the map out to half the world.
function findArea(lines) {
  const [[longitude, latitude]] = lines[0].points;
  return lines
    .filter(
      ({ points: [[x, y]] }) =>
        Math.abs(x - longitude) < NEARBY * 2 && Math.abs(y - latitude) < NEARBY
    )
    .flatMap(({ points }) => points);
}

function HeatmapMap({ paths, year, sport, styleUrl }) {
  const container = useRef(null);
  const [map, setMap] = useState(null);
  const [isDrawn, setIsDrawn] = useState(false);
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    const lines = paths.map(({ sport: lineSport, local_start: start, path }) => ({
      sport: lineSport,
      year: start.slice(0, 4),
      points: decodePath(path),
    }));
    const newMap = createMap(container.current, styleUrl, findArea(lines));
    if (!newMap) {
      setHasFailed(true);
      return;
    }
    newMap.once("load", () => {
      newMap.addSource("activities", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: lines.map(({ sport: lineSport, year: lineYear, points }) => ({
            type: "Feature",
            properties: { year: lineYear, sport: lineSport },
            geometry: { type: "LineString", coordinates: points },
          })),
        },
      });
      newMap.addLayer({
        id: "activities",
        type: "line",
        source: "activities",
        layout: { "line-cap": "round", "line-join": "round" },
        // Lines on top of each other get darker, so the roads that are used most stand out.
        paint: {
          "line-color": "#a81c64",
          "line-opacity": 0.4,
          "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1.5, 14, 4],
        },
      });
      setMap(newMap);
      newMap.once("idle", () => setIsDrawn(true));
    });
    return () => {
      setMap(null);
      setIsDrawn(false);
      newMap.remove();
    };
  }, [paths, styleUrl]);

  useEffect(() => {
    map?.setFilter("activities", [
      "all",
      ...(year ? [["==", ["get", "year"], year]] : []),
      ...(sport ? [["==", ["get", "sport"], sport]] : []),
    ]);
  }, [map, year, sport]);

  return hasFailed ? (
    <p>This browser can't show the map.</p>
  ) : (
    <div ref={container} className="heatmap" data-drawn={isDrawn} />
  );
}

export default HeatmapMap;
