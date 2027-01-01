import { lazy, Suspense, useState } from "react";
import { useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import PlaceSearch from "../PlaceSearch/PlaceSearch";

const HomeMap = lazy(() => import("../HomeMap/HomeMap"));

function HomeSettings({ home, styleUrl }) {
  const { revalidate } = useRevalidator();
  const [status, setStatus] = useState({});

  async function save(newHome) {
    setStatus({});
    try {
      await apiClient.changeUser({ home: newHome });
      await revalidate();
      setStatus({ message: newHome ? "Home saved" : "Home removed" });
    } catch (error) {
      setStatus({ error: error.message });
    }
  }

  return (
    <section className="panel stack" aria-label="Home address">
      <h2>Home address</h2>
      <span>
        Lets you start and end planned routes at home. Search for it, or click
        the map to put it there. Searching sends what you type to the address
        service that this site uses, and clicking the map doesn't.
      </span>
      <PlaceSearch label="Find your address" onChoose={save} />
      {home && (
        <div className="row">
          <strong style={{ flex: 1 }}>{home.name}</strong>
          <button type="button" className="button" onClick={() => save(null)}>
            Remove home
          </button>
        </div>
      )}
      <Suspense fallback={<div>Loading…</div>}>
        <HomeMap
          home={home}
          styleUrl={styleUrl}
          onMove={({ lat, lng }) =>
            save({ name: "Chosen on the map", latitude: lat, longitude: lng })
          }
        />
      </Suspense>
      {status.error && (
        <div role="alert" className="notice-danger">
          {status.error}
        </div>
      )}
      <span role="status">{status.message}</span>
    </section>
  );
}

export default HomeSettings;
