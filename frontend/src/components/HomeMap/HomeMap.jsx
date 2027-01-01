import { useEffect, useRef, useState } from "react";
import { Marker } from "maplibre-gl";
import { createMap, onPlaceClick } from "../../services/map";

import "./HomeMap.css";

const CLOSE = 15;

// Shows where home is, and lets the user put it somewhere else by clicking the map or dragging the pin.
function HomeMap({ home, styleUrl, onMove }) {
  const container = useRef(null);
  const marker = useRef(null);
  const move = useRef(onMove);
  move.current = onMove;
  const [map, setMap] = useState(null);
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    const newMap = createMap(
      container.current,
      styleUrl,
      home ? [[home.longitude, home.latitude]] : []
    );
    if (!newMap) {
      setHasFailed(true);
      return;
    }
    onPlaceClick(newMap, ({ lngLat }) => move.current(lngLat.wrap()));
    setMap(newMap);
    return () => {
      marker.current = null;
      setMap(null);
      newMap.remove();
    };
  }, [styleUrl]);

  useEffect(() => {
    if (!map) {
      return;
    }
    if (!home) {
      marker.current?.remove();
      marker.current = null;
      return;
    }
    const at = [home.longitude, home.latitude];
    if (!marker.current) {
      marker.current = new Marker({ color: "#2b4acb", draggable: true });
      marker.current.on("dragend", ({ target }) =>
        move.current(target.getLngLat().wrap())
      );
      marker.current.setLngLat(at).addTo(map);
    }
    marker.current.setLngLat(at);
    if (!map.getBounds().contains(at) || map.getZoom() < CLOSE - 3) {
      map.jumpTo({ center: at, zoom: CLOSE });
    }
  }, [map, home]);

  return hasFailed ? (
    <p>This browser can't show the map.</p>
  ) : (
    <div ref={container} className="home-map" />
  );
}

export default HomeMap;
