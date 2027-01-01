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
}

export const apiClient = new ApiClient(getApiBaseUrl());
