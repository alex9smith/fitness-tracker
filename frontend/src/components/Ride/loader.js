import { apiClient } from "../../services/apiClient";

export default async function loader({ params }) {
  const [ride, recording, config, { bikes }] = await Promise.all([
    apiClient.getRide(params.rideId),
    apiClient.getRecording(params.rideId),
    apiClient.getConfig(),
    apiClient.getBikes(),
  ]);
  return { ride, recording, config, bikes };
}
