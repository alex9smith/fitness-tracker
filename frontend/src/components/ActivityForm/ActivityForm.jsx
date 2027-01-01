import { useState } from "react";
import {
  fromDistance,
  fromHeight,
  heightUnit,
  toDistance,
  toHeight,
} from "../../services/format";
import { sports } from "../../services/sports";
import { useUser } from "../Layout/Layout";
import SportSelect from "../SportSelect/SportSelect";

import "./ActivityForm.css";

// Rounds only what is shown, for an activity saved in the other units.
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

// The fields for adding an activity, or for changing one. Use readForm with the form to get what the API needs.
function ActivityForm({ activity, defaultSport, bikes = [], isManual = true }) {
  const { units, timezone } = useUser();
  const [sport, setSport] = useState(activity?.sport ?? defaultSport);
  return (
    <>
      <label className="field">
        Sport
        <SportSelect name="sport" value={sport} onChange={setSport} />
      </label>
      <label className="field">
        Name
        <input
          name="name"
          className="input"
          maxLength={200}
          required={Boolean(activity)}
          defaultValue={activity?.name}
          placeholder={activity ? undefined : "Chosen for you if you leave it empty"}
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
              defaultValue={activity?.local_start.slice(0, 16) ?? now(timezone)}
            />
          </label>
          <fieldset className="activity-form-row">
            <label className="field">
              Hours
              <input
                name="hours"
                type="number"
                className="input"
                min="0"
                max="167"
                defaultValue={activity ? Math.floor(activity.moving_time / 3600) : 1}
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
                  activity ? Math.floor((activity.moving_time % 3600) / 60) : 0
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
                  activity?.distance && toDistance(activity.distance, units),
                  2
                )}
              />
            </label>
          </fieldset>
          <fieldset className="activity-form-row">
            <label className="field">
              Climbing ({heightUnit(units)})
              <input
                name="ascent"
                type="number"
                className="input"
                min="0"
                step="any"
                defaultValue={shown(activity?.ascent && toHeight(activity.ascent, units))}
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
                defaultValue={activity?.average_heart_rate ?? ""}
              />
            </label>
            <label className="field">
              Calories
              <input
                name="calories"
                type="number"
                className="input"
                min="0"
                defaultValue={activity?.calories ?? ""}
              />
            </label>
          </fieldset>
        </>
      )}
      <label className="activity-form-check">
        <input name="indoor" type="checkbox" defaultChecked={activity?.indoor} />
        Indoor, such as on an exercise bike or a treadmill
      </label>
      {bikes.length > 0 && sports[sport].usesBike && (
        <label className="field">
          Bike
          <select
            name="bike_id"
            className="input"
            defaultValue={activity?.bike_id ?? ""}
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
          defaultValue={activity?.notes}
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
  const activity = {
    sport: form.get("sport"),
    notes: form.get("notes"),
    indoor: form.has("indoor"),
  };
  if (form.has("bike_id")) {
    activity.bike_id = form.get("bike_id") || null;
  }
  if (form.get("name").trim()) {
    activity.name = form.get("name");
  }
  if (!isManual) {
    return activity;
  }

  // Empty and 0 both mean it isn't known.
  const number = (name) => Number(form.get(name)) || null;
  const distance = number("distance");
  const ascent = number("ascent");
  activity.moving_time = number("hours") * 3600 + number("minutes") * 60;
  if (!activity.moving_time) {
    throw new Error("Enter how long the activity was.");
  }
  return {
    ...activity,
    local_start: form.get("local_start"),
    distance: distance && fromDistance(distance, units),
    ascent: ascent && fromHeight(ascent, units),
    average_heart_rate: number("average_heart_rate"),
    calories: number("calories"),
  };
}

export default ActivityForm;
