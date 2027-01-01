import { Link, useLoaderData } from "react-router";
import { sports } from "../../services/sports";
import { findDue } from "../Equipment/Equipment";
import GarminSync from "../GarminSync/GarminSync";
import GoalProgress from "../GoalProgress/GoalProgress";
import Icon from "../Icon/Icon";
import ActivityList from "../Activities/ActivityList";

function Home() {
  const { goals, activities, garmin, equipment } = useLoaderData();
  const due = findDue(equipment);
  const used = goals.filter((item) => item.is_used);
  const hasGoals = used.some(({ periods }) =>
    periods.some(
      ({ current }) => current.activities_target || current.distance_target
    )
  );
  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ flex: 1 }}>Home</h1>
        <Link to="/settings" className="button only-phone">
          Settings
        </Link>
      </div>
      {garmin.connected && <GarminSync initial={garmin} />}
      {(due.parts.length > 0 || due.items.length > 0) && (
        <div className="notice-danger">
          {due.parts.length > 0 && `Due for maintenance: ${due.parts.join(", ")}. `}
          {due.items.length > 0 && `Time to replace: ${due.items.join(", ")}. `}
          <Link to="/equipment">See your equipment</Link>
        </div>
      )}
      {used.map(({ sport, periods }) => (
        <section key={sport} className="stack" aria-label={sports[sport].name}>
          {used.length > 1 && (
            <h2 className="row">
              <Icon name={sports[sport].icon} size={22} />
              {sports[sport].name}
            </h2>
          )}
          <div className="goal-cards">
            {periods.map((period) => (
              <GoalProgress key={period.period} sport={sport} goals={period} />
            ))}
          </div>
        </section>
      ))}
      <p>
        {hasGoals ? (
          <Link to="/goals">Change your goals</Link>
        ) : (
          <>
            <Link to="/goals">Set a goal</Link> to see your progress here.
          </>
        )}
      </p>
      <section className="panel">
        <div className="row">
          <h2 style={{ flex: 1 }}>Latest activities</h2>
          <Link to="/activities">All activities</Link>
        </div>
        {activities.length ? (
          <ActivityList activities={activities} />
        ) : (
          <p>
            There are no activities yet. <Link to="/add">Add an activity</Link>
            {!garmin.connected && (
              <>
                {" "}
                or <Link to="/settings">connect to Garmin</Link>
              </>
            )}
          </p>
        )}
      </section>
    </div>
  );
}

export default Home;
