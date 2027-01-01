import { lazy, Suspense, useState } from "react";
import { Link, useLoaderData, useNavigate, useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatDistance,
  formatDuration,
  formatHeight,
  formatLocal,
  formatNumber,
  formatPace,
  formatSpeed,
} from "../../services/format";
import { getMeasures } from "../../services/measures";
import { sports } from "../../services/sports";
import Dialog from "../Dialog/Dialog";
import Icon from "../Icon/Icon";
import { useUser } from "../Layout/Layout";
import HeartRateZones from "../HeartRateZones/HeartRateZones";
import ActivityForm, { readChanges } from "../ActivityForm/ActivityForm";

import "./Activity.css";

// The map library is large, and only this page needs it.
const ActivityMap = lazy(() => import("../ActivityMap/ActivityMap"));
const ActivityCharts = lazy(() => import("../ActivityCharts/ActivityCharts"));

function Activity() {
  const { activity, recording, config, equipment, routes } = useLoaderData();
  const { units } = useUser();
  const [dialog, setDialog] = useState(null);
  // The point of the recording under the mouse, on any chart.
  const [point, setPoint] = useState(null);
  const used = equipment.find(({ id }) => id === activity.equipment_id);
  const route = routes.find(({ id }) => id === activity.route_id);
  const sport = sports[activity.sport];
  const showSpeed = sport.usesPace ? formatPace : formatSpeed;
  const recorded = getMeasures(activity.sport).filter(({ key }) => recording[key]);

  const numbers = [
    ["Distance", activity.distance, formatDistance(activity.distance, units)],
    ["Moving time", activity.moving_time, formatDuration(activity.moving_time)],
    [
      "Total time",
      activity.duration !== activity.moving_time ? activity.duration : null,
      formatDuration(activity.duration),
    ],
    [
      sport.usesPace ? "Average pace" : "Average speed",
      activity.average_speed,
      showSpeed(activity.average_speed, units),
    ],
    [
      sport.usesPace ? "Fastest pace" : "Top speed",
      activity.max_speed,
      showSpeed(activity.max_speed, units),
    ],
    ["Climbing", activity.ascent, formatHeight(activity.ascent, units)],
    [
      "Average heart rate",
      activity.average_heart_rate,
      formatNumber(activity.average_heart_rate, "bpm"),
    ],
    [
      "Top heart rate",
      activity.max_heart_rate,
      formatNumber(activity.max_heart_rate, "bpm"),
    ],
    [
      "Average cadence",
      activity.average_cadence,
      formatNumber(
        activity.average_cadence && activity.average_cadence * sport.cadence.times,
        sport.cadence.unit
      ),
    ],
    ["Average power", activity.average_power, formatNumber(activity.average_power, "W")],
    ["Calories", activity.calories, formatNumber(activity.calories, "kcal")],
  ].filter(([, value]) => value !== null);

  return (
    <div className="stack">
      <div className="row">
        <Icon name={sport.icon} size={28} />
        <div style={{ flex: 1 }}>
          <h1>{activity.name}</h1>
          <span className="muted">
            {formatLocal(activity.local_start, {
              dateStyle: "full",
              timeStyle: "short",
            })}
            {` · ${sport.name}`}
            {activity.indoor && " · Indoor"}
            {used && ` · ${used.name}`}
            {activity.source === "manual" && " · Added by hand"}
            {route && (
              <>
                {" · Route: "}
                <Link to={`/routes/${route.id}`}>{route.name}</Link>
              </>
            )}
          </span>
        </div>
        <button
          type="button"
          className="button"
          onClick={() => setDialog("edit")}
        >
          Edit
        </button>
        <button
          type="button"
          className="button button-danger"
          onClick={() => setDialog("delete")}
        >
          Delete
        </button>
      </div>

      <dl className="panel activity-numbers">
        {numbers.map(([label, , text]) => (
          <div key={label}>
            <dt className="muted">{label}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      {activity.notes && <p className="panel activity-notes">{activity.notes}</p>}

      <Suspense fallback={<div className="panel">Loading…</div>}>
        {recording.latitude && (
          <ActivityMap
            key={`${activity.id} ${activity.route_id}`}
            recording={recording}
            measures={recorded}
            styleUrl={config.map_style_url}
            units={units}
            point={point}
          />
        )}
        {recorded.length > 0 && (
          <ActivityCharts
            recording={recording}
            measures={recorded}
            units={units}
            onPoint={setPoint}
          />
        )}
      </Suspense>

      {recording.heart_rate && <HeartRateZones zones={recording.zones} />}

      {recording.time.length > 0 && (
        <p>
          <a href={apiClient.getFileUrl(activity.id)} download>
            Download the original file
          </a>
        </p>
      )}
      {dialog === "edit" && (
        <EditDialog
          activity={activity}
          equipment={equipment}
          routes={routes}
          units={units}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "delete" && (
        <DeleteDialog activity={activity} onClose={() => setDialog(null)} />
      )}
    </div>
  );
}

function EditDialog({ activity, equipment, routes, units, onClose }) {
  const { revalidate } = useRevalidator();
  const [error, setError] = useState(null);
  const isManual = activity.source === "manual";

  async function onSubmit(e) {
    e.preventDefault();
    try {
      const changes = readChanges(e.currentTarget, units, isManual);
      await apiClient.changeActivity(activity.id, changes);
      await revalidate();
      onClose();
    } catch (saveError) {
      setError(saveError.message);
    }
  }

  return (
    <Dialog
      title="Edit activity"
      onClose={onClose}
      footer={
        <button form="edit-activity" className="button button-primary">
          Save
        </button>
      }
    >
      <form id="edit-activity" className="stack" onSubmit={onSubmit}>
        <ActivityForm
          activity={activity}
          equipment={equipment}
          routes={routes}
          isManual={isManual}
        />
        {error && (
          <div role="alert" className="notice-danger">
            {error}
          </div>
        )}
      </form>
    </Dialog>
  );
}

function DeleteDialog({ activity, onClose }) {
  const navigate = useNavigate();
  const [error, setError] = useState(null);

  async function onDelete() {
    try {
      await apiClient.deleteActivity(activity.id);
      navigate("/activities", { replace: true });
    } catch (deleteError) {
      setError(deleteError.message);
    }
  }

  return (
    <Dialog
      title="Delete this activity?"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="button" onClick={onClose}>
            Keep it
          </button>
          <button
            type="button"
            className="button button-delete"
            onClick={onDelete}
          >
            Delete activity
          </button>
        </>
      }
    >
      <span>
        {activity.name} will be removed from your activities and goals. You can't undo
        this.
      </span>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
    </Dialog>
  );
}

export default Activity;
