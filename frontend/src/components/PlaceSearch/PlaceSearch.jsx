import { useState } from "react";
import { apiClient } from "../../services/apiClient";

import "./PlaceSearch.css";

// A search for an address or another place. It only asks when the button is pressed, because the service is run by
// volunteers, and because what someone types can be private.
function PlaceSearch({ label, onChoose }) {
  const [places, setPlaces] = useState(null);
  const [error, setError] = useState(null);
  const [isSearching, setIsSearching] = useState(false);

  async function onSubmit(e) {
    e.preventDefault();
    const text = new FormData(e.currentTarget).get("text");
    setError(null);
    setPlaces(null);
    setIsSearching(true);
    try {
      setPlaces(await apiClient.findPlaces(text));
    } catch (searchError) {
      setError(searchError.message);
    }
    setIsSearching(false);
  }

  return (
    <div className="stack">
      <form role="search" onSubmit={onSubmit}>
        <label className="field">
          {label}
          <span className="place-search-row">
            <input
              name="text"
              type="search"
              className="input"
              minLength={2}
              maxLength={200}
              required
              autoComplete="off"
            />
            <button className="button" disabled={isSearching}>
              {isSearching ? "Searching…" : "Search"}
            </button>
          </span>
        </label>
      </form>
      {error && (
        <div role="alert" className="notice-danger">
          {error}
        </div>
      )}
      {places?.length === 0 && (
        <span role="status">Nothing found. Try fewer words, or a town.</span>
      )}
      {places?.length > 0 && (
        <ul className="places" aria-label="Places found">
          {places.map((place, index) => (
            <li key={index}>
              <button
                type="button"
                className="place"
                onClick={() => {
                  setPlaces(null);
                  onChoose(place);
                }}
              >
                {place.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default PlaceSearch;
