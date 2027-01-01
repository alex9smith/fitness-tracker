import { useState } from "react";
import { useLoaderData } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatCount,
  formatDistance,
  formatLocal,
  fromDistance,
  toDistance,
} from "../../services/format";
import Dialog from "../Dialog/Dialog";
import { useUser } from "../Layout/Layout";

import "./Bikes.css";

export function isDue({ every, distance }) {
  return every !== null && distance >= every;
}

function Bikes() {
  const [data, setData] = useState(useLoaderData());
  const { units } = useUser();
  // What the open dialog is for: { type, bike, part }.
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState(null);
  const { bikes, rides_without_bike: unused } = data;

  // For the buttons that don't open a dialog.
  async function run(change) {
    setError(null);
    try {
      setData(await change);
    } catch (changeError) {
      setError(changeError.message);
    }
  }

  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Bikes</h1>
        <button
          type="button"
          className="button button-primary"
          onClick={() => setDialog({ type: "bike" })}
        >
          Add a bike
        </button>
      </div>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      {bikes.length === 0 && (
        <p>
          Add a bike to see how far it has gone, and when its chain or tyres
          need replacing.
        </p>
      )}
      {bikes.map((bike) => (
        <section key={bike.id} className="panel stack" aria-label={bike.name}>
          <div className="row">
            <div style={{ flex: 1 }}>
              <h2>{bike.name}</h2>
              <span className="muted">
                {formatCount(bike.rides, "ride")}
                {bike.is_default && " · Used for new outdoor rides"}
              </span>
            </div>
            <strong className="bike-distance">
              {formatDistance(bike.distance, units)}
            </strong>
          </div>
          <ul className="parts">
            {bike.parts.map((part) => (
              <Part
                key={part.id}
                part={part}
                units={units}
                onEdit={() => setDialog({ type: "part", bike, part })}
                onDone={() => setDialog({ type: "done", part })}
              />
            ))}
          </ul>
          <div className="row">
            <button
              type="button"
              className="button"
              onClick={() => setDialog({ type: "part", bike })}
            >
              Add a part
            </button>
            {!bike.is_default && (
              <button
                type="button"
                className="button"
                onClick={() =>
                  run(apiClient.changeBike(bike.id, { is_default: true }))
                }
              >
                Use for new rides
              </button>
            )}
            {unused > 0 && (
              <button
                type="button"
                className="button"
                onClick={() => run(apiClient.addRidesToBike(bike.id))}
              >
                Add {formatCount(unused, "ride")} without a bike
              </button>
            )}
            <button
              type="button"
              className="button"
              onClick={() => setDialog({ type: "bike", bike })}
            >
              Edit bike
            </button>
          </div>
        </section>
      ))}
      {dialog && (
        <BikesDialog
          {...dialog}
          units={units}
          onClose={() => setDialog(null)}
          onSaved={(saved) => {
            setData(saved);
            setDialog(null);
          }}
        />
      )}
    </div>
  );
}

function Part({ part, units, onEdit, onDone }) {
  const { name, distance, every, since } = part;
  const isPartDue = isDue(part);
  const inUnits = (metres) => formatDistance(metres, units);
  return (
    <li>
      <div className="row">
        <span style={{ flex: 1 }}>
          <strong>{name}</strong>
          {isPartDue && <strong className="part-due"> · Due now</strong>}
          <br />
          <span className="muted">
            {inUnits(distance)}
            {every !== null && ` of ${inUnits(every)}`} since{" "}
            {formatLocal(`${since}T00:00:00`, { dateStyle: "medium" })}
          </span>
        </span>
        <button
          type="button"
          className="button"
          aria-label={`${name} is done`}
          onClick={onDone}
        >
          Done
        </button>
        <button
          type="button"
          className="button"
          aria-label={`Edit ${name}`}
          onClick={onEdit}
        >
          Edit
        </button>
      </div>
      {every !== null && (
        <span className="part-space">
          <span
            className={isPartDue ? "part-bar part-bar-due" : "part-bar"}
            style={{ width: `${Math.min(100, (distance / every) * 100)}%` }}
          />
        </span>
      )}
    </li>
  );
}

const titles = {
  bike: ["Add a bike", "Edit bike"],
  part: ["Add a part", "Edit part"],
};

