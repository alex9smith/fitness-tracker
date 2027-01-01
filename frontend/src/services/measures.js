import { heightUnit, speedUnit, toHeight, toSpeed } from "./format";

// What the map and charts can show. Each key is a list in the recording.
export const measures = [
  { key: "speed", label: "Speed", convert: toSpeed, unit: speedUnit, digits: 1 },
  {
    key: "elevation",
    label: "Elevation",
    convert: toHeight,
    unit: heightUnit,
    digits: 0,
  },
  {
    key: "heart_rate",
    label: "Heart rate",
    convert: (value) => value,
    unit: () => "bpm",
    digits: 0,
  },
];

export function formatMeasure(measure, value, units) {
  return `${measure.convert(value, units).toFixed(measure.digits)} ${measure.unit(units)}`;
}
