import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const user = await apiClient.getUser();
  if (user.timezone) {
    return user;
  }
  const { timeZone } = Intl.DateTimeFormat().resolvedOptions();
  // A browser can know a timezone that the server doesn't. The user can still choose one in Settings.
  return await apiClient.changeUser({ timezone: timeZone }).catch(() => user);
}
