import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [goals, page, garmin, { equipment }] = await Promise.all([
    apiClient.getGoals(),
    apiClient.getActivities(),
    apiClient.getGarmin(),
    apiClient.getEquipment(),
  ]);
  return { goals, activities: page.activities.slice(0, 5), garmin, equipment };
}
