# Fitness tracker

A self-hosted website for tracking rides and runs. It's made for a few people who share one installation, and each person only sees their own activities.

One container runs a FastAPI application, which serves the API and a React / Vite single page application. Postgres stores the data.
It's designed to run behind [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/), which decides who can use it.

`docs/requirements.md` lists what it does and might do later. `docs/adr` explains why it's built this way.

## Hosting it

You need a server with Docker, a domain on Cloudflare, and a way for Cloudflare to reach the server, such as [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/).

1. In Cloudflare Zero Trust, create a self-hosted Access application for the address the app will have, with a policy that allows the people who can use it. Note its audience (AUD) tag.
2. Put `compose.yml` in a folder on the server, with a `.env` file next to it that has the settings below.
3. Send requests for the address to port 8080 of the `web` container. `compose.yml` publishes no ports, so either connect your tunnel or reverse proxy to its network, or publish one in a `compose.override.yml`.
4. Run `docker compose up -d`.

Anyone the Access policy lets in gets an account on their first visit. There is no other login. The app refuses requests that don't have a valid Access token.

**Whoever runs the server can read everyone's activities**, which show where people live and when they're out. Make sure everyone who uses it is happy with that.

### Settings

| Variable                | Use                                                                                     |
| ----------------------- | --------------------------------------------------------------------------------------- |
| `DB_PASSWORD`           | The database password. It goes into a URL, so use only letters and digits               |
| `DATA_DIR`              | The folder on the server that holds the database                                        |
| `SECRET_KEY`            | At least 32 characters, such as from `openssl rand -hex 32`                             |
| `ACCESS_TEAM_DOMAIN`    | The Cloudflare Access team domain, such as `my-team.cloudflareaccess.com`               |
| `ACCESS_AUD`            | The audience (AUD) tag of the Access application in front of this one                   |
| `SYNC_INTERVAL_MINUTES` | Optional. How often to check Garmin for new activities. Defaults to 30                  |
| `GARMIN_API_URL`        | Optional. Where to find Garmin's Personal API, if it moves                              |
| `MAP_STYLE_URL`         | Optional. The [MapLibre](https://maplibre.org) style for maps                           |
| `PLACES_URL`            | Optional. The [Photon](https://github.com/komoot/photon) server that finds addresses    |
| `ROUTING_URL`           | Optional. The [Valhalla](https://github.com/valhalla/valhalla) server that plans routes |
| `IMAGE_TAG`             | Optional. The image to run. Defaults to `main`                                          |

### Getting activities from Garmin

This is optional. Without it, people can add activities by hand, and upload FIT, GPX and TCX files.

Each person connects their own Garmin account, in Settings. They need a key from [Garmin Connect's Personal API page](https://connect.garmin.com/app/settings/personalApiToken), which is free.

The app then checks for new rides and runs every 30 minutes, and **Update now** checks straight away. An activity has to reach Garmin Connect first, which happens when the watch or bike computer syncs with a phone or Wi-Fi.

- Keys last a year at most. The app shows a reminder 14 days before.
- Garmin intends the Personal API for people's own data, and not for commercial applications. Read its terms when you make a key.
- The app only reads activities, but the key can read other Garmin data too, such as sleep and heart rate. It's encrypted in the database, but **whoever runs the server could still use it**.

### On a phone

The site can go on a phone's home screen, and then opens like an app. On an iPhone, open it in Safari and choose **Share**, then **Add to Home Screen**. On Android, open it in Chrome and choose **Add to Home screen** from the menu. An iPhone asks for a login again the first time. The app needs a connection, and keeps no activities on the phone.

### Maps

Maps come from [OpenFreeMap](https://openfreemap.org) by default, which is free and needs no key. Each person's browser asks it for the area around the activity they're looking at, so it can tell roughly where that is. Set `MAP_STYLE_URL` to use another provider, or your own.

### Finding addresses

People can save where they live, in Settings. It's optional, only they see it in the app, and it's for planning routes.

Searching for an address asks [komoot's Photon server](https://photon.komoot.io), which is free for occasional use. It gets what was typed and your server's address, and nothing about who asked. Clicking the map instead doesn't ask it anything. Set `PLACES_URL` to use your own Photon server.

### Planning routes

People can plan a route on a map, see its distance and climbing, and download it as a GPX file. To follow it on a Garmin device, import the file as a course in Garmin Connect.

Routes and elevation come from [the Valhalla server that FOSSGIS runs for OpenStreetMap](https://valhalla.openstreetmap.de), which is free and needs no key. It gets the points of the route and your server's address, and nothing about who asked. The points can show where someone lives.

It's run by volunteers, with limited capacity, so the app asks it for one thing at a time, at most once a second, and remembers the answers. That suits a few people. For more, [run your own](https://github.com/valhalla/valhalla/tree/master/docker) and set `ROUTING_URL`. Everything else works without it.

### Backups

Everything is in the database, including the original activity files:

```bash
docker compose exec -T postgres pg_dump -U fitness -Fc fitness > fitness.dump
```

Keep `SECRET_KEY` somewhere safe too, but not with the backups. Without it, a restored database still has every activity, but people have to add their Garmin keys again.

### Updating and rolling back

`docker compose pull && docker compose up -d` gets the latest image. The container applies database migrations when it starts.

To go back, set `IMAGE_TAG` to an earlier `sha-` tag. If a migration was added since then, undo it first, using the newer image. An older image can't start on a database with a migration it doesn't know.

```bash
docker compose exec web alembic downgrade <the older image's last migration>
```

## Development

You need Docker, [uv](https://docs.astral.sh/uv/) and the Node version in `.nvmrc`.

To run everything as it runs on a server, at http://localhost:8080:

```bash
export DB_PASSWORD=fitness DATA_DIR=/unused SECRET_KEY=development-only-secret-key-0000000
docker compose -f compose.yml -f compose.dev.yml up --build
```

Every request counts as `test@example.com`. Set `DEV_USER_EMAIL` to be someone else.

For live reloading, keep the containers running, create `frontend/.env` from `frontend/.env.example` with `VITE_API_BASE_URL="http://localhost:8080"`, and run:

```bash
cd frontend
npm ci
npm start
```

### Tests

The API tests use a real Postgres. By default that's the one from the command above, in a separate `fitness_test` database. Set `TEST_DATABASE_URL` to use another.

```bash
cd api
uv run pytest
uv run ruff check . && uv run ruff format .
```

The browser tests need Chrome, and use the app from the first command above. **They delete every activity, goal, route and piece of equipment in it.** They need it to use `e2e/fake-services.js` in place of the real address search and route planner, so start the app with these first:

```bash
export PLACES_URL=http://host.docker.internal:8099 ROUTING_URL=http://host.docker.internal:8099
```


```bash
cd e2e
npm ci
npm test
```

**Never commit a real activity file.** It shows where someone lives. The tests make their own.

### Adding a sport

Add it to `api/app/sports.py` and `frontend/src/services/sports.js`. It then has its own goals, stats and filters, and comes from Garmin with its history. See `docs/adr/003_sports.md`.

### Changing the database

Change the models, then create a migration and check what it does:

```bash
cd api
export DATABASE_URL=postgresql+psycopg://fitness:fitness@localhost:5434/fitness SECRET_KEY=development-only-secret-key-0000000
uv run alembic revision --autogenerate --rev-id 0002 -m "Describe the change"
```

### Publishing

A push to `main` runs the tests, then publishes `ghcr.io/alex9smith/fitness-tracker` with the tags `main` and `sha-<commit>`.
