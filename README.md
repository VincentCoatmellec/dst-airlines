# dst-airlines ✈️

Predicts whether an Air France flight from Paris-CDG to Nice, London
Heathrow or Lisbon will leave late, and by how many minutes.

Academic project (DataScientest), built by two people and running in
production on an AWS VM.

## How it works

```mermaid
flowchart LR
    A[Air France API<br>weather<br>events<br>holidays] -->|daily jobs| B[(PostgreSQL)]
    B -->|dbt| C[features_ml]
    C -->|training| D[MLflow<br>model registry]
    D -->|champion model| E[FastAPI]
    C --> E
    E --> F[Streamlit page]
```

1. **Ingestion**: Python jobs, run by cron every morning, load flights
   (Air France API), observed and forecast weather (Meteostat, Open-Meteo),
   disruption events (GDELT, Event Registry) and public/school holidays.
2. **Transformation**: dbt builds one table of model features per flight.
3. **Machine learning**: scikit-learn models (delayed yes/no, and delay in
   minutes), tracked in MLflow. A new model only replaces the served one
   (the `champion`) after beating it on flights it has never seen. Data
   drift is checked every week.
4. **Serving**: a FastAPI API predicts the delay of an upcoming flight,
   and a Streamlit page lets you pick a flight and see its delay risk.

## Tech stack

Python · PostgreSQL · dbt · scikit-learn · MLflow · FastAPI · Streamlit ·
Docker Compose · pytest · GitHub Actions · ghcr.io · AWS EC2

## Repository layout

| Folder | Content |
|---|---|
| `jobs/`, `src/` | data ingestion (one job per source) |
| `transforms/` | dbt models |
| `ml/` | training, model comparison, drift check |
| `api/` | FastAPI app |
| `ui/` | Streamlit page |
| `tests/` | pytest suite |
| `scripts/` | cron schedule, database backup, deploy script |

## Run it locally

Needs Docker, and API keys for the data sources.

```bash
cp .env.example .env          # then fill in your keys
docker compose up -d          # Postgres, MLflow, API, UI

# Create the tables, then load every source (same order as the cron)
docker compose run --rm jobs scripts.create_tables
for job in daily_weather daily_flights daily_events daily_weather_forecast \
           fetch_upcoming_flights weekly_holidays; do
  docker compose run --rm jobs jobs.$job
done

docker compose --profile tools run --rm dbt run     # build the features
docker compose run --rm jobs ml.train               # delayed yes/no
docker compose run --rm jobs ml.train_regression    # delay in minutes
```

The API serves the models tagged `champion` in MLflow: tag both, restart
the API, then open <http://localhost:8501>.

```bash
docker compose run --rm jobs ml.set_champion flight_delay_classifier 1
docker compose run --rm jobs ml.set_champion flight_delay_duration_regressor 1
docker compose restart api
```

Tests: `pytest` (they need a Postgres and only ever use the `test` schema).

## Deployment

Click **Actions → Deploy → Run workflow**. GitHub runs the tests, builds
the Docker images, pushes them to ghcr.io, then the VM downloads them,
backs up the database and restarts the API and the UI
([scripts/deploy.sh](scripts/deploy.sh)). Retraining and promoting a
model stay manual decisions.

## Limits

- Delays are hard to predict from schedule and weather data alone: the
  model catches only part of the delays, and the minutes estimate stays
  rough. Its predictions are an indication, not a promise.
- The flight history is small: the Air France API only gives access to
  recent flights, so the data had to be collected day by day and covers
  only a few months, which limits what the model can learn.

## Next steps

- Replace cron with Airflow, to chain the jobs (dbt only after a
  successful ingestion), retry failures and see every run in one place.
- Monitor the API and the VM with Prometheus and Grafana (requests,
  response times, errors, memory), with dashboards and alerts.
