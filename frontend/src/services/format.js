// The API uses metres, seconds and metres per second. Everything here takes those, or null.

const METRES = { km: 1000, mi: 1609.344 };
const FEET = 3.28084;
export const NOTHING = "–";

export function toDistance(metres, units) {
  return metres / METRES[units];
}

export function fromDistance(distance, units) {
  return distance * METRES[units];
}

export function toSpeed(metresPerSecond, units) {
  return (metresPerSecond * 3600) / METRES[units];
}

export function toHeight(metres, units) {
  return units === "mi" ? metres * FEET : metres;
}

export function fromHeight(height, units) {
  return units === "mi" ? height / FEET : height;
}

export function speedUnit(units) {
  return units === "mi" ? "mph" : "km/h";
}

export function heightUnit(units) {
  return units === "mi" ? "ft" : "m";
}

function number(value, digits = 0) {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatDistance(metres, units) {
  if (metres === null) {
    return NOTHING;
  }
  const distance = toDistance(metres, units);
  return `${number(distance, distance < 100 ? 1 : 0)} ${units}`;
}

export function formatSpeed(speed, units) {
  return speed === null
    ? NOTHING
    : `${number(toSpeed(speed, units), 1)} ${speedUnit(units)}`;
}

// Slower than this is standing still, which has no useful pace.
const SLOWEST = 0.5;

// Seconds for each kilometre or mile.
export function toPace(metresPerSecond, units) {
  return metresPerSecond < SLOWEST ? null : METRES[units] / metresPerSecond;
}

export function formatMinutes(seconds) {
  const whole = Math.round(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export function formatPace(speed, units) {
  const pace = speed === null ? null : toPace(speed, units);
  return pace === null ? NOTHING : `${formatMinutes(pace)} /${units}`;
}

export function formatHeight(metres, units) {
  return metres === null
    ? NOTHING
    : `${number(toHeight(metres, units))} ${heightUnit(units)}`;
}

export function formatNumber(value, unit) {
  return value === null ? NOTHING : `${number(value)} ${unit}`;
}

export function formatDuration(seconds) {
  const minutes = Math.round(seconds / 60);
  return minutes < 60
    ? `${minutes} min`
    : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
}

export function formatClock(seconds) {
  const parts = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60];
  return [...parts, Math.floor(seconds % 60)]
    .map((part, index) => (index ? String(part).padStart(2, "0") : part))
    .join(":");
}

// Times without a timezone are what the clock showed, so they're formatted as they are, wherever the browser is.
export function formatLocal(time, options) {
  return new Date(`${time}Z`).toLocaleString(undefined, {
    timeZone: "UTC",
    ...options,
  });
}

export function formatDay(time) {
  return formatLocal(time, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function capitalise(text) {
  return text[0].toUpperCase() + text.slice(1);
}

export function formatCount(count, singular, plural = `${singular}s`) {
  return `${number(count)} ${count === 1 ? singular : plural}`;
}

export function formatAgo(time) {
  const minutes = Math.round((Date.now() - new Date(time)) / 60_000);
  if (minutes < 1) {
    return "just now";
  }
  if (minutes < 60) {
    return `${formatCount(minutes, "minute")} ago`;
  }
  const hours = Math.round(minutes / 60);
  return hours < 48
    ? `${formatCount(hours, "hour")} ago`
    : `${formatCount(Math.round(hours / 24), "day")} ago`;
}
