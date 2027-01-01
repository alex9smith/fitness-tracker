// Stands in for the services that find places and routes, so that the tests don't depend on them or bother them.
import { createServer } from "node:http";

export const PORT = 8099;

const places = {
  features: [
    {
      properties: { housenumber: "1", street: "Sea View", city: "Atlantis" },
      geometry: { coordinates: [-20, 50] },
    },
    {
      properties: { name: "Sea View Café", city: "Atlantis" },
      geometry: { coordinates: [-20.02, 50.01] },
    },
  ],
};

createServer((request, response) => {
  const { pathname, searchParams } = new URL(request.url, "http://localhost");
  const send = (status, body) => {
    response.writeHead(status, { "Content-Type": "application/json" });
    response.end(JSON.stringify(body));
  };
  if (pathname === "/api/") {
    send(200, searchParams.get("q") === "nowhere" ? { features: [] } : places);
  } else {
    send(200, {});
  }
}).listen(PORT);
