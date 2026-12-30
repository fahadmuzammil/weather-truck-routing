# Weather-aware truck routing

A React and Django app that compares three truck routes and recommends one based on weather
risk, load weight and travel time.

- Three routes on a map, with weather checkpoints every 10, 25 or 50 miles
- Weather read at the truck's estimated arrival time at each checkpoint
- Risk levels from the assessment's wind, rain, snow and load rules
- A weather heatmap along the trip corridor with a 0–48 hour slider

## Run it

You need Python 3.12+ and Node 20+. No API keys.

```bash
# Terminal 1: API on http://127.0.0.1:8000
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DJANGO_DEBUG=true python manage.py runserver

# Terminal 2: app on http://localhost:5173
cd frontend
npm install
npm run dev
```

Tests, from `backend/`: `python manage.py test`

## Deploy

**Vercel:** import the repository. `vercel.json` deploys the React app and the Django API together.
No environment variables are needed.

**Docker or Render:** the Dockerfile builds one service that serves both. On Render, choose
**New > Blueprint** and select this repository.

## How it works

| Step | Code |
|---|---|
| Find the places (Nominatim) | `services/geocoding.py` |
| Build three distinct routes (OSRM) | `services/directions.py` |
| Place checkpoints and compute each ETA | `services/planner.py`, `services/geometry.py` |
| Fetch hourly forecasts (Open-Meteo) | `services/forecast.py` |
| Apply the risk and load rules | `services/risk.py` |
| Rank the routes | `services/recommendation.py` |
| Draw the heatmap | `frontend/src/lib/heatmapLayer.ts` |

**Three routes.** OSRM often returns only one or two routes on long trips. The app then asks for
routes through points to either side of the direct one. It drops any that share more than 85% of
their road with another route or take over 1.7 times as long as the fastest.

**ETAs.** Arrival times follow the router's own time for each driving step, not an average speed.

**Risk miles.** Each checkpoint stands for half the gap on either side, so the miles at each risk
level add up to the route's length.

**Weather requests.** Points in the same grid cell share one forecast. Cells are about 7 miles wide,
and larger on very long trips, so one trip never uses up the free weather service's limit.

**Heatmap.** How much each forecast point affects each screen cell is computed only when the map
moves. The slider then only re-weighs those cells, which keeps it smooth.

## Assumptions

- Wind means sustained wind. Gusts are shown but don't change the risk level.
- Exactly 1.00 in/hr of rain and 3.0 in/hr of snow count as Severe, as in the rules table.
- A route with No Travel weather ranks below any route without it. If every route has it, the app
  advises against travelling and shows the least bad one.
- The slider starts at the departure time.
- Missing forecast data is an error, never treated as low risk.

## Limits

- OSRM's public server uses car routing. It doesn't know about truck height, weight or hazmat
  limits. `TRUCK_TIME_FACTOR` scales its travel times.
- ETAs don't include fuel stops or required driver rest breaks.
- The public OSRM, Nominatim and Open-Meteo servers have fair-use limits, so several new trips
  within a minute can be refused. Results are cached, but
  production use would need paid or self-hosted versions.

## AI assistance

This project was built with the help of Claude, an AI assistant by Anthropic.
