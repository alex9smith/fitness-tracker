import { apiClient } from "../../services/apiClient";

export default async function loader() {
  return { garmin: await apiClient.getGarmin() };
}
