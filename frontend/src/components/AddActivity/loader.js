import { apiClient } from "../../services/apiClient";
import { sportKeys } from "../../services/sports";

export default async function loader() {
  const [latestSport = sportKeys[0]] = await apiClient.getSports();
  return { latestSport };
}
