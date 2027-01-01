import { apiClient } from "../../services/apiClient";

const filters = { indoor: true, outdoor: false };

export default async function loader({ request }) {
  const type = new URL(request.url).searchParams.get("type");
  const indoor = filters[type];
  const [page, months] = await Promise.all([
    apiClient.getRides({ indoor }),
    apiClient.getMonths({ indoor }),
  ]);
  return { page, months, indoor };
}
