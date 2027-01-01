import { Link } from "react-router";
import {
  formatDay,
  formatDistance,
  formatDuration,
  formatHeight,
} from "../../services/format";
import { useUser } from "../Layout/Layout";
import Thumbnail from "../Thumbnail/Thumbnail";

import "./ActivityList.css";

function ActivityList({ activities }) {
  const { units } = useUser();
  return (
    <ul className="activity-list">
      {activities.map((activity) => (
        <li key={activity.id}>
          <Link to={`/activities/${activity.id}`} className="activity-item">
            <Thumbnail points={activity.thumbnail} sport={activity.sport} />
            <span className="activity-item-name">
              <strong>{activity.name}</strong>
              <span className="muted">
                {formatDay(activity.local_start)}
                {activity.indoor && " · Indoor"}
              </span>
            </span>
            <span className="activity-item-numbers">
              <strong>{formatDistance(activity.distance, units)}</strong>
              <span className="muted">
                {formatDuration(activity.moving_time)}
                {activity.ascent !== null &&
                  ` · ${formatHeight(activity.ascent, units)} up`}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default ActivityList;
