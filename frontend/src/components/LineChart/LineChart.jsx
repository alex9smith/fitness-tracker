import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { formatMeasure } from "../../services/measures";

import "./LineChart.css";

const HEIGHT = 150;
const axis = {
  stroke: "#586073",
  font: '12px "Figtree Variable", sans-serif',
  grid: { stroke: "#dfe3eb", width: 1 },
  ticks: { show: false },
};

// A chart of one measure. x has a number for each value, and xAxis has uPlot's options for showing them. Both have to
// stay the same object until they change. Charts on the same page share the line under the mouse.
function LineChart({ measure, x, xAxis, values, units, point, onMove }) {
  const container = useRef(null);
  const move = useRef(onMove);
  move.current = onMove;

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
            space: 70,
            size: 30,
            ...xAxis,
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
        x,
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
  }, [x, xAxis, values, measure, units]);

  const value = point === null ? null : values[point];
  return (
    <div>
      <div className="row">
        <h2 className="line-chart-title">
          {measure.label} ({measure.unit(units)})
        </h2>
        {value !== null && value !== undefined && (
          <strong>{formatMeasure(measure, value, units)}</strong>
        )}
      </div>
      <div ref={container} className="line-chart" />
    </div>
  );
}

export default LineChart;
