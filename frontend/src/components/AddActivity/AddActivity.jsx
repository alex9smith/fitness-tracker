import { useRef, useState } from "react";
import { Link, useLoaderData, useNavigate } from "react-router";
import { apiClient } from "../../services/apiClient";
import { useUser } from "../Layout/Layout";
import ActivityForm, { readForm } from "../ActivityForm/ActivityForm";
import SportSelect from "../SportSelect/SportSelect";

function AddActivity() {
  return (
    <div className="stack narrow">
      <h1>Add an activity</h1>
      <Upload />
      <AddByHand />
    </div>
  );
}

function Upload() {
  const { latestSport } = useLoaderData();
  const [sport, setSport] = useState(latestSport);
  const [results, setResults] = useState([]);
  const [isUploading, setIsUploading] = useState(false);

  async function onChange(e) {
    const input = e.currentTarget;
    const files = [...input.files];
    setIsUploading(true);
    setResults([]);
    // One at a time, because that's how the server reads them.
    for (const file of files) {
      const result = await apiClient.uploadActivity(file, sport).then(
        (activity) => ({ file: file.name, activity }),
        (error) => ({ file: file.name, error: error.message })
      );
      setResults((current) => [...current, result]);
    }
    setIsUploading(false);
    // So that the same file can be chosen again.
    input.value = "";
  }

  return (
    <section className="panel stack">
      <h2>Upload files</h2>
      <label className="field">
        FIT, GPX or TCX files, or ZIP files with one in each
        <input
          type="file"
          className="input"
          accept=".fit,.gpx,.tcx,.zip"
          multiple
          disabled={isUploading}
          onChange={onChange}
        />
      </label>
      <label className="field">
        If a file doesn't say its sport, it's
        <SportSelect value={sport} onChange={setSport} />
      </label>
      <div role="status" className="stack">
        {results.map(({ file, activity, error }, index) => (
          <div key={index} className={error ? "notice-danger" : ""}>
            {file}:{" "}
            {error ?? <Link to={`/activities/${activity.id}`}>added {activity.name}</Link>}
          </div>
        ))}
        {isUploading && <span>Uploading…</span>}
      </div>
    </section>
  );
}

function AddByHand() {
  const { latestSport, routes, route } = useLoaderData();
  const { units } = useUser();
  const navigate = useNavigate();
  const form = useRef(null);
  const [error, setError] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  async function save(allowOverlap) {
    setIsSaving(true);
    setError(null);
    try {
      const activity = await apiClient.addActivity({
        ...readForm(form.current, units),
        allow_overlap: allowOverlap,
      });
      navigate(`/activities/${activity.id}`);
    } catch (saveError) {
      setError(saveError);
      setIsSaving(false);
    }
  }

  return (
    <section className="panel">
      <form
        ref={form}
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          save(false);
        }}
        onChange={() => setError(null)}
      >
        <h2>Add by hand</h2>
        <ActivityForm
          key={route?.id}
          defaultSport={latestSport}
          routes={routes}
          defaultRoute={route}
        />
        {error && (
          <div role="alert" className="notice-danger">
            {error.message}
          </div>
        )}
        <div className="row">
          <button className="button button-primary" disabled={isSaving}>
            Add activity
          </button>
          {error?.status === 409 && (
            <button type="button" className="button" onClick={() => save(true)}>
              Add it anyway
            </button>
          )}
        </div>
      </form>
    </section>
  );
}

export default AddActivity;
