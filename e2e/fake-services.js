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

// A straight line that climbs 2 metres in every 30.
function makeLeg(from, to) {
  const across = (to.lon - from.lon) * Math.cos((from.lat * Math.PI) / 180);
  const length = Math.hypot(across, to.lat - from.lat) * 111195;
  return {
    shape: encode([from, to]),
    elevation: Array.from({ length: Math.ceil(length / 30) + 1 }, (_, index) => index * 2),
    elevation_interval: 30,
    summary: { length: length / 1000 },
  };
}

// Google's encoded polyline format, with 6 decimal places.
function encode(points) {
  let text = "";
  const last = { lat: 0, lon: 0 };
  for (const point of points) {
    for (const axis of ["lat", "lon"]) {
      const now = Math.round(point[axis] * 1e6);
      const step = now - last[axis];
      last[axis] = now;
      let bits = step < 0 ? ~(step << 1) : step << 1;
      for (; bits >= 0x20; bits >>= 5) {
        text += String.fromCharCode((0x20 | (bits & 0x1f)) + 63);
      }
      text += String.fromCharCode(bits + 63);
    }
  }
  return text;
}

createServer((request, response) => {
  const { pathname, searchParams } = new URL(request.url, "http://localhost");
  const send = (status, body) => {
    response.writeHead(status, { "Content-Type": "application/json" });
    response.end(JSON.stringify(body));
  };
  if (pathname === "/route") {
    let text = "";
    request.on("data", (part) => (text += part));
    request.on("end", () => {
      const { locations } = JSON.parse(text);
      if (locations.some(({ lat }) => lat < 49)) {
        send(400, { error_code: 171 });
      } else {
        const legs = locations.slice(1).map((to, index) => makeLeg(locations[index], to));
        send(200, { trip: { legs } });
      }
    });
  } else if (pathname === "/api/") {
    send(200, searchParams.get("q") === "nowhere" ? { features: [] } : places);
  } else {
    send(200, {});
  }
}).listen(PORT);
