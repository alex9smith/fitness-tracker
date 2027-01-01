import { apiClient } from "../../services/apiClient";

const types = { indoor: true, outdoor: false };

export default async function loader({ request }) {
  const query = new URL(request.url).searchParams;
  const filters = {
    sport: query.get("sport") ?? undefined,
    indoor: types[query.get("type")],
  };
  const [page, months, sports] = await Promise.all([
    apiClient.getActivities(filters),
    apiClient.getMonths(filters),
    apiClient.getSports(),
  ]);
  return { page, months, sports, filters };
}
