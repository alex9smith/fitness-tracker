import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Link, useBlocker, useLoaderData, useNavigate } from "react-router";
import { apiClient } from "../../services/apiClient";
import { formatDistance, formatHeight, toDistance } from "../../services/format";
import { elevation } from "../../services/measures";
import { flattenLegs } from "../../services/route";
import Dialog from "../Dialog/Dialog";
import { useUser } from "../Layout/Layout";
import PlaceSearch from "../PlaceSearch/PlaceSearch";
import SportSelect from "../SportSelect/SportSelect";
import { usePlan } from "./usePlan";

import "./RoutePlanner.css";

// The map and chart libraries are large.
const PlannerMap = lazy(() => import("./PlannerMap"));
const LineChart = lazy(() => import("../LineChart/LineChart"));

const MOST_WAYPOINTS = 100;
const distanceAxis = {};
const noLegs = [];

function RoutePlanner() {
  const { route } = useLoaderData();
  // Starts again for another route.
  return <Planner key={route?.id ?? "new"} />;
}

function Planner() {
  const { route, near = [], latestSport, config } = useLoaderData();
  const { units, home } = useUser();
  const navigate = useNavigate();
  const [saved, setSaved] = useState(
    () => route && { name: route.name, sport: route.sport, waypoints: route.waypoints }
  );
  const [name, setName] = useState(route?.name ?? "");
  const [sport, setSport] = useState(route?.sport ?? latestSport);
  const [waypoints, setWaypoints] = useState(route?.waypoints ?? []);
  const [earlier, setEarlier] = useState([]);
  const [status, setStatus] = useState({});
  const [isSaving, setIsSaving] = useState(false);
  const [dialog, setDialog] = useState(null);
  const [point, setPoint] = useState(null);
  const { plan, error, isCurrent, isPlanning, retry } = usePlan(
    sport,
    waypoints,
    route ?? null
  );

  const hasChanges = saved
    ? saved.name !== name || saved.sport !== sport || saved.waypoints !== waypoints
    : waypoints.length > 0;
  // Set just before leaving on purpose.
  const isLeaving = useRef(false);
  const blocker = useBlocker(() => hasChanges && !isLeaving.current);
  useEffect(() => {
    if (!hasChanges) {
      return;
    }
    const ask = (event) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [hasChanges]);

  const legs = plan?.legs ?? noLegs;
  const line = useMemo(() => flattenLegs(legs), [legs]);
  const along = useMemo(
    () => line.distance.map((metres) => toDistance(metres, units)),
    [line, units]
  );

  function change(newWaypoints) {
    if (newWaypoints.length > MOST_WAYPOINTS) {
      setStatus({ error: `A route can have up to ${MOST_WAYPOINTS} points.` });
      return;
    }
    setStatus({});
    setPoint(null);
    setEarlier([...earlier, waypoints]);
    setWaypoints(newWaypoints);
  }

  function undo() {
    setStatus({});
    setPoint(null);
    setWaypoints(earlier.at(-1));
    setEarlier(earlier.slice(0, -1));
  }

  const add = ({ latitude, longitude, name: placeName }) =>
    change([...waypoints, { latitude, longitude, name: placeName }]);

  async function save(e) {
    e.preventDefault();
    setStatus({});
    setIsSaving(true);
    const changed = { name: name.trim(), sport, waypoints };
    try {
      if (route) {
        await apiClient.changeRoute(route.id, changed);
        setName(changed.name);
        setSaved(changed);
        setStatus({ message: "Saved" });
      } else {
        const { id } = await apiClient.addRoute(changed);
        isLeaving.current = true;
        navigate(`/routes/${id}`, { replace: true });
      }
    } catch (saveError) {
      setStatus({ error: saveError.message });
    }
    setIsSaving(false);
  }

  const numbers = [
    ["Distance", plan && formatDistance(plan.distance, units)],
    ["Climbing", plan && formatHeight(plan.ascent, units)],
    ["Descent", plan && formatHeight(plan.descent, units)],
  ];

  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>{route ? saved.name : "Plan a route"}</h1>
        <Link to="/routes">All routes</Link>
      </div>
      <div className="planner">
        <div className="panel stack">
          <Suspense fallback={<div className="planner-map">Loading…</div>}>
            <PlannerMap
              styleUrl={config.map_style_url}
              near={pickView(route, home, near)}
              waypoints={waypoints}
              legs={legs}
              point={point === null ? null : line.points[point]}
              onAdd={(place, index) => change(waypoints.toSpliced(index, 0, place))}
              onMove={(index, place) =>
                change(waypoints.with(index, { ...place, name: "" }))
              }
            />
          </Suspense>
          <dl className="planner-numbers" data-old={!isCurrent}>
            {numbers.map(([label, value]) => (
              <div key={label}>
                <dt className="muted">{label}</dt>
                <dd>{value ?? "–"}</dd>
              </div>
            ))}
          </dl>
          {(error ?? status.error) && (
            <div role="alert" className="notice-danger">
              {error ?? status.error}
            </div>
          )}
          {error && (
            <button type="button" className="button" onClick={retry}>
              Try again
            </button>
          )}
          <span className="muted">
            {waypoints.length === 0
              ? "Click the map where the route starts."
              : "Click the map to go there next, or the line to add a point in between. Drag a point to move it."}
          </span>
          {plan && plan.ascent !== null && (
            <Suspense fallback={null}>
              <LineChart
                measure={elevation}
                x={along}
                xAxis={distanceAxis}
                values={line.elevation}
                units={units}
                point={point}
                onMove={setPoint}
              />
            </Suspense>
          )}
        </div>

        <div className="stack">
          <section className="panel stack" aria-label="Route">
            <form className="stack" onSubmit={save}>
              <label className="field">
                Sport
                <SportSelect value={sport} onChange={setSport} />
              </label>
              <label className="field">
                Name
                <input
                  className="input"
                  maxLength={200}
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
              <div className="row">
                <button
                  className="button button-primary"
                  disabled={
                    isSaving || !hasChanges || !isCurrent || waypoints.length < 2
                  }
                >
                  Save route
                </button>
                {route && (
                  <button
                    type="button"
                    className="button button-danger"
                    onClick={() => setDialog("delete")}
                  >
                    Delete
                  </button>
                )}
                <span role="status">
                  {isPlanning ? "Finding the way…" : status.message}
                </span>
              </div>
            </form>
            {route && !hasChanges && (
              <>
                <a
                  href={apiClient.getGpxUrl(route.id)}
                  className="button"
                  download
                >
                  Download as GPX
                </a>
                <Link to={`/add?route=${route.id}`} className="button">
                  Add an activity on this route
                </Link>
              </>
            )}
          </section>

          <section className="panel stack" aria-label="Points">
            <h2>Points</h2>
            <div className="row">
              {home ? (
                <button type="button" className="button" onClick={() => add({ ...home, name: "Home" })}>
                  Add home
                </button>
              ) : (
                <Link to="/settings">Set your home address</Link>
              )}
              <button
                type="button"
                className="button"
                disabled={waypoints.length < 2}
                onClick={() => add(waypoints[0])}
              >
                Back to start
              </button>
              <button
                type="button"
                className="button"
                disabled={!earlier.length}
                onClick={undo}
              >
                Undo
              </button>
              <button
                type="button"
                className="button"
                disabled={!waypoints.length}
                onClick={() => change([])}
              >
                Clear
              </button>
            </div>
            {waypoints.length > 0 && (
              <ol className="waypoints">
                {waypoints.map((place, index) => (
                  <li key={index} className="waypoint">
                    <span className="waypoint-number" aria-hidden="true">
                      {index + 1}
                    </span>
                    <span className="waypoint-name">
                      {place.name || (index ? `Point ${index + 1}` : "Start")}
                    </span>
                    <button
                      type="button"
                      className="button"
                      aria-label={`Remove point ${index + 1}`}
                      onClick={() => change(waypoints.toSpliced(index, 1))}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ol>
            )}
            <PlaceSearch label="Add an address or place" onChoose={add} />
          </section>
        </div>
      </div>

      {dialog === "delete" && (
        <DeleteDialog
          route={{ ...route, name: saved.name }}
          onClose={() => setDialog(null)}
          onDeleted={() => {
            isLeaving.current = true;
            navigate("/routes", { replace: true });
          }}
        />
      )}
      {blocker.state === "blocked" && (
        <Dialog
          title="Leave without saving?"
          onClose={blocker.reset}
          footer={
            <>
              <button type="button" className="button" onClick={blocker.reset}>
                Stay here
              </button>
              <button
                type="button"
                className="button button-delete"
                onClick={blocker.proceed}
              >
                Leave
              </button>
            </>
          }
        >
          <span>Your changes to this route will be lost.</span>
        </Dialog>
      )}
    </div>
  );
}

// The [longitude, latitude] points that the map shows at first.
function pickView(route, home, near) {
  if (route) {
    return route.legs.flat().map(([latitude, longitude]) => [longitude, latitude]);
  }
  return home
    ? [[home.longitude, home.latitude]]
    : near.map(([latitude, longitude]) => [longitude, latitude]);
}

function DeleteDialog({ route, onClose, onDeleted }) {
  const [error, setError] = useState(null);

  async function onDelete() {
    try {
      await apiClient.deleteRoute(route.id);
      onDeleted();
    } catch (deleteError) {
      setError(deleteError.message);
    }
  }

  return (
    <Dialog
      title="Delete this route?"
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
            Delete route
          </button>
        </>
      }
    >
      <span>{route.name} will be removed from your routes.</span>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
    </Dialog>
  );
}

export default RoutePlanner;
