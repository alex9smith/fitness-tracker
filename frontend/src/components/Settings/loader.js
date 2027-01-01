import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [garmin, config] = await Promise.all([
    apiClient.getGarmin(),
    apiClient.getConfig(),
  ]);
  return { garmin, config };
}
