import { apiClient } from "../../services/apiClient";

export default async function loader({ params }) {
  const [ride, recording, config] = await Promise.all([
    apiClient.getRide(params.rideId),
    apiClient.getRecording(params.rideId),
    apiClient.getConfig(),
  ]);
  return { ride, recording, config };
}
