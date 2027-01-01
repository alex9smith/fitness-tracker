import { lazy, Suspense, useState } from "react";
import { useLoaderData } from "react-router";
import { formatCount } from "../../services/format";

const HeatmapMap = lazy(() => import("./HeatmapMap"));

function Heatmap() {
  const { paths, config } = useLoaderData();
  const [year, setYear] = useState("");
  const years = [...new Set(paths.map((ride) => ride.local_start.slice(0, 4)))];
  const count = paths.filter((ride) => ride.local_start.startsWith(year)).length;
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Heatmap</h1>
        {paths.length > 0 && (
          <>
            <span className="muted">{formatCount(count, "ride")}</span>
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
          <HeatmapMap paths={paths} year={year} styleUrl={config.map_style_url} />
        </Suspense>
      ) : (
        <p>There are no rides with a route yet.</p>
      )}
    </div>
  );
}

export default Heatmap;
