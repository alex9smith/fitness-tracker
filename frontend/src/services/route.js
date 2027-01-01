// Turns the legs of a planned route into lists of the same length: its [longitude, latitude] points, how far along each
// one is in metres, and its elevation.
export function flattenLegs(legs) {
  const points = [];
  const distance = [];
  const elevation = [];
  for (const [latitude, longitude, height] of legs.flat()) {
    const at = [longitude, latitude];
    const last = points.at(-1);
    distance.push(last ? distance.at(-1) + metresBetween(last, at) : 0);
    points.push(at);
    elevation.push(height);
  }
  return { points, distance, elevation };
}

// The haversine formula.
function metresBetween([startLongitude, startLatitude], [longitude, latitude]) {
  const radians = (degrees) => (degrees * Math.PI) / 180;
  const part =
    Math.sin(radians(latitude - startLatitude) / 2) ** 2 +
    Math.cos(radians(startLatitude)) *
      Math.cos(radians(latitude)) *
      Math.sin(radians(longitude - startLongitude) / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(part)));
}
