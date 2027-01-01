import { apiClient } from "../../services/apiClient";

export default async function loader() {
  return { goals: await apiClient.getGoals() };
}
