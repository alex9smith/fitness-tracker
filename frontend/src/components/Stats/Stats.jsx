import { useState } from "react";
import { Link, useLoaderData } from "react-router";
import {
  formatCount,
  formatDistance,
  formatDuration,
  formatHeight,
  formatLocal,
  formatSpeed,
} from "../../services/format";
import { useUser } from "../Layout/Layout";

import "./Stats.css";

const records = {
  distance: ["Longest distance", formatDistance],
  moving_time: ["Longest time", formatDuration],
  ascent: ["Most climbing", formatHeight],
  average_speed: ["Fastest average", formatSpeed],
  max_speed: ["Top speed", formatSpeed],
};
const metrics = { rides: "rides", distance: "distance" };

function Stats() {
  const stats = useLoaderData();
  const { units } = useUser();
  if (!stats.years.length) {
    return (
      <div className="stack">
        <h1>Stats</h1>
        <p>
          Your totals and records show here once you{" "}
          <Link to="/add">add a ride</Link>.
        </p>
      </div>
    );
  }

  return (
    <div className="stack">
      <h1>Stats</h1>
      <Months years={stats.years} units={units} />
      <div className="stats-columns">
        <section className="panel stack">
          <h2>Records</h2>
          <ul className="stats-list">
            {stats.records.map((record) => {
              const [label, format] = records[record.kind];
              return (
                <li key={record.kind}>
                  <span>
                    {label}
                    <br />
                    <Link to={`/rides/${record.ride_id}`}>{record.name}</Link>
                    <span className="muted">
                      {" · "}
                      {formatLocal(record.local_start, { dateStyle: "medium" })}
                    </span>
                  </span>
                  <strong>{format(record.value, units)}</strong>
                </li>
              );
            })}
          </ul>
          <span className="muted">
            Speeds are from outdoor rides, and the average from ones of at least{" "}
            {formatDistance(10000, units)}.
          </span>
        </section>
        <section className="panel stack">
          <h2>Streaks</h2>
          <ul className="stats-list">
            <Streak
              label="Riding every week"
              period="week"
              streak={stats.weeks}
            />
            {stats.goals.map((goal) => (
              <Streak
                key={`${goal.period} ${goal.metric}`}
                label={`Goal for ${metrics[goal.metric]} each ${goal.period}`}
                period={goal.period}
                streak={goal}
              />
            ))}
          </ul>
        </section>
      </div>
      <Years {...stats} units={units} />
    </div>
  );
}

function Streak({ label, period, streak }) {
  return (
    <li>
      <span>
        {label}
        <br />
        <span className="muted">
          Longest: {formatCount(streak.longest, period)}
        </span>
      </span>
      <strong>{formatCount(streak.current, period)}</strong>
    </li>
  );
}

// The distance in each month of one year.
function Months({ years, units }) {
  const [year, setYear] = useState(years[0].year);
  const { months, distance } = years.find((item) => item.year === year);
  const most = Math.max(...months);
  return (
    <section className="panel stack">
      <div className="row">
        <h2 style={{ flex: 1 }}>Distance each month</h2>
        <strong>{formatDistance(distance, units)}</strong>
        <label>
          <span className="visually-hidden">Year</span>
          <select
            className="input"
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {years.map((item) => (
              <option key={item.year}>{item.year}</option>
            ))}
          </select>
        </label>
      </div>
      <ol className="month-bars">
        {months.map((metres, index) => {
          const date = `${year}-${String(index + 1).padStart(2, "0")}-01T00:00:00`;
          const text = formatDistance(metres, units);
          return (
            <li
              key={index}
              tabIndex={0}
              aria-label={`${formatLocal(date, { month: "long" })}: ${text}`}
            >
              <span className="month-bar-space">
                <span
                  className="month-bar"
                  style={{ height: `${most ? (metres / most) * 100 : 0}%` }}
                >
                  <span className="month-bar-value">{text}</span>
                </span>
              </span>
              <span className="muted">
                {formatLocal(date, { month: "narrow" })}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function Years({ years, totals, units }) {
  const row = (name, total) => (
    <tr key={name}>
      <th scope="row">{name}</th>
      <td>{total.rides}</td>
      <td>{formatDistance(total.distance, units)}</td>
      <td>{formatDuration(total.moving_time)}</td>
      <td>{formatHeight(total.ascent, units)}</td>
    </tr>
  );
  return (
    <section className="panel stats-years">
      <table>
        <caption>Totals</caption>
        <thead>
          <tr>
            <th scope="col">Year</th>
            <th scope="col">Rides</th>
            <th scope="col">Distance</th>
            <th scope="col">Time</th>
            <th scope="col">Climbing</th>
          </tr>
        </thead>
        <tbody>{years.map((total) => row(total.year, total))}</tbody>
        {years.length > 1 && <tfoot>{row("All", totals)}</tfoot>}
      </table>
    </section>
  );
}

export default Stats;
