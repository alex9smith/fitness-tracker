import { apiClient } from "../../services/apiClient";
import { sportKeys } from "../../services/sports";

export default async function loader({ params }) {
  if (params.routeId) {
    const [route, config] = await Promise.all([
      apiClient.getRoute(params.routeId),
      apiClient.getConfig(),
    ]);
    return { route, config };
  }
  const [{ activities }, [latestSport = sportKeys[0]], config] =
    await Promise.all([
      apiClient.getActivities(),
      apiClient.getSports(),
      apiClient.getConfig(),
    ]);
  // Where the map starts for someone who hasn't set their home.
  const near = activities.find(({ thumbnail }) => thumbnail)?.thumbnail ?? [];
  return { near, latestSport, config };
}
