import { apiClient } from "../../services/apiClient";
import { sportKeys } from "../../services/sports";

export default async function loader({ request }) {
  const done = await apiClient.getSports();
  const asked = new URL(request.url).searchParams.get("sport");
  const current = sportKeys.includes(asked) ? asked : (done[0] ?? sportKeys[0]);
  return { stats: await apiClient.getStats(current), done, current };
}