// Today, where the user is.
function today(timezone) {
  return new Date().toLocaleDateString("sv", { timeZone: timezone ?? "UTC" });
}

function BikesDialog({ type, bike, part, units, onClose, onSaved }) {
  const { timezone } = useUser();
  const [error, setError] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const item = type === "bike" ? bike : part;

  async function run(change) {
    setError(null);
    try {
      onSaved(await change);
    } catch (saveError) {
      setError(saveError.message);
    }
  }

  function onSubmit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (type === "done") {
      run(apiClient.changePart(part.id, { since: form.get("since") }));
      return;
    }
    // A distance that still says what it did isn't sent, because what it shows is rounded.
    const distance = (name) => {
      const input = e.currentTarget.elements[name];
      return item && input.value === input.defaultValue
        ? {}
        : { [name]: fromDistance(Number(input.value), units) || null };
    };
    if (type === "bike") {
      const { distance_before: before } = distance("distance_before");
      const values = {
        name: form.get("name"),
        ...(before !== undefined && { distance_before: before ?? 0 }),
      };
      run(bike ? apiClient.changeBike(bike.id, values) : apiClient.addBike(values));
    } else {
      const values = {
        name: form.get("name"),
        since: form.get("since"),
        ...distance("every"),
      };
      run(
        part ? apiClient.changePart(part.id, values) : apiClient.addPart(bike.id, values)
      );
    }
  }

  const shown = (metres) =>
    metres ? Number(toDistance(metres, units).toFixed(1)) : "";
  const message = error && (
    <div role="alert" className="notice-danger">
      {error}
    </div>
  );

  if (isDeleting) {
    return (
      <Dialog
        title={`Delete ${item.name}?`}
        onClose={onClose}
        footer={
          <>
            <button type="button" className="button" onClick={onClose}>
              Keep it
            </button>
            <button
              type="button"
              className="button button-delete"
              onClick={() =>
                run(
                  type === "bike"
                    ? apiClient.deleteBike(bike.id)
                    : apiClient.deletePart(part.id)
                )
              }
            >
              Delete {type}
            </button>
          </>
        }
      >
        <span>
          {type === "bike"
            ? "Its parts are deleted too. Its rides stay, without a bike. You can't undo this."
            : "You can't undo this."}
        </span>
        {message}
      </Dialog>
    );
  }

  return (
    <Dialog
      title={type === "done" ? `${part.name} is done` : titles[type][item ? 1 : 0]}
      onClose={onClose}
      footer={
        <>
          {item && type !== "done" && (
            <button
              type="button"
              className="button button-danger"
              onClick={() => setIsDeleting(true)}
            >
              Delete
            </button>
          )}
          <button form="bikes-form" className="button button-primary">
            Save
          </button>
        </>
      }
    >
      <form id="bikes-form" className="stack" onSubmit={onSubmit}>
        {type !== "done" && (
          <label className="field">
            Name
            <input
              name="name"
              className="input"
              maxLength={200}
              required
              placeholder={type === "part" ? "Such as chain, or brake pads" : ""}
              defaultValue={item?.name}
            />
          </label>
        )}
        {type === "bike" && (
          <label className="field">
            Distance before using this app ({units})
            <input
              name="distance_before"
              type="number"
              className="input"
              min="0"
              step="any"
              defaultValue={shown(bike?.distance_before)}
            />
          </label>
        )}
        {type !== "bike" && (
          <label className="field">
            {type === "done" ? "Replaced or done on" : "New, or last done, on"}
            <input
              name="since"
              type="date"
              className="input"
              required
              defaultValue={type === "done" ? today(timezone) : (part?.since ?? today(timezone))}
            />
          </label>
        )}
        {type === "part" && (
          <label className="field">
            Needs doing every ({units})
            <input
              name="every"
              type="number"
              className="input"
              min="1"
              step="any"
              placeholder="Leave empty to only count the distance"
              defaultValue={shown(part?.every)}
            />
          </label>
        )}
        {type === "done" && (
          <span className="muted">
            Its distance starts again from 0, with the rides from that day on.
          </span>
        )}
        {message}
      </form>
    </Dialog>
  );
}

export default Bikes;
