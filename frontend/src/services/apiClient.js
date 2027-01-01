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

  // Addresses and other places that match the text.
  findPlaces(text) {
    return this.#send("POST", "/places/search", { text });
  }

  getRoutes() {
    return this.#request("/routes");
  }

  getRoute(id) {
    return this.#request(`/routes/${id}`);
  }

  // Finds the way between waypoints, without saving it.
  planRoute(sport, waypoints) {
    return this.#send("POST", "/routes/plan", { sport, waypoints });
  }

  addRoute(route) {
    return this.#send("POST", "/routes", route);
  }

  changeRoute(id, route) {
    return this.#send("PUT", `/routes/${id}`, route);
  }

  deleteRoute(id) {
    return this.#request(`/routes/${id}`, { method: "DELETE" });
  }

  getGpxUrl(id) {
    return `${this.baseUrl}${this.prefix}/routes/${id}/gpx`;
  }

  getConfig() {
    return this.#request("/config");
  }

  #activityQuery({ sport, indoor, before }) {
    const query = new URLSearchParams();
    if (sport) {
      query.set("sport", sport);
    }
    if (indoor !== undefined) {
      query.set("indoor", indoor);
    }
    if (before) {
      query.set("before", before);
    }
    return query;
  }

  getActivities(options = {}) {
    return this.#request(`/activities?${this.#activityQuery(options)}`);
  }

  getMonths(options = {}) {
    return this.#request(`/activities/months?${this.#activityQuery(options)}`);
  }

  // The ones that the user has done, starting with the latest.
  getSports() {
    return this.#request("/activities/sports");
  }

  getPaths() {
    return this.#request("/activities/paths");
  }

  getActivity(id) {
    return this.#request(`/activities/${id}`);
  }

  getRecording(id) {
    return this.#request(`/activities/${id}/recording`);
  }

  getFileUrl(id) {
    return `${this.baseUrl}${this.prefix}/activities/${id}/file`;
  }

  getExportUrl() {
    return `${this.baseUrl}${this.prefix}/export`;
  }

  addActivity(activity) {
    return this.#send("POST", "/activities", activity);
  }

  changeActivity(id, changes) {
    return this.#send("PATCH", `/activities/${id}`, changes);
  }

  deleteActivity(id) {
    return this.#request(`/activities/${id}`, { method: "DELETE" });
  }

  getStats(sport) {
    return this.#request(`/stats?sport=${sport}`);
  }

  getGoals() {
    return this.#request("/goals");
  }

  setGoal(sport, period, metric, target) {
    return this.#send("PUT", `/goals/${sport}/${period}/${metric}`, { target });
  }

  getEquipment() {
    return this.#request("/equipment");
  }

  addEquipment(item) {
    return this.#send("POST", "/equipment", item);
  }

  changeEquipment(id, changes) {
    return this.#send("PATCH", `/equipment/${id}`, changes);
  }

  deleteEquipment(id) {
    return this.#request(`/equipment/${id}`, { method: "DELETE" });
  }

  // Only those from that day on, or all of them without one.
  addActivitiesToEquipment(id, since) {
    return this.#send("POST", `/equipment/${id}/activities`, { since });
  }

  addPart(equipmentId, part) {
    return this.#send("POST", `/equipment/${equipmentId}/parts`, part);
  }

  changePart(id, changes) {
    return this.#send("PATCH", `/equipment/parts/${id}`, changes);
  }

  deletePart(id) {
    return this.#request(`/equipment/parts/${id}`, { method: "DELETE" });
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

  // The sport is for files that don't say.
  uploadActivity(file, sport) {
    const body = new FormData();
    body.append("sport", sport);
    body.append("file", file);
    return this.#request("/activities/upload", { method: "POST", body });
  }
}

export const apiClient = new ApiClient(getApiBaseUrl());
