import { Link, useLoaderData } from "react-router";
import { sports } from "../../services/sports";
import { isDue } from "../Bikes/Bikes";
import GarminSync from "../GarminSync/GarminSync";
import GoalProgress from "../GoalProgress/GoalProgress";
import Icon from "../Icon/Icon";
import ActivityList from "../Activities/ActivityList";

function Home() {
  const { goals, activities, garmin, bikes } = useLoaderData();
  const due = bikes.flatMap((bike) =>
    bike.parts.filter(isDue).map((part) => `${part.name} on ${bike.name}`)
  );
  const used = goals.filter((item) => item.is_used);
  const hasGoals = used.some(({ periods }) =>
    periods.some(
      ({ current }) => current.activities_target || current.distance_target
    )
  );
  return (
    <div className="stack">
      <h1>Home</h1>
      {garmin.connected && <GarminSync initial={garmin} />}
      {due.length > 0 && (
        <div className="notice-danger">
          Due for maintenance: {due.join(", ")}.{" "}
          <Link to="/bikes">See your bikes</Link>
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
