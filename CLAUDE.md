# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This is a personal workout tracking system. When triggered, a Google Cloud Function pulls heart-rate data from the Polar AccessLink API, combines them with data in an existing PostgresSQL database, enriches this data based on their source (YouTube, FitOn), and inserts into a different PostgreSQL database. The repo uses **Sapling** (not git) for version control.

## Development Setup

- **Python 3.14** (see `.python-version`), managed with **Poetry**
- Activate the virtual env: `poetry shell`
- Install dependencies: `poetry install`
- Formatting: `black` and `isort` (isort uses the "black" profile)

## Running Tests

Tests use `unittest` with `testing.postgresql` (spins up a real temporary PostgreSQL instance). All test files follow the `test_*.py` naming convention.

```bash
# Run all tests
python -m pytest src/

# Run a single test file
python -m pytest src/workout_sources/tests/test_youtube.py

# Run a single test
python -m pytest src/workout_sources/tests/test_youtube.py::TestYoutube::test_tags_missing
```

Test locations:
- `src/db/workout/tests/` — workout DB model tests
- `src/refresh_function/tests/` — refresh function tests, including matching workouts to sources
- `src/utils/tests/` — utility tests
- `src/workout_sources/tests/` — video source parsing tests

The test base class is `src/utils/test_base.py:TestBase`, which sets up a temporary PostgreSQL database with fixture data (defined in `src/utils/test_db.py`). Tests that need a database should inherit from `TestBase` and call `cls.create_test_db()` in `setUpClass`.

## Running Scripts

```bash
python -m src.scripts.name_of_script
```

## Architecture

### Refresh Function (2nd gen Cloud Function)

**`src/refresh_function/`** — Data ingestion. Pulls new exercises from Polar API, matches them with video sources from the `source_input` DB, and saves to the `workouts` DB. Entry point: `main.py:http`. Uses `ProcessData` in `polar.py` to coordinate the pipeline.

Shared code (`utils/`, `db/`, `polar_api/`, `workout_sources/`) is symlinked into `src/refresh_function/src/` so that it is included in the deployed package.

Deploy with `src/refresh_function/deploy.sh` (`--dry-run` prints the commands without deploying). It uploads the working copy, so check out the right commit first. The `refresh_polar_data` Cloud Scheduler job calls the function daily at 04:00 UTC.

`src/refresh_function/requirements.txt` is generated from the lockfile. The command is in `pyproject.toml`.

### Database Layer (`src/db/`)

Uses **Peewee ORM** with `playhouse.postgres_ext` for PostgreSQL-specific types.

- **Two separate databases** connected via `src/utils/db_utils.py:DBConnection`:
  - `workouts` DB — main data store (`src/db/workout/models.py`)
  - `source_input` DB — raw source input (`src/db/sources/models.py`)
- Key models: `Workouts`, `Sources`, `Equipment`, `Tags` with many-to-many relationships
- **Materialized views**: `WorkoutsMaterialized` and `SourcesMaterialized` flatten the many-to-many joins for efficient reads. Created from SQL in `src/db/workout/sql/`. Refreshed after each data ingestion.
- `BaseModel` (`src/db/base_model.py`) provides `as_dict()` and `json_friendly()` for serialization.

### Workout Sources (`src/workout_sources/`)

Parsers for video workout platforms. `youtube.py` extracts video IDs from URLs and fetches metadata. `fiton.py` handles FitOn workouts. `source_consts.py` contains mappings of known workout sources.

### Configuration

- `app_config.json` — DB connection settings and feature flags (gitignored; `src/refresh_function/` has its own copy)
- `src/utils/config.py` — reads `app_config.json` (cached)
- `secrets.yml` — GCP credentials paths (gitignored)
- DB connections go through Unix sockets via Cloud SQL Proxy (`/cloudsql/`)
- utils/ contains helper functions and utilities for interacting with GCP, doing logging and so on.

### Import Style

All internal imports use absolute paths from the repo root: `from src.db.workout import models`, `from src.utils import log`, etc.
