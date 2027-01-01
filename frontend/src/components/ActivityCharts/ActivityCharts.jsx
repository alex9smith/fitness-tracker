import { useState } from "react";
import { formatClock, toDistance } from "../../services/format";
import LineChart from "../LineChart/LineChart";

import "./ActivityCharts.css";

const timeAxis = {
  values: (_, ticks) => ticks.map(formatClock),
  // Whole minutes, and up to an hour between labels.
  incrs: [60, 120, 300, 600, 900, 1800, 3600, 7200, 14400],
};

// One chart for each measure, above each other, because they have different scales. They share the line under the mouse.
function ActivityCharts({ recording, measures, units, onPoint }) {
  const [point, setPoint] = useState(null);

  function onMove(index) {
    setPoint(index);
    onPoint(index);
  }

  const where =
    point !== null &&
    [
      recording.distance?.[point] != null &&
        `${toDistance(recording.distance[point], units).toFixed(1)} ${units}`,
      formatClock(recording.time[point]),
    ]
      .filter(Boolean)
      .join(" · ");

  return (
    <section className="panel stack" aria-label="Charts">
      <div className="muted activity-charts-where">
        {where || "Point at a chart to see that moment on the map."}
      </div>
      {measures.map((measure) => (
        <LineChart
          key={measure.key}
          measure={measure}
          x={recording.time}
          xAxis={timeAxis}
          values={recording[measure.key]}
          units={units}
          point={point}
          onMove={onMove}
        />
      ))}
    </section>
  );
}

export default ActivityCharts;
