import { Link } from "react-router";
import { formatClock } from "../../services/format";

import "./HeartRateZones.css";

// Time in each zone. The first one in the list is below zone 1, and only shows if the activity has any.
function HeartRateZones({ zones }) {
  const total = zones.reduce((sum, { seconds }) => sum + seconds, 0);
  return (
    <section className="panel stack" aria-label="Heart rate zones">
      <h2>Heart rate zones</h2>
      {total ? (
        <ul className="zones">
          {zones.map(({ number, starts_at: start, seconds }, index) => {
            if (number === 0 && !seconds) {
              return null;
            }
            const next = zones[index + 1]?.starts_at;
            const percent = Math.round((seconds / total) * 100);
            return (
              <li key={number}>
                <span>
                  <strong>{number ? `Zone ${number}` : "Below"}</strong>{" "}
                  <span className="muted">
                    {number === 0 && `under ${next} bpm`}
                    {number > 0 &&
                      (next ? `${start}–${next - 1} bpm` : `${start} bpm and over`)}
                  </span>
                </span>
                <span className="zone-space">
                  <span className="zone-bar" style={{ width: `${percent}%` }} />
                </span>
                <span className="zone-time">
                  {formatClock(seconds)}{" "}
                  <span className="muted">{percent}%</span>
                </span>
              </li>
            );
          })}
        </ul>
      ) : (
        <span>
          <Link to="/settings">Set your highest heart rate</Link> to see how
          long you spent in each zone.
        </span>
      )}
    </section>
  );
}

export default HeartRateZones;
