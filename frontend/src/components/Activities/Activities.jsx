import { useEffect, useRef, useState } from "react";
import { Link, useLoaderData, useLocation, useSearchParams } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatDistance,
  formatDuration,
  formatLocal,
} from "../../services/format";
import { countOf } from "../../services/sports";
import { useUser } from "../Layout/Layout";
import SportTabs from "../SportTabs/SportTabs";
import ActivityList from "./ActivityList";

const types = [
  { key: null, label: "All" },
  { key: "outdoor", label: "Outdoor" },
  { key: "indoor", label: "Indoor" },
];

function Activities() {
  const data = useLoaderData();
  const { search } = useLocation();
  const [query] = useSearchParams();
  const linkTo = (type) => {
    const changed = new URLSearchParams(query);
    if (type) {
      changed.set("type", type);
    } else {
      changed.delete("type");
    }
    return `/activities?${changed}`;
  };
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Activities</h1>
        <Link to="/heatmap" className="button">
          Heatmap
        </Link>
        <Link to="/bikes" className="button">
          Bikes
        </Link>
      </div>
      <div className="row activity-filters">
        {data.sports.length > 1 && (
          <SportTabs keys={data.sports} current={data.filters.sport} hasAll />
        )}
        <nav aria-label="Indoor or outdoor" className="row">
          {types.map(({ key, label }) => (
            <Link
              key={label}
              to={linkTo(key)}
              className={`button ${key === query.get("type") ? "button-primary" : ""}`}
              aria-current={key === query.get("type") ? "page" : undefined}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>
      {data.page.activities.length ? (
        // Starts again from the first page when the filter or the newest activities change.
        <Timeline key={`${search} ${data.page.activities[0].id}`} {...data} />
      ) : (
        <div className="panel">
          <p>There are no activities here yet.</p>
          <Link to="/add" className="button button-primary">
            Add an activity
          </Link>
        </div>
      )}
    </div>
  );
}

function Timeline({ page, months, filters }) {
  const { units } = useUser();
  const [activities, setActivities] = useState(page.activities);
  const [next, setNext] = useState(page.next);
  const [error, setError] = useState(null);
  const isLoading = useRef(false);
  const end = useRef(null);

  async function loadMore() {
    if (isLoading.current) {
      return;
    }
    isLoading.current = true;
    setError(null);
    try {
      const more = await apiClient.getActivities({ ...filters, before: next });
      setActivities((current) => [...current, ...more.activities]);
      setNext(more.next);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      isLoading.current = false;
    }
  }

  // Made again for each page, so a short page that leaves the end in view loads the next one too.
  useEffect(() => {
    if (!next) {
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => entry.isIntersecting && loadMore(),
      { rootMargin: "400px" }
    );
    observer.observe(end.current);
    return () => observer.disconnect();
  }, [next]);

  const activitiesByMonth = Object.groupBy(activities, (activity) =>
    activity.local_start.slice(0, 7)
  );
  return (
    <>
      {months
        .filter(({ month }) => activitiesByMonth[month.slice(0, 7)])
        .map((total) => (
          <section key={total.month} className="panel">
            <div className="row">
              <h2 style={{ flex: 1 }}>
                {formatLocal(total.month, { month: "long", year: "numeric" })}
              </h2>
              <span className="muted activity-totals">
                {total.sports.map((item) => (
                  <span key={item.sport}>
                    {countOf(item.sport, item.activities)} ·{" "}
                    {formatDistance(item.distance, units)} ·{" "}
                    {formatDuration(item.moving_time)}
                  </span>
                ))}
              </span>
            </div>
            <ActivityList activities={activitiesByMonth[total.month.slice(0, 7)]} />
          </section>
        ))}
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      {next && (
        <button ref={end} type="button" className="button" onClick={loadMore}>
          Show more activities
        </button>
      )}
    </>
  );
}

export default Activities;
