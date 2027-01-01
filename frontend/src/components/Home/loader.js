import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [goals, page] = await Promise.all([
    apiClient.getGoals(),
    apiClient.getRides(),
  ]);
  return { goals, rides: page.rides.slice(0, 5) };
}
