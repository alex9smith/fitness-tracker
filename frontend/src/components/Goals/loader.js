import { apiClient } from "../../services/apiClient";
import { sportKeys } from "../../services/sports";

export default async function loader({ request }) {
  const [goals, done] = await Promise.all([
    apiClient.getGoals(),
    apiClient.getSports(),
  ]);
  const asked = new URL(request.url).searchParams.get("sport");
  const current = sportKeys.includes(asked) ? asked : (done[0] ?? sportKeys[0]);
  return { goals, current };
}
