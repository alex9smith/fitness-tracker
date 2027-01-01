import { useState } from "react";
import { useRevalidator } from "react-router";
import { apiClient } from "../../services/apiClient";
import Dialog from "../Dialog/Dialog";
import GarminSync from "../GarminSync/GarminSync";

const keyPage = "https://connect.garmin.com/app/settings/personalApiToken";
const lifetimes = [
  { days: 365, label: "1 year" },
  { days: 180, label: "180 days" },
  { days: 90, label: "90 days" },
  { days: 30, label: "30 days" },
];

function GarminSettings({ garmin }) {
  const { revalidate } = useRevalidator();
  const [isAddingKey, setIsAddingKey] = useState(false);
  const [isDisconnecting, setIsDisconnecting] = useState(false);
  const needsKey = !garmin.connected || garmin.needs_new_key || isAddingKey;

  return (
    <section className="panel stack">
      <h2>Garmin Connect</h2>
      {garmin.connected ? (
        // Starts again after connecting or disconnecting, so that it follows the new sync.
        <GarminSync
          key={`${garmin.needs_new_key} ${garmin.key_expires_on}`}
          initial={garmin}
        />
      ) : (
        <span>
          Connect to get your activities from a Garmin watch or bike computer by
          themselves, including the ones you've already done. You can also do
          without, and add activities by hand or upload their files.
        </span>
      )}
      {needsKey && (
        <KeyForm
          onConnected={async () => {
            await revalidate();
            setIsAddingKey(false);
          }}
        />
      )}
      {garmin.connected && (
        <div className="row">
          {!needsKey && (
            <button
              type="button"
              className="button"
              onClick={() => setIsAddingKey(true)}
            >
              Replace the key
            </button>
          )}
          <button
            type="button"
            className="button button-danger"
            onClick={() => setIsDisconnecting(true)}
          >
            Disconnect
          </button>
        </div>
      )}
      {isDisconnecting && (
        <DisconnectDialog
          onClose={() => setIsDisconnecting(false)}
          onDone={async () => {
            await revalidate();
            setIsDisconnecting(false);
          }}
        />
      )}
    </section>
  );
}

function KeyForm({ onConnected }) {
  const [error, setError] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  async function onSubmit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setError(null);
    setIsSaving(true);
    try {
      await apiClient.connectGarmin({
        key: form.get("key"),
        valid_days: Number(form.get("valid_days")) || null,
      });
      await onConnected();
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form className="stack" onSubmit={onSubmit}>
      <span>
        Create a key on{" "}
        <a href={keyPage} target="_blank" rel="noreferrer">
          Garmin Connect's Personal API page
        </a>
        , then paste it here. It lets this app read your Garmin data, and not
        change it.
      </span>
      <label className="field">
        Key
        <input
          name="key"
          type="password"
          className="input"
          autoComplete="off"
          required
        />
      </label>
      <label className="field">
        The key lasts for
        <select name="valid_days" className="input" defaultValue="365">
          {lifetimes.map(({ days, label }) => (
            <option key={days} value={days}>
              {label}
            </option>
          ))}
          <option value="">I don't know</option>
        </select>
      </label>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      <div>
        <button className="button button-primary" disabled={isSaving}>
          {isSaving ? "Checking the key…" : "Save key"}
        </button>
      </div>
    </form>
  );
}

function DisconnectDialog({ onClose, onDone }) {
  const [error, setError] = useState(null);

  async function onDisconnect() {
    try {
      await apiClient.disconnectGarmin();
      await onDone();
    } catch (disconnectError) {
      setError(disconnectError.message);
    }
  }

  return (
    <Dialog
      title="Disconnect from Garmin?"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="button" onClick={onClose}>
            Stay connected
          </button>
          <button
            type="button"
            className="button button-delete"
            onClick={onDisconnect}
          >
            Disconnect now
          </button>
        </>
      }
    >
      <span>
        New activities won't arrive any more. The activities you have stay here. Delete
        the key in Garmin Connect too if you don't need it.
      </span>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
    </Dialog>
  );
}

export default GarminSettings;
