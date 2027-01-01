import { apiClient } from "../../services/apiClient";
import { sportKeys } from "../../services/sports";

export default async function loader({ request }) {
  const [[latestSport = sportKeys[0]], routes] = await Promise.all([
    apiClient.getSports(),
    apiClient.getRoutes(),
  ]);
  const chosen = new URL(request.url).searchParams.get("route");
  return {
    latestSport,
    routes,
    route: routes.find(({ id }) => id === chosen),
  };
}
