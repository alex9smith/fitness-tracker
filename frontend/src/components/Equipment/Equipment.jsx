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

import "./Equipment.css";

// Everything that differs between the kinds in api/app/sports.py.
const kinds = {
  bike: {
    title: "Bikes",
    add: "Add a bike",
    edit: "Edit bike",
    remove: "Delete bike",
    activity: "ride",
    without: "without a bike",
    usedFor: "Used for new outdoor rides",
    hint: "Add a bike to see how far it has gone, and when its chain or tyres need replacing.",
    hasParts: true,
  },
  shoes: {
    title: "Running shoes",
    add: "Add shoes",
    edit: "Edit shoes",
    remove: "Delete shoes",
    activity: "run",
    without: "without shoes",
    usedFor: "Used for new runs",
    hint: "Add your shoes to see how far they have gone, and when to replace them.",
    hasParts: false,
  },
};

function isDue({ every, distance }) {
  return every !== null && distance >= every;
}

function isWornOut({ replace_after, distance }) {
  return isDue({ every: replace_after, distance });
}

// The names of everything that needs doing or replacing.
export function findDue(equipment) {
  const used = equipment.filter((item) => !item.is_retired);
  return {
    parts: used.flatMap((item) =>
      item.parts.filter(isDue).map((part) => `${part.name} on ${item.name}`)
    ),
    items: used.filter(isWornOut).map((item) => item.name),
  };
}

