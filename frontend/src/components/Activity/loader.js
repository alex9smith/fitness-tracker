import { apiClient } from "../../services/apiClient";

export default async function loader({ params }) {
  const [activity, recording, config, { bikes }, routes] = await Promise.all([
    apiClient.getActivity(params.activityId),
    apiClient.getRecording(params.activityId),
    apiClient.getConfig(),
    apiClient.getBikes(),
    apiClient.getRoutes(),
  ]);
  return { activity, recording, config, bikes, routes };
}
