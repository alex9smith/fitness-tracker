import { formatDistance } from "../../services/format";
import { countOf, sports } from "../../services/sports";
import { useUser } from "../Layout/Layout";

import "./GoalProgress.css";

const titles = { week: "This week", month: "This month", year: "This year" };

// Distances within a metre of the goal meet it, because miles don't convert exactly.
export function isMet(value, target) {
  return value >= target - (target > 1000 ? 1 : 0);
}

function GoalProgress({ sport, goals }) {
  const { period, current, days_left: daysLeft } = goals;
  const { units } = useUser();
  const inUnits = (metres) => formatDistance(metres, units);
  return (
    <section className="panel stack">
      <div className="row">
        <h2 style={{ flex: 1 }}>{titles[period]}</h2>
        <span className="muted">
          {daysLeft === 1 ? "Last day" : `${daysLeft} days left`}
        </span>
      </div>
      <Bar
        label={`${titles[period]}, ${sports[sport].many}`}
        value={current.activities}
        target={current.activities_target}
        text={countOf(sport, current.activities)}
        targetText={String(current.activities_target)}
        left={countOf(sport, current.activities_target - current.activities)}
      />
      <Bar
        label={`${titles[period]}, distance of ${sports[sport].many}`}
        value={current.distance}
        target={current.distance_target}
        text={inUnits(current.distance)}
        targetText={inUnits(current.distance_target)}
        left={inUnits(current.distance_target - current.distance)}
      />
    </section>
  );
}

function Bar({ label, value, target, text, targetText, left }) {
  if (target === null) {
    return <strong className="goal-value">{text}</strong>;
  }
  const hasMet = isMet(value, target);
  return (
    <div>
      <div className="row">
        <span style={{ flex: 1 }}>
          <strong className="goal-value">{text}</strong>{" "}
          <span className="muted">of {targetText}</span>
        </span>
        <span className={hasMet ? "goal-met" : "muted"}>
          {hasMet ? "✓ Goal met" : `${left} to go`}
        </span>
      </div>
      <progress
        className={hasMet ? "goal-bar goal-bar-met" : "goal-bar"}
        aria-label={label}
        value={Math.min(value, target)}
        max={target}
      />
    </div>
  );
}

export default GoalProgress;
