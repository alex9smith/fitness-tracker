import { getApiBaseUrl } from "../constants";
import { setLoginExpired } from "./login";

class ApiClient {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
    this.prefix = "/api/v1";
  }

  async #request(route, options = {}) {
    const isJson = typeof options.body === "string";
    const response = await fetch(this.baseUrl + this.prefix + route, {
      ...options,
      headers: {
        Accept: "application/json",
        // Makes Cloudflare Access answer 401 when the login has expired, instead of redirecting to another site.
        "X-Requested-With": "XMLHttpRequest",
        ...(isJson && { "Content-Type": "application/json" }),
      },
    });
    setLoginExpired(response.status === 401);
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      // Errors made by the app are text. Anything else, such as a failed validation, is too technical to show.
      const hasMessage = typeof body?.detail === "string";
      const error = new Error(
        hasMessage ? body.detail : "Something went wrong. Please try again."
      );
      error.status = response.status;
      throw error;
    }
    return response.status === 204 ? null : await response.json();
  }

  #send(method, route, data) {
    return this.#request(route, { method, body: JSON.stringify(data) });
  }

  getUser() {
    return this.#request("/me");
  }

  changeUser(changes) {
    return this.#send("PATCH", "/me", changes);
  }

  getConfig() {
    return this.#request("/config");
  }

  #rideQuery({ indoor, before }) {
    const query = new URLSearchParams();
    if (indoor !== undefined) {
      query.set("indoor", indoor);
    }
    if (before) {
      query.set("before", before);
    }
    return query;
  }

  getRides(options = {}) {
    return this.#request(`/rides?${this.#rideQuery(options)}`);
  }

  getMonths(options = {}) {
    return this.#request(`/rides/months?${this.#rideQuery(options)}`);
  }

  getPaths() {
    return this.#request("/rides/paths");
  }

  getRide(id) {
    return this.#request(`/rides/${id}`);
  }

  getRecording(id) {
    return this.#request(`/rides/${id}/recording`);
  }

  getFileUrl(id) {
    return `${this.baseUrl}${this.prefix}/rides/${id}/file`;
  }

  getExportUrl() {
    return `${this.baseUrl}${this.prefix}/export`;
  }

  addRide(ride) {
    return this.#send("POST", "/rides", ride);
  }

  changeRide(id, changes) {
    return this.#send("PATCH", `/rides/${id}`, changes);
  }

  deleteRide(id) {
    return this.#request(`/rides/${id}`, { method: "DELETE" });
  }

  getStats() {
    return this.#request("/stats");
  }

  getGoals() {
    return this.#request("/goals");
  }

  setGoal(period, metric, target) {
    return this.#send("PUT", `/goals/${period}/${metric}`, { target });
  }

  getBikes() {
    return this.#request("/bikes");
  }

  addBike(bike) {
    return this.#send("POST", "/bikes", bike);
  }

  changeBike(id, changes) {
    return this.#send("PATCH", `/bikes/${id}`, changes);
  }

  deleteBike(id) {
    return this.#request(`/bikes/${id}`, { method: "DELETE" });
  }

  addRidesToBike(id) {
    return this.#request(`/bikes/${id}/rides`, { method: "POST" });
  }

  addPart(bikeId, part) {
    return this.#send("POST", `/bikes/${bikeId}/parts`, part);
  }

  changePart(id, changes) {
    return this.#send("PATCH", `/bikes/parts/${id}`, changes);
  }

  deletePart(id) {
    return this.#request(`/bikes/parts/${id}`, { method: "DELETE" });
  }

  getGarmin() {
    return this.#request("/garmin");
  }

  connectGarmin(connection) {
    return this.#send("PUT", "/garmin", connection);
  }

  disconnectGarmin() {
    return this.#request("/garmin", { method: "DELETE" });
  }

  syncGarmin() {
    return this.#request("/garmin/sync", { method: "POST" });
  }

  uploadRide(file) {
    const body = new FormData();
    body.append("file", file);
    return this.#request("/rides/upload", { method: "POST", body });
  }
}

export const apiClient = new ApiClient(getApiBaseUrl());
