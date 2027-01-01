import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { apiClient } from "../../services/apiClient";
import { useUser } from "../Layout/Layout";
import RideForm, { readForm } from "../RideForm/RideForm";

function AddRide() {
  return (
    <div className="stack narrow">
      <h1>Add a ride</h1>
      <Upload />
      <AddByHand />
    </div>
  );
}

function Upload() {
  const [results, setResults] = useState([]);
  const [isUploading, setIsUploading] = useState(false);

  async function onChange(e) {
    const input = e.currentTarget;
    const files = [...input.files];
    setIsUploading(true);
    setResults([]);
    // One at a time, because that's how the server reads them.
    for (const file of files) {
      const result = await apiClient.uploadRide(file).then(
        (ride) => ({ file: file.name, ride }),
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
      <div role="status" className="stack">
        {results.map(({ file, ride, error }, index) => (
          <div key={index} className={error ? "notice-danger" : ""}>
            {file}:{" "}
            {error ?? <Link to={`/rides/${ride.id}`}>added {ride.name}</Link>}
          </div>
        ))}
        {isUploading && <span>Uploading…</span>}
      </div>
    </section>
  );
}

function AddByHand() {
  const { units } = useUser();
  const navigate = useNavigate();
  const form = useRef(null);
  const [error, setError] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  async function save(allowOverlap) {
    setIsSaving(true);
    setError(null);
    try {
      const ride = await apiClient.addRide({
        ...readForm(form.current, units),
        allow_overlap: allowOverlap,
      });
      navigate(`/rides/${ride.id}`);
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
        <RideForm />
        {error && (
          <div role="alert" className="notice-danger">
            {error.message}
          </div>
        )}
        <div className="row">
          <button className="button button-primary" disabled={isSaving}>
            Add ride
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

export default AddRide;
