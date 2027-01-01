// The sports that the app knows. To add one, add it here and in api/app/sports.py.
export const sports = {
  cycling: {
    name: "Cycling",
    one: "ride",
    many: "rides",
    icon: "bike",
    equipment: "bike",
    usesPace: false,
    // Turns of the pedals.
    cadence: { unit: "rpm", times: 1 },
  },
  running: {
    name: "Running",
    one: "run",
    many: "runs",
    icon: "run",
    equipment: "shoes",
    // Shows minutes for each kilometre or mile, instead of speed.
    usesPace: true,
    // Steps of both feet. The recording only counts one.
    cadence: { unit: "spm", times: 2 },
  },
};

export const sportKeys = Object.keys(sports);

export function countOf(sport, count) {
  const { one, many } = sports[sport];
  return `${count.toLocaleString()} ${count === 1 ? one : many}`;
}
