import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [goals, page, garmin, { bikes }] = await Promise.all([
    apiClient.getGoals(),
    apiClient.getRides(),
    apiClient.getGarmin(),
    apiClient.getBikes(),
  ]);
  return { goals, rides: page.rides.slice(0, 5), garmin, bikes };
}
