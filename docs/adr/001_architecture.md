# 001 Architecture

## Design

One image holds a FastAPI application, which serves both the API and the built frontend. Postgres stores the data.
Serving both from one address means there is no CORS to manage, and the browser sends the login cookie with each API call.

It runs as one process. Background work runs inside it, so that whoever hosts it doesn't have to set up a scheduler.

### Users

Cloudflare Access sits in front of the application and signs a token for each request, which the application checks to find out who the user is.
A user is created the first time someone visits. There are no roles.

Every query for activities or goals filters by user. Another user's activity gives the same 404 as one that doesn't exist.

Requests that change something are refused if they come from another website, because the browser may send the login cookie with those too.

### Data

Everything is in Postgres, including original activity files, so one database backup covers it all. An activity's file is normally well under 1 MB.
Keeping the files means activities can be read again if the app later learns to use more of what's in them.

### Structure

Each feature has its own package, and only its `service.py` reads or writes its data.
