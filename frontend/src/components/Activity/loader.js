import { apiClient } from "../../services/apiClient";

export default async function loader({ params }) {
  const [activity, recording, config, { equipment }, routes] = await Promise.all([
    apiClient.getActivity(params.activityId),
    apiClient.getRecording(params.activityId),
    apiClient.getConfig(),
    apiClient.getEquipment(),
    apiClient.getRoutes(),
  ]);
  return { activity, recording, config, equipment, routes };
}
