import { useEffect, useState } from "react";
import { Link, useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import { formatAgo, formatCount } from "../../services/format";
import Icon from "../Icon/Icon";

const SECONDS_BETWEEN_CHECKS = 2;
const WARN_DAYS = 14;

// When the app last looked for new activities, and a button to look now.
function GarminSync({ initial }) {
  const { revalidate } = useRevalidator();
  const [garmin, setGarmin] = useState(initial);
  const [error, setError] = useState(null);
  // Only says what a sync found if this page saw it happen.
  const [hasFinished, setHasFinished] = useState(false);
  const { syncing } = garmin;

  // The page can load its data again at any time.
  useEffect(() => setGarmin(initial), [initial]);

  useEffect(() => {
    if (!syncing) {
      return;
    }
    let isStopped = false;
    const timer = setInterval(async () => {
      // A failed check is tried again at the next one.
      const latest = await apiClient.getGarmin().catch(() => null);
      if (!latest || isStopped) {
        return;
      }
      setGarmin(latest);
      if (!latest.syncing) {
        setHasFinished(true);
        revalidate();
      }
    }, SECONDS_BETWEEN_CHECKS * 1000);
    return () => {
      isStopped = true;
      clearInterval(timer);
    };
  }, [syncing]);

  async function onUpdate() {
    setError(null);
    setHasFinished(false);
    try {
      setGarmin(await apiClient.syncGarmin());
    } catch (syncError) {
      setError(syncError.message);
    }
  }

  function describe() {
    if (syncing) {
      const added = garmin.activities_added
        ? ` ${formatCount(garmin.activities_added, "activity", "activities")} so far.`
        : "";
      return garmin.importing_history
        ? `Getting your activities from Garmin, which can take a while the first time.${added}`
        : `Looking for new activities…${added}`;
    }
    if (error) {
      return error;
    }
    if (garmin.last_error) {
      return garmin.last_error;
    }
    if (hasFinished) {
      return garmin.activities_added
        ? `${formatCount(garmin.activities_added, "new activity", "new activities")}.`
        : "Up to date.";
    }
    return garmin.last_worked_at
      ? `Garmin checked ${formatAgo(garmin.last_worked_at)}.`
      : "Garmin hasn't been checked yet.";
  }

  const daysLeft = garmin.key_days_left;
  const expiresSoon =
    !garmin.needs_new_key && daysLeft !== null && daysLeft <= WARN_DAYS;
  return (
    <>
      {garmin.needs_new_key ? (
        <div role="alert" className="notice-danger">
          {garmin.last_error} <Link to="/settings">Add a key in Settings</Link>
        </div>
      ) : (
        <div className="row">
          <button
            type="button"
            className="button"
            disabled={syncing}
            onClick={onUpdate}
          >
            <Icon name="refresh" size={16} />
            {syncing ? "Updating…" : "Update now"}
          </button>
          <span role="status" className="muted">
            {describe()}
          </span>
        </div>
      )}
      {expiresSoon && (
        <div className="notice-danger">
          Your Garmin key{" "}
          {daysLeft > 0
            ? `stops working in ${formatCount(daysLeft, "day")}`
            : "is about to stop working"}
          . <Link to="/settings">Replace it in Settings</Link>
        </div>
      )}
    </>
  );
}

export default GarminSync;
