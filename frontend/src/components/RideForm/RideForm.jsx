import {
  fromDistance,
  fromHeight,
  heightUnit,
  toDistance,
  toHeight,
} from "../../services/format";
import { useUser } from "../Layout/Layout";

import "./RideForm.css";

// Rounds only what is shown, for a ride saved in the other units.
function shown(value, digits = 0) {
  return value === null || value === undefined
    ? ""
    : Number(value.toFixed(digits));
}

function now(timeZone) {
  // Swedish dates look like 2026-06-10 18:00:00.
  const text = new Date().toLocaleString("sv", { timeZone: timeZone ?? "UTC" });
  return text.replace(" ", "T").slice(0, 16);
}

// The fields for adding a ride, or for changing one. Use readForm with the form to get what the API needs.
function RideForm({ ride, bikes = [], isManual = true }) {
  const { units, timezone } = useUser();
  return (
    <>
      <label className="field">
        Name
        <input
          name="name"
          className="input"
          maxLength={200}
          required={Boolean(ride)}
          defaultValue={ride?.name}
          placeholder={ride ? undefined : "Chosen for you if you leave it empty"}
        />
      </label>
      {isManual && (
        <>
          <label className="field">
            Started
            <input
              name="local_start"
              type="datetime-local"
              className="input"
              required
              defaultValue={ride?.local_start.slice(0, 16) ?? now(timezone)}
            />
          </label>
          <fieldset className="ride-form-row">
            <label className="field">
              Hours
              <input
                name="hours"
                type="number"
                className="input"
                min="0"
                max="167"
                defaultValue={ride ? Math.floor(ride.moving_time / 3600) : 1}
              />
            </label>
            <label className="field">
              Minutes
              <input
                name="minutes"
                type="number"
                className="input"
                min="0"
                max="59"
                defaultValue={
                  ride ? Math.floor((ride.moving_time % 3600) / 60) : 0
                }
              />
            </label>
            <label className="field">
              Distance ({units})
              <input
                name="distance"
                type="number"
                className="input"
                min="0"
                step="any"
                defaultValue={shown(
                  ride?.distance && toDistance(ride.distance, units),
                  2
                )}
              />
            </label>
          </fieldset>
          <fieldset className="ride-form-row">
            <label className="field">
              Climbing ({heightUnit(units)})
              <input
                name="ascent"
                type="number"
                className="input"
                min="0"
                step="any"
                defaultValue={shown(ride?.ascent && toHeight(ride.ascent, units))}
              />
            </label>
            <label className="field">
              Average heart rate
              <input
                name="average_heart_rate"
                type="number"
                className="input"
                min="20"
                max="255"
                defaultValue={ride?.average_heart_rate ?? ""}
              />
            </label>
            <label className="field">
              Calories
              <input
                name="calories"
                type="number"
                className="input"
                min="0"
                defaultValue={ride?.calories ?? ""}
              />
            </label>
          </fieldset>
        </>
      )}
      <label className="ride-form-check">
        <input name="indoor" type="checkbox" defaultChecked={ride?.indoor} />
        Indoor, such as on an exercise bike
      </label>
      {bikes.length > 0 && (
        <label className="field">
          Bike
          <select
            name="bike_id"
            className="input"
            defaultValue={ride?.bike_id ?? ""}
          >
            <option value="">None</option>
            {bikes.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="field">
        Notes
        <textarea
          name="notes"
          className="input"
          rows="3"
          maxLength={10000}
          defaultValue={ride?.notes}
        />
      </label>
    </>
  );
}

// Leaves out boxes that still say what they did, because what they show is rounded.
export function readChanges(element, units, isManual) {
  const changes = readForm(element, units, isManual);
  for (const name of ["local_start", "distance", "ascent"]) {
    const input = element.elements[name];
    if (input && input.value === input.defaultValue) {
      delete changes[name];
    }
  }
  const { hours, minutes } = element.elements;
  if (
    hours?.value === hours?.defaultValue &&
    minutes?.value === minutes?.defaultValue
  ) {
    delete changes.moving_time;
  }
  return changes;
}

export function readForm(element, units, isManual = true) {
  const form = new FormData(element);
  const ride = {
    notes: form.get("notes"),
    indoor: form.has("indoor"),
  };
  if (form.has("bike_id")) {
    ride.bike_id = form.get("bike_id") || null;
  }
  if (form.get("name").trim()) {
    ride.name = form.get("name");
  }
  if (!isManual) {
    return ride;
  }

  // Empty and 0 both mean it isn't known.
  const number = (name) => Number(form.get(name)) || null;
  const distance = number("distance");
  const ascent = number("ascent");
  ride.moving_time = number("hours") * 3600 + number("minutes") * 60;
  if (!ride.moving_time) {
    throw new Error("Enter how long the ride was.");
  }
  return {
    ...ride,
    local_start: form.get("local_start"),
    distance: distance && fromDistance(distance, units),
    ascent: ascent && fromHeight(ascent, units),
    average_heart_rate: number("average_heart_rate"),
    calories: number("calories"),
  };
}

export default RideForm;
