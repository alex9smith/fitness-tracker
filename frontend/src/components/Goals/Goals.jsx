import { useState } from "react";
import { useLoaderData, useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatDistance,
  formatLocal,
  fromDistance,
  toDistance,
} from "../../services/format";
import { isMet } from "../GoalProgress/GoalProgress";
import { useUser } from "../Layout/Layout";

import "./Goals.css";

const labels = { week: "Each week", month: "Each month", year: "Each year" };
const pastTitles = { week: "Past weeks", month: "Past months", year: "Past years" };

function Goals() {
  const { goals } = useLoaderData();
  return (
    <div className="stack">
      <h1>Goals</h1>
      <GoalForm goals={goals} />
      {goals.map((period) => (
        <PastPeriods key={period.period} {...period} />
      ))}
    </div>
  );
}

function GoalForm({ goals }) {
  const { units } = useUser();
  const { revalidate } = useRevalidator();
  const [status, setStatus] = useState({});

  // What each box showed when the page opened, so that only the ones that changed are saved.
  const shown = ({ period, current }) => ({
    [`${period}-rides`]: String(current.rides_target ?? ""),
    [`${period}-distance`]:
      current.distance_target === null
        ? ""
        : String(Number(toDistance(current.distance_target, units).toFixed(2))),
  });
  const values = Object.assign({}, ...goals.map(shown));

  async function onSubmit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setStatus({ isSaving: true });
    try {
      for (const [name, text] of form) {
        if (text === values[name]) {
          continue;
        }
        const [period, metric] = name.split("-");
        const number = Number(text) || null;
        await apiClient.setGoal(
          period,
          metric,
          metric === "distance" && number ? fromDistance(number, units) : number
        );
      }
      setStatus({ message: "Saved" });
    } catch (error) {
      setStatus({ error: error.message });
    }
    await revalidate();
  }

  return (
    <form className="panel stack narrow" onSubmit={onSubmit}>
      <span className="muted">
        Leave a box empty for no goal. Changes apply from the current week,
        month or year, and past ones keep the goal they had.
      </span>
      {goals.map(({ period }) => (
        <fieldset key={period} className="goal-fields">
          <legend>{labels[period]}</legend>
          <label className="field">
            Rides
            <input
              name={`${period}-rides`}
              type="number"
              className="input"
              min="0"
              step="1"
              defaultValue={values[`${period}-rides`]}
            />
          </label>
          <label className="field">
            Distance ({units})
            <input
              name={`${period}-distance`}
              type="number"
              className="input"
              min="0"
              step="any"
              defaultValue={values[`${period}-distance`]}
            />
          </label>
        </fieldset>
      ))}
      {status.error && (
        <div role="alert" className="notice-danger">
          {status.error}
        </div>
      )}
      <div className="row">
        <button className="button button-primary" disabled={status.isSaving}>
          Save goals
        </button>
        <span role="status">{status.message}</span>
      </div>
    </form>
  );
}

function formatPeriod(period, { first_day: first, last_day: last }) {
  const day = (date, options) => formatLocal(`${date}T00:00:00`, options);
  if (period === "year") {
    return first.slice(0, 4);
  }
  if (period === "month") {
    return day(first, { month: "long", year: "numeric" });
  }
  const options = { day: "numeric", month: "short" };
  return `${day(first, options)} – ${day(last, options)}`;
}

function PastPeriods({ period, past }) {
  const { units } = useUser();
  return (
    <section className="panel narrow">
      <h2>{pastTitles[period]}</h2>
      <table className="past-goals">
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Rides</th>
            <th scope="col">Distance</th>
          </tr>
        </thead>
        <tbody>
          {past.map((progress) => (
            <tr key={progress.first_day}>
              <th scope="row">{formatPeriod(period, progress)}</th>
              <Result
                value={progress.rides}
                target={progress.rides_target}
                format={String}
              />
              <Result
                value={progress.distance}
                target={progress.distance_target}
                format={(metres) => formatDistance(metres, units)}
              />
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Result({ value, target, format }) {
  return (
    <td>
      {format(value)}
      {target !== null && (
        <>
          <span className="muted"> of {format(target)}</span>
          {isMet(value, target) && (
            <span role="img" aria-label="Goal met" className="goal-met">
              {" "}
              ✓
            </span>
          )}
        </>
      )}
    </td>
  );
}

export default Goals;
