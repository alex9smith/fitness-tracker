import { Link } from "react-router";
import {
  formatDay,
  formatDistance,
  formatDuration,
  formatHeight,
} from "../../services/format";
import { useUser } from "../Layout/Layout";
import RideRoute from "../RideRoute/RideRoute";

import "./RideList.css";

function RideList({ rides }) {
  const { units } = useUser();
  return (
    <ul className="ride-list">
      {rides.map((ride) => (
        <li key={ride.id}>
          <Link to={`/rides/${ride.id}`} className="ride-item">
            <RideRoute route={ride.route} />
            <span className="ride-item-name">
              <strong>{ride.name}</strong>
              <span className="muted">
                {formatDay(ride.local_start)}
                {ride.indoor && " · Indoor"}
              </span>
            </span>
            <span className="ride-item-numbers">
              <strong>{formatDistance(ride.distance, units)}</strong>
              <span className="muted">
                {formatDuration(ride.moving_time)}
                {ride.ascent !== null &&
                  ` · ${formatHeight(ride.ascent, units)} up`}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default RideList;
