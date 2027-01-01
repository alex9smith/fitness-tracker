import { Link, useLoaderData } from "react-router";
import { apiClient } from "../../services/apiClient";
import { formatDistance, formatHeight } from "../../services/format";
import { sports } from "../../services/sports";
import { useUser } from "../Layout/Layout";
import Thumbnail from "../Thumbnail/Thumbnail";

import "./Routes.css";

function Routes() {
  const routes = useLoaderData();
  const { units } = useUser();
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Routes</h1>
        <Link to="/routes/new" className="button button-primary">
          Plan a route
        </Link>
      </div>
      <section className="panel">
        {routes.length === 0 && (
          <p>
            Plan a route on the map to see how far it is and how much it climbs.
            You can send it to a bike computer or watch, or use it when you add
            an activity by hand.
          </p>
        )}
        <ul className="routes">
          {routes.map(({ id, name, sport, distance, ascent, thumbnail }) => (
            <li key={id} className="routes-item">
              <Thumbnail points={thumbnail} sport={sport} />
              <div className="routes-name">
                <Link to={`/routes/${id}`}>{name}</Link>
                <span className="muted">
                  {[
                    sports[sport].name,
                    formatDistance(distance, units),
                    ascent !== null && `${formatHeight(ascent, units)} up`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </div>
              <a
                href={apiClient.getGpxUrl(id)}
                className="button"
                aria-label={`Download ${name} as GPX`}
                download
              >
                GPX
              </a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export default Routes;
