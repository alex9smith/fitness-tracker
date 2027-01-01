# 004 Planning routes

## Considerations

Planning a route needs the way between two places on roads and paths, the elevation along it, and a way to find addresses. It has to be free, and work without anyone signing up for a key.

- **Valhalla**, on the server that FOSSGIS runs for OpenStreetMap, answers quickly, has separate rules for bikes and for people on foot, and includes the elevation.
- **BRouter** is made for bikes and has elevation too, but its public server took several seconds for each answer.
- **openrouteservice** and **GraphHopper** need a key, with a limit for each day.
- **Photon** and **Nominatim** both find addresses in OpenStreetMap. Nominatim's public server has stricter rules for apps.

## Design

The app uses Valhalla and Photon. Both are open source, and settings can point to other servers.

### The server asks, not the browser

That way they only see the server's address, and not who is asking. It also keeps the limits in one place: one request at a time and at most one a second to each service, for everyone who uses the app.
Addresses are only searched for when someone presses the button, and never while they type. Neither the searches nor the places are logged.

### Waypoints and legs

The user chooses waypoints. The way from one to the next is a leg.

- The browser only sends waypoints. The server finds the legs, so a saved route can't claim something that isn't true.
- The server remembers the latest legs. Moving a waypoint only asks for the two next to it, and saving usually asks for nothing.
- Saved routes keep their legs, so they stay the same when the map or the service changes. Opening one puts its legs in the server's memory, so only what the user changes is planned again.
- The public server has a limit of 150 km in one request, so long routes are asked for in parts.

### Activities on a route

An activity added by hand can have a planned route, which fills in the distance and climbing. The activity gets its own copy of the way, so changing or deleting the route later doesn't change what was done. It counts on the heatmap too.

### Elevation

It comes with the legs, every 30 metres. It's from satellites and surveys of the ground, so bridges and tunnels can look like hills. Climbs of less than 3 metres don't count, the same as for recorded activities.
A route without elevation still works. It only leaves out the climbing and the chart.
