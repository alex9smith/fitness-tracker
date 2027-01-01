import { lazy, Suspense, useState } from "react";
import { useLoaderData } from "react-router";
import { formatCount } from "../../services/format";
import { sportKeys, sports } from "../../services/sports";

const HeatmapMap = lazy(() => import("./HeatmapMap"));

function Heatmap() {
  const { paths, config } = useLoaderData();
  const [year, setYear] = useState("");
  const [sport, setSport] = useState("");
  const done = sportKeys.filter((key) => paths.some((path) => path.sport === key));
  const years = [...new Set(paths.map((activity) => activity.local_start.slice(0, 4)))];
  const count = paths.filter(
    (activity) =>
      activity.local_start.startsWith(year) &&
      activity.sport.startsWith(sport)
  ).length;
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Heatmap</h1>
        {paths.length > 0 && (
          <>
            <span className="muted">{formatCount(count, "activity", "activities")}</span>
            {done.length > 1 && (
              <label>
                <span className="visually-hidden">Sport</span>
                <select
                  className="input"
                  value={sport}
                  onChange={(e) => setSport(e.target.value)}
                >
                  <option value="">All sports</option>
                  {done.map((key) => (
                    <option key={key} value={key}>
                      {sports[key].name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              <span className="visually-hidden">Year</span>
              <select
                className="input"
                value={year}
                onChange={(e) => setYear(e.target.value)}
              >
                <option value="">All years</option>
                {years.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </label>
          </>
        )}
      </div>
      {paths.length ? (
        <Suspense fallback={<div className="panel">Loading…</div>}>
          <HeatmapMap paths={paths} year={year} sport={sport} styleUrl={config.map_style_url} />
        </Suspense>
      ) : (
        <p>There are no activities with a route yet.</p>
      )}
    </div>
  );
}

export default Heatmap;
