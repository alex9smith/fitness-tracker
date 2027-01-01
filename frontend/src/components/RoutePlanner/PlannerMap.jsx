import { useEffect, useRef, useState } from "react";
import { LngLatBounds, Marker } from "maplibre-gl";
import {
  addRoute,
  createMap,
  movePoint,
  onPlaceClick,
} from "../../services/map";

const colour = "#c42a78";
// How near to the line a click has to be, in pixels. Fingers are less precise.
const NEAR = 8;
// Further out than this, a click is a guess.
const CLOSE = 9;

function toFeatures(legs) {
  return {
    type: "FeatureCollection",
    features: legs.map((leg, index) => ({
      type: "Feature",
      properties: { leg: index },
      geometry: {
        type: "LineString",
        coordinates: leg.map(([latitude, longitude]) => [longitude, latitude]),
      },
    })),
  };
}

// Calls onAdd with a place and where it goes in the list, and onMove with the place's index and where it is now.
function PlannerMap({ styleUrl, near, waypoints, legs, point, onAdd, onMove }) {
  const container = useRef(null);
  const markers = useRef([]);
  const pointMarker = useRef(null);
  const count = useRef(waypoints.length);
  const latest = useRef();
  latest.current = { onAdd, onMove, waypoints };
  const [map, setMap] = useState(null);
  const [isLoaded, setIsLoaded] = useState(false);
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    // One finger moves this map instead of the page, because moving it is most of what people do here.
    const newMap = createMap(container.current, styleUrl, near, {
      cooperativeGestures: false,
      dragRotate: false,
      pitchWithRotate: false,
      ...(near.length && { fitBoundsOptions: { padding: 40, maxZoom: 14 } }),
    });
    if (!newMap) {
      setHasFailed(true);
      return;
    }
    newMap.touchZoomRotate.disableRotation();
    const findLeg = ({ x, y }) =>
      newMap.getLayer("route") &&
      newMap.queryRenderedFeatures(
        [
          [x - NEAR, y - NEAR],
          [x + NEAR, y + NEAR],
        ],
        { layers: ["route"] }
      )[0]?.properties.leg;
    onPlaceClick(newMap, ({ lngLat, point: at }) => {
      const leg = findLeg(at);
      const { lng, lat } = lngLat.wrap();
      latest.current.onAdd(
        { latitude: lat, longitude: lng, name: "" },
        leg === undefined ? latest.current.waypoints.length : leg + 1
      );
    });
    newMap.on("mousemove", ({ point: at }) => {
      newMap.getCanvas().style.cursor =
        findLeg(at) === undefined ? "crosshair" : "copy";
    });
    newMap.once("load", () => {
      addRoute(newMap, toFeatures([]), colour);
      setIsLoaded(true);
    });
    setMap(newMap);
    return () => {
      markers.current = [];
      pointMarker.current = null;
      setMap(null);
      setIsLoaded(false);
      newMap.remove();
    };
  }, [styleUrl]);

  useEffect(() => {
    if (isLoaded) {
      map?.getSource("route").setData(toFeatures(legs));
    }
  }, [map, isLoaded, legs]);

  useEffect(() => {
    if (!map) {
      return;
    }
    for (const marker of markers.current) {
      marker.remove();
    }
    markers.current = waypoints.map(({ latitude, longitude }, index) => {
      const element = document.createElement("div");
      element.className = "waypoint-marker";
      element.textContent = index + 1;
      const marker = new Marker({ element, draggable: true })
        .setLngLat([longitude, latitude])
        .addTo(map);
      element.setAttribute("aria-label", `Point ${index + 1}`);
      marker.on("dragend", () => {
        const { lng, lat } = marker.getLngLat().wrap();
        latest.current.onMove(index, { latitude: lat, longitude: lng });
      });
      return marker;
    });

    const isLonger = waypoints.length > count.current;
    count.current = waypoints.length;
    const bounds = map.getBounds();
    const places = waypoints.map((place) => [place.longitude, place.latitude]);
    if (
      isLonger &&
      (map.getZoom() < CLOSE || !places.every((at) => bounds.contains(at)))
    ) {
      map.fitBounds(
        places.reduce((box, at) => box.extend(at), new LngLatBounds()),
        { padding: 60, maxZoom: 14, animate: false }
      );
    }
  }, [map, waypoints]);

  useEffect(() => {
    pointMarker.current = map && movePoint(map, pointMarker.current, point);
  }, [map, point]);

  return hasFailed ? (
    <p>This browser can't show the map.</p>
  ) : (
    <div ref={container} className="planner-map" data-loaded={isLoaded} />
  );
}

export default PlannerMap;
