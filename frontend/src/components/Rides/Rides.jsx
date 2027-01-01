import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLoaderData, useLocation } from "react-router";
import { apiClient } from "../../services/apiClient";
import {
  formatCount,
  formatDistance,
  formatDuration,
  formatLocal,
} from "../../services/format";
import { useUser } from "../Layout/Layout";
import RideList from "./RideList";

const types = [
  { search: "", label: "All" },
  { search: "?type=outdoor", label: "Outdoor" },
  { search: "?type=indoor", label: "Indoor" },
];

function Rides() {
  const data = useLoaderData();
  const { search } = useLocation();
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Rides</h1>
        <nav aria-label="Type of ride" className="row">
          {types.map((type) => (
            <NavLink
              key={type.label}
              to={`/rides${type.search}`}
              className={`button ${type.search === search ? "button-primary" : ""}`}
              aria-current={type.search === search ? "page" : undefined}
            >
              {type.label}
            </NavLink>
          ))}
        </nav>
        <Link to="/heatmap" className="button">
          Heatmap
        </Link>
        <Link to="/bikes" className="button">
          Bikes
        </Link>
      </div>
      {data.page.rides.length ? (
        // Starts again from the first page when the filter or the newest rides change.
        <Timeline key={`${search} ${data.page.rides[0].id}`} {...data} />
      ) : (
        <div className="panel">
          <p>There are no rides here yet.</p>
          <Link to="/add" className="button button-primary">
            Add a ride
          </Link>
        </div>
      )}
    </div>
  );
}

function Timeline({ page, months, indoor }) {
  const { units } = useUser();
  const [rides, setRides] = useState(page.rides);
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
      const more = await apiClient.getRides({ indoor, before: next });
      setRides((current) => [...current, ...more.rides]);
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

  const ridesByMonth = Object.groupBy(rides, (ride) =>
    ride.local_start.slice(0, 7)
  );
  return (
    <>
      {months
        .filter(({ month }) => ridesByMonth[month.slice(0, 7)])
        .map((total) => (
          <section key={total.month} className="panel">
            <div className="row">
              <h2 style={{ flex: 1 }}>
                {formatLocal(total.month, { month: "long", year: "numeric" })}
              </h2>
              <span className="muted">
                {formatCount(total.rides, "ride")} ·{" "}
                {formatDistance(total.distance, units)} ·{" "}
                {formatDuration(total.moving_time)}
              </span>
            </div>
            <RideList rides={ridesByMonth[total.month.slice(0, 7)]} />
          </section>
        ))}
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      {next && (
        <button ref={end} type="button" className="button" onClick={loadMore}>
          Show more rides
        </button>
      )}
    </>
  );
}

export default Rides;
