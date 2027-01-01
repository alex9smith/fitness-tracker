import { sports } from "../../services/sports";
import Icon from "../Icon/Icon";

const SIZE = 56;
const MARGIN = 5;

// A small picture of the route's shape, without a map.
function Thumbnail({ points: route, sport }) {
  if (!route) {
    return (
      <span className="thumbnail">
        <Icon name={sports[sport].icon} size={28} />
      </span>
    );
  }

  const middle = (Math.PI / 180) * route[0][0];
  const points = route.map(([latitude, longitude]) => [
    longitude * Math.cos(middle),
    -latitude,
  ]);
  const [left, top] = [0, 1].map((axis) =>
    Math.min(...points.map((point) => point[axis]))
  );
  const [right, bottom] = [0, 1].map((axis) =>
    Math.max(...points.map((point) => point[axis]))
  );
  const scale =
    (SIZE - 2 * MARGIN) / (Math.max(right - left, bottom - top) || 1);
  const line = points
    .map(([x, y]) =>
      [
        SIZE / 2 + (x - (left + right) / 2) * scale,
        SIZE / 2 + (y - (top + bottom) / 2) * scale,
      ]
        .map((value) => value.toFixed(1))
        .join(",")
    )
    .join(" ");

  return (
    <svg
      className="thumbnail"
      viewBox={`0 0 ${SIZE} ${SIZE}`}
      aria-hidden="true"
    >
      <polyline
        points={line}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default Thumbnail;
