import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [goals, page, garmin, { bikes }] = await Promise.all([
    apiClient.getGoals(),
    apiClient.getActivities(),
    apiClient.getGarmin(),
    apiClient.getBikes(),
  ]);
  return { goals, activities: page.activities.slice(0, 5), garmin, bikes };
}
