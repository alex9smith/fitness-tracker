import {
  formatMinutes,
  heightUnit,
  NOTHING,
  speedUnit,
  toHeight,
  toPace,
  toSpeed,
} from "./format";
import { sports } from "./sports";

// What the map and charts can show. Each key is a list in the recording.
const speed = {
  key: "speed",
  label: "Speed",
  convert: toSpeed,
  unit: speedUnit,
  format: (value) => value.toFixed(1),
};
const pace = {
  key: "speed",
  label: "Pace",
  convert: toPace,
  unit: (units) => `/${units}`,
  format: formatMinutes,
  // Faster is higher on the chart, although the number is smaller.
  isReversed: true,
  // Seconds between the lines of the chart.
  steps: [5, 10, 15, 30, 60, 120, 300, 600],
};
export const elevation = {
  key: "elevation",
  label: "Elevation",
  convert: toHeight,
  unit: heightUnit,
  format: (value) => value.toFixed(0),
  isFilled: true,
};
const heartRate = {
  key: "heart_rate",
  label: "Heart rate",
  convert: (value) => value,
  unit: () => "bpm",
  format: (value) => value.toFixed(0),
};

// Made once, because the charts are drawn again when a measure is a new object.
const forPace = [pace, elevation, heartRate];
const forSpeed = [speed, elevation, heartRate];

export function getMeasures(sport) {
  return sports[sport].usesPace ? forPace : forSpeed;
}

export function formatMeasure(measure, value, units) {
  const converted = measure.convert(value, units);
  return converted === null
    ? NOTHING
    : `${measure.format(converted)} ${measure.unit(units)}`;
}
