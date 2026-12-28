# polar-hr

Note to self:
* This repo uses sapling not git.
* Uses poetry (```poetry shell```)

## Scripts

Run them using ```python -m src.scripts.name_of_script```

## Connect to the DB

One-off setup:
```
gcloud components install cloud-sql-proxy
gcloud auth application-default login
```

Start the proxy, which creates the sockets that the code connects to in `/cloudsql`:
```
cloud-sql-proxy --unix-socket /cloudsql workout-368502:us-central1:workout-db
```

To connect manually:
```
gcloud beta sql connect workout-db --database workouts
```

## Test the Cloud Function locally

The tests use a temporary Postgres database, so they are safe to run at any time:
```
poetry run python -m pytest src
```

To run the function itself, start the proxy as above. **This uses the live databases**, so any new workouts will be saved.
```
cd src/refresh_function
poetry run functions-framework --target http
```

Then, in another terminal:
```
curl -X POST http://localhost:8080
```

It returns a `statusCode` of 200, or 500 if the run failed. The logs are printed by `functions-framework`.

To check what would be deployed, without deploying it:
```
src/refresh_function/deploy.sh --dry-run
```
