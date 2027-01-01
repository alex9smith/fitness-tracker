import { Link, useLoaderData } from "react-router";
import { isDue } from "../Bikes/Bikes";
import GarminSync from "../GarminSync/GarminSync";
import GoalProgress from "../GoalProgress/GoalProgress";
import RideList from "../Rides/RideList";

function Home() {
  const { goals, rides, garmin, bikes } = useLoaderData();
  const due = bikes.flatMap((bike) =>
    bike.parts.filter(isDue).map((part) => `${part.name} on ${bike.name}`)
  );
  const hasGoals = goals.some(
    ({ current }) => current.rides_target || current.distance_target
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
      <div className="goal-cards">
        {goals.map((period) => (
          <GoalProgress key={period.period} goals={period} />
        ))}
      </div>
      {!hasGoals && (
        <p>
          <Link to="/goals">Set a goal</Link> to see your progress here.
        </p>
      )}
      <section className="panel">
        <div className="row">
          <h2 style={{ flex: 1 }}>Latest rides</h2>
          <Link to="/rides">All rides</Link>
        </div>
        {rides.length ? (
          <RideList rides={rides} />
        ) : (
          <p>
            There are no rides yet. <Link to="/add">Add a ride</Link>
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
