import { useState } from "react";
import { useLoaderData, useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import { useUser } from "../Layout/Layout";
import GarminSettings from "./GarminSettings";
import HomeSettings from "./HomeSettings";

const weekDays = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

function Settings() {
  const { garmin, config } = useLoaderData();
  const user = useUser();
  const { revalidate } = useRevalidator();
  const [status, setStatus] = useState({});
  const timezones = [
    ...new Set([user.timezone ?? "UTC", "UTC", ...Intl.supportedValuesOf("timeZone")]),
  ].sort();

  async function onSubmit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setStatus({ isSaving: true });
    try {
      await apiClient.changeUser({
        units: form.get("units"),
        timezone: form.get("timezone"),
        week_start: Number(form.get("week_start")),
        max_heart_rate: Number(form.get("max_heart_rate")) || null,
      });
      await revalidate();
      setStatus({ message: "Saved" });
    } catch (error) {
      setStatus({ error: error.message });
    }
  }

  return (
    <div className="stack narrow">
      <h1>Settings</h1>
      <GarminSettings garmin={garmin} />
      <form className="panel stack" onSubmit={onSubmit}>
        <h2>Your preferences</h2>
        <p className="muted">
          Logged in as {user.email} ·{" "}
          <a href="/cdn-cgi/access/logout">Log out</a>
        </p>
        <label className="field">
          Distances
          <select name="units" className="input" defaultValue={user.units}>
            <option value="km">Kilometres</option>
            <option value="mi">Miles</option>
          </select>
        </label>
        <label className="field">
          Timezone
          <select
            name="timezone"
            className="input"
            defaultValue={user.timezone ?? "UTC"}
          >
            {timezones.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          Weeks start on
          <select
            name="week_start"
            className="input"
            defaultValue={user.week_start}
          >
            {weekDays.map((day, index) => (
              <option key={day} value={index}>
                {day}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Your highest heart rate
          <input
            name="max_heart_rate"
            type="number"
            className="input"
            min="100"
            max="240"
            placeholder="Shows time in each zone on your activities"
            defaultValue={user.max_heart_rate ?? ""}
          />
        </label>
        {status.error && (
          <div role="alert" className="notice-danger">
            {status.error}
          </div>
        )}
        <div className="row">
          <button className="button button-primary" disabled={status.isSaving}>
            Save preferences
          </button>
          <span role="status">{status.message}</span>
        </div>
      </form>
      <HomeSettings home={user.home} styleUrl={config.map_style_url} />
      <section className="panel stack">
        <h2>Your data</h2>
        <span>
          A ZIP file with your activities, goals, equipment and settings as spreadsheets, and the
          original file of each activity.
        </span>
        <div>
          <a href={apiClient.getExportUrl()} className="button" download>
            Download everything
          </a>
        </div>
      </section>
    </div>
  );
}

export default Settings;