function Equipment() {
  const [data, setData] = useState(useLoaderData());
  const { units } = useUser();
  // What the open dialog is for: { type, kind, item, part }.
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState(null);

  // For the buttons that don't open a dialog.
  async function onChange(item, changes) {
    setError(null);
    try {
      setData(await apiClient.changeEquipment(item.id, changes));
    } catch (changeError) {
      setError(changeError.message);
    }
  }

  return (
    <div className="stack">
      <h1>Equipment</h1>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      {Object.entries(kinds).map(([kind, { title, add, hint }]) => {
        const items = data.equipment.filter((item) => item.kind === kind);
        return (
          <section key={kind} className="stack" aria-label={title}>
            <div className="row">
              <h2 style={{ flex: 1 }}>{title}</h2>
              <button
                type="button"
                className="button button-primary"
                onClick={() => setDialog({ type: "item", kind })}
              >
                {add}
              </button>
            </div>
            {items.length === 0 && <p>{hint}</p>}
            {items.map((item) => (
              <Item
                key={item.id}
                item={item}
                without={data.without[kind]}
                units={units}
                onOpen={(type, part) => setDialog({ type, kind, item, part })}
                onChange={(changes) => onChange(item, changes)}
              />
            ))}
          </section>
        );
      })}
      {dialog && (
        <EquipmentDialog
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

function Item({ item, without, units, onOpen, onChange }) {
  const kind = kinds[item.kind];
  const button = (label, onClick) => (
    <button type="button" className="button" onClick={onClick}>
      {label}
    </button>
  );
  return (
    <section className="panel stack" aria-label={item.name}>
      <div className="row">
        <div style={{ flex: 1 }}>
          <h3>{item.name}</h3>
          <span className="muted">
            {formatCount(item.activities, kind.activity)}
            {item.replace_after !== null &&
              ` · Replace after ${formatDistance(item.replace_after, units)}`}
            {item.is_default && ` · ${kind.usedFor}`}
            {item.is_retired && " · Retired"}
          </span>
          {!item.is_retired && isWornOut(item) && (
            <strong className="part-due"> · Time to replace</strong>
          )}
        </div>
        <strong className="equipment-distance">
          {formatDistance(item.distance, units)}
        </strong>
      </div>
      {!item.is_retired && (
        <>
          <Wear distance={item.distance} every={item.replace_after} />
          <ul className="parts">
            {item.parts.map((part) => (
              <Part
                key={part.id}
                part={part}
                units={units}
                onEdit={() => onOpen("part", part)}
                onDone={() => onOpen("done", part)}
              />
            ))}
          </ul>
        </>
      )}
      <div className="row">
        {item.is_retired ? (
          button("Use again", () => onChange({ is_retired: false }))
        ) : (
          <>
            {kind.hasParts && button("Add a part", () => onOpen("part"))}
            {!item.is_default &&
              button(`Use for new ${kind.activity}s`, () =>
                onChange({ is_default: true })
              )}
            {without > 0 &&
              button(
                `Add ${kind.activity}s ${kind.without}`,
                () => onOpen("activities")
              )}
            {button("Retire", () => onChange({ is_retired: true }))}
          </>
        )}
        {button(kind.edit, () => onOpen("item"))}
      </div>
    </section>
  );
}

// How much of its life has gone.
function Wear({ distance, every }) {
  return (
    every !== null && (
      <span className="part-space">
        <span
          className={isDue({ every, distance }) ? "part-bar part-bar-due" : "part-bar"}
          style={{ width: `${Math.min(100, (distance / every) * 100)}%` }}
        />
      </span>
    )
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
      <Wear distance={distance} every={every} />
    </li>
  );
}

// Today, where the user is.
function today(timezone) {
  return new Date().toLocaleDateString("sv", { timeZone: timezone ?? "UTC" });
}

function EquipmentDialog({ type, kind: kindName, item, part, units, onClose, onSaved }) {
  const { timezone } = useUser();
  const [error, setError] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const kind = kinds[kindName];
  const isItem = type === "item";
  // What is being changed. Nothing when adding something new.
  const old = isItem ? item : part;
  const title = {
    item: old ? kind.edit : kind.add,
    part: old ? "Edit part" : "Add a part",
    done: `${part?.name} is done`,
    activities: `Add ${kind.activity}s ${kind.without}`,
  }[type];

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
    if (type === "activities") {
      run(apiClient.addActivitiesToEquipment(item.id, form.get("since") || null));
      return;
    }
    // A distance that still says what it did isn't sent, because what it shows is rounded.
    const distance = (name) => {
      const input = e.currentTarget.elements[name];
      return old && input.value === input.defaultValue
        ? {}
        : { [name]: fromDistance(Number(input.value), units) || null };
    };
    if (isItem) {
      const { distance_before: before } = distance("distance_before");
      const values = {
        name: form.get("name"),
        ...(before !== undefined && { distance_before: before ?? 0 }),
        ...(!kind.hasParts && distance("replace_after")),
      };
      run(
        item
          ? apiClient.changeEquipment(item.id, values)
          : apiClient.addEquipment({ kind: kindName, ...values })
      );
    } else {
      const values = {
        name: form.get("name"),
        since: form.get("since"),
        ...distance("every"),
      };
      run(
        part ? apiClient.changePart(part.id, values) : apiClient.addPart(item.id, values)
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
        title={`Delete ${old.name}?`}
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
                  isItem
                    ? apiClient.deleteEquipment(item.id)
                    : apiClient.deletePart(part.id)
                )
              }
            >
              {isItem ? kind.remove : "Delete part"}
            </button>
          </>
        }
      >
        <span>
          {isItem
            ? `${kind.hasParts ? "Its parts are deleted too. " : ""}The ${kind.activity}s stay, ${kind.without}. You can't undo this.`
            : "You can't undo this."}
        </span>
        {message}
      </Dialog>
    );
  }

  return (
    <Dialog
      title={title}
      onClose={onClose}
      footer={
        <>
          {old && type !== "done" && (
            <button
              type="button"
              className="button button-danger"
              onClick={() => setIsDeleting(true)}
            >
              Delete
            </button>
          )}
          <button form="equipment-form" className="button button-primary">
            Save
          </button>
        </>
      }
    >
      <form id="equipment-form" className="stack" onSubmit={onSubmit}>
        {(isItem || type === "part") && (
          <label className="field">
            Name
            <input
              name="name"
              className="input"
              maxLength={200}
              required
              placeholder={type === "part" ? "Such as chain, or brake pads" : ""}
              defaultValue={old?.name}
            />
          </label>
        )}
        {isItem && (
          <label className="field">
            Distance before using this app ({units})
            <input
              name="distance_before"
              type="number"
              className="input"
              min="0"
              step="any"
              defaultValue={shown(item?.distance_before)}
            />
          </label>
        )}
        {isItem && !kind.hasParts && (
          <label className="field">
            Replace after ({units})
            <input
              name="replace_after"
              type="number"
              className="input"
              min="1"
              step="any"
              placeholder="Leave empty to only count the distance"
              defaultValue={shown(item?.replace_after)}
            />
          </label>
        )}
        {type === "activities" && (
          <label className="field">
            From
            <input name="since" type="date" className="input" />
            <span className="muted">Leave empty to add them all.</span>
          </label>
        )}
        {(type === "part" || type === "done") && (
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

export default Equipment;
