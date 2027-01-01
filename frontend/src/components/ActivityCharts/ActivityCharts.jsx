import { useEffect, useRef, useState } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { formatClock, toDistance } from "../../services/format";
import { formatMeasure } from "../../services/measures";

import "./ActivityCharts.css";

const HEIGHT = 150;
const axis = {
  stroke: "#586073",
  font: '12px "Figtree Variable", sans-serif',
  grid: { stroke: "#dfe3eb", width: 1 },
  ticks: { show: false },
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
        <Chart
          key={measure.key}
          measure={measure}
          recording={recording}
          units={units}
          point={point}
          onMove={onMove}
        />
      ))}
    </section>
  );
}

function Chart({ measure, recording, units, point, onMove }) {
  const container = useRef(null);
  const move = useRef(onMove);
  move.current = onMove;
  const values = recording[measure.key];

  useEffect(() => {
    const element = container.current;
    const chart = new uPlot(
      {
        width: element.clientWidth,
        height: HEIGHT,
        legend: { show: false },
        cursor: {
          sync: { key: "activity" },
          drag: { x: false, y: false },
          y: false,
          points: { size: 8 },
        },
        scales: { x: { time: false }, y: { dir: measure.isReversed ? -1 : 1 } },
        axes: [
          {
            ...axis,
            grid: { show: false },
            values: (_, ticks) => ticks.map(formatClock),
            // Whole minutes, and up to an hour between labels.
            incrs: [60, 120, 300, 600, 900, 1800, 3600, 7200, 14400],
            space: 70,
            size: 30,
          },
          {
            ...axis,
            size: 46,
            ...(measure.steps && {
              incrs: measure.steps,
              values: (_, ticks) => ticks.map(measure.format),
            }),
          },
        ],
        series: [
          {},
          {
            stroke: "#2b4acb",
            width: 2,
            fill: measure.isFilled ? "#2b4acb1a" : undefined,
            points: { show: false },
          },
        ],
        hooks: {
          // Every chart hears about the move, and they all give the same point.
          setCursor: [(self) => move.current(self.cursor.idx ?? null)],
        },
      },
      [
        recording.time,
        values.map((value) =>
          value === null ? null : measure.convert(value, units)
        ),
      ],
      element
    );
    const observer = new ResizeObserver(() =>
      chart.setSize({ width: element.clientWidth, height: HEIGHT })
    );
    observer.observe(element);
    return () => {
      observer.disconnect();
      chart.destroy();
    };
  }, [recording, measure, units]);

  const value = point === null ? null : values[point];
  return (
    <div>
      <div className="row">
        <h2 className="activity-charts-title">
          {measure.label} ({measure.unit(units)})
        </h2>
        {value !== null && value !== undefined && (
          <strong>{formatMeasure(measure, value, units)}</strong>
        )}
      </div>
      <div ref={container} className="activity-chart" />
    </div>
  );
}

export default ActivityCharts;
