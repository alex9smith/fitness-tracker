import { lazy, Suspense, useState } from "react";
import { useLoaderData, useNavigate, useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatDistance,
  formatDuration,
  formatHeight,
  formatLocal,
  formatNumber,
  formatSpeed,
} from "../../services/format";
import { measures } from "../../services/measures";
import Dialog from "../Dialog/Dialog";
import { useUser } from "../Layout/Layout";
import HeartRateZones from "../HeartRateZones/HeartRateZones";
import RideForm, { readChanges } from "../RideForm/RideForm";

import "./Ride.css";

// The map library is large, and only this page needs it.
const RideMap = lazy(() => import("../RideMap/RideMap"));
const RideCharts = lazy(() => import("../RideCharts/RideCharts"));

function Ride() {
  const { ride, recording, config, bikes } = useLoaderData();
  const { units } = useUser();
  const [dialog, setDialog] = useState(null);
  // The point of the recording under the mouse, on any chart.
  const [point, setPoint] = useState(null);
  const bike = bikes.find(({ id }) => id === ride.bike_id);
  const recorded = measures.filter(({ key }) => recording[key]);

  const numbers = [
    ["Distance", ride.distance, formatDistance(ride.distance, units)],
    ["Moving time", ride.moving_time, formatDuration(ride.moving_time)],
    [
      "Total time",
      ride.duration !== ride.moving_time ? ride.duration : null,
      formatDuration(ride.duration),
    ],
    ["Average speed", ride.average_speed, formatSpeed(ride.average_speed, units)],
    ["Top speed", ride.max_speed, formatSpeed(ride.max_speed, units)],
    ["Climbing", ride.ascent, formatHeight(ride.ascent, units)],
    [
      "Average heart rate",
      ride.average_heart_rate,
      formatNumber(ride.average_heart_rate, "bpm"),
    ],
    [
      "Top heart rate",
      ride.max_heart_rate,
      formatNumber(ride.max_heart_rate, "bpm"),
    ],
    [
      "Average cadence",
      ride.average_cadence,
      formatNumber(ride.average_cadence, "rpm"),
    ],
    ["Average power", ride.average_power, formatNumber(ride.average_power, "W")],
    ["Calories", ride.calories, formatNumber(ride.calories, "kcal")],
  ].filter(([, value]) => value !== null);

  return (
    <div className="stack">
      <div className="row">
        <div style={{ flex: 1 }}>
          <h1>{ride.name}</h1>
          <span className="muted">
            {formatLocal(ride.local_start, {
              dateStyle: "full",
              timeStyle: "short",
            })}
            {ride.indoor && " · Indoor"}
            {bike && ` · ${bike.name}`}
            {ride.source === "manual" && " · Added by hand"}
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

      <dl className="panel ride-numbers">
        {numbers.map(([label, , text]) => (
          <div key={label}>
            <dt className="muted">{label}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      {ride.notes && <p className="panel ride-notes">{ride.notes}</p>}

      <Suspense fallback={<div className="panel">Loading…</div>}>
        {recording.latitude && (
          <RideMap
            key={ride.id}
            recording={recording}
            measures={recorded}
            styleUrl={config.map_style_url}
            units={units}
            point={point}
          />
        )}
        {recorded.length > 0 && (
          <RideCharts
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
          <a href={apiClient.getFileUrl(ride.id)} download>
            Download the original file
          </a>
        </p>
      )}
      {dialog === "edit" && (
        <EditDialog
          ride={ride}
          bikes={bikes}
          units={units}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "delete" && (
        <DeleteDialog ride={ride} onClose={() => setDialog(null)} />
      )}
    </div>
  );
}

function EditDialog({ ride, bikes, units, onClose }) {
  const { revalidate } = useRevalidator();
  const [error, setError] = useState(null);
  const isManual = ride.source === "manual";

  async function onSubmit(e) {
    e.preventDefault();
    try {
      const changes = readChanges(e.currentTarget, units, isManual);
      await apiClient.changeRide(ride.id, changes);
      await revalidate();
      onClose();
    } catch (saveError) {
      setError(saveError.message);
    }
  }

  return (
    <Dialog
      title="Edit ride"
      onClose={onClose}
      footer={
        <button form="edit-ride" className="button button-primary">
          Save
        </button>
      }
    >
      <form id="edit-ride" className="stack" onSubmit={onSubmit}>
        <RideForm ride={ride} bikes={bikes} isManual={isManual} />
        {error && (
          <div role="alert" className="notice-danger">
            {error}
          </div>
        )}
      </form>
    </Dialog>
  );
}

function DeleteDialog({ ride, onClose }) {
  const navigate = useNavigate();
  const [error, setError] = useState(null);

  async function onDelete() {
    try {
      await apiClient.deleteRide(ride.id);
      navigate("/rides", { replace: true });
    } catch (deleteError) {
      setError(deleteError.message);
    }
  }

  return (
    <Dialog
      title="Delete this ride?"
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
            Delete ride
          </button>
        </>
      }
    >
      <span>
        {ride.name} will be removed from your rides and goals. You can't undo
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

export default Ride;
