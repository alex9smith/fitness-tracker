import { apiClient } from "../../services/apiClient";

export default async function loader() {
  const [paths, config] = await Promise.all([
    apiClient.getPaths(),
    apiClient.getConfig(),
  ]);
  return { paths, config };
}
