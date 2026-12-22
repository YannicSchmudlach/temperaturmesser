# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Basal body temperature / cycle tracker (German UI). Flask app served by uvicorn via `asgiref.WsgiToAsgi`, PostgreSQL via psycopg 3, deps managed with uv. Production target is a Raspberry Pi (arm64) running `docker compose`; the main device using the page is a Google Pixel phone, so the UI is mobile-first.

## Commands

Everything runs in Docker. The Windows dev host has no uv and only Python 3.8, so do not run the app or tests on the host.

```sh
cp .env.example .env                 # once; .env is gitignored, needs POSTGRES_* and TZ
docker compose up -d --build         # app on http://localhost:8000
docker compose exec web python -m tests.test_cycle    # assert-based self-checks, no pytest
docker compose exec web python -m tests.test_trend
docker compose exec web python -c "from tests.test_cycle import test_next_period; test_next_period()"  # single test
docker compose exec web python scripts/smoke_test.py  # HTTP smoke test via requests
```

- `scripts/smoke_test.py` aborts if the DB has any data: run it only on an empty instance.
- To test without touching a real DB, use a separate compose project with its own volume and port, e.g. `docker compose -p temptest -f docker-compose.yml -f <override setting web ports to "8010:8000"> up -d --build`, and tear it down with `docker compose -p temptest ... down -v`.
- Never run `down -v` on the default project; it deletes the real data volume `pgdata`.
- Updating dependencies: `uv lock` inside a container, e.g. `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`. The Dockerfile uses `uv sync --frozen`.

## Architecture

- **`app/main.py`:** all routes (`/`, `/health`, `GET|POST /api/temperatures`, `DELETE /api/temperatures/<day>`) and DB access.
  - There is no ORM. Each request opens a new connection with `with db()`.
  - `init_db()` runs at import time. It retries the connection because postgres may start slower.
  - The schema is one table, `temperatures`, keyed by `day`: one row per day, saved by upsert. `celsius` is NULL when she forgot to measure; at least one field must be set.
- **Schema changes must stay additive** (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`). The Pi upgrades in place over existing data with `git pull && docker compose up -d --build`.
- **The GET endpoint builds all derived data server-side.**
  - It returns 60 days of `data`: the frontend uses the extra days for form prefill and overwrite checks.
  - `stats` and `trend` are computed only over the 30-day chart window.
  - `cycle` is computed from the 60 days, and `next_period` from the period starts of the last 365 days.
  - "Today" comes from the `TZ` env (default Europe/Berlin), not UTC. The frontend and tests take `today` from the API.
- **`app/trend.py`:** a pure function. It runs a linear regression over the last ≤7 points within 10 days and labels the result steigend/fallend/stabil.
- **`app/cycle.py`:** pure, safety-relevant fertility logic, covered by `tests/test_cycle.py`. Its rules are deliberately conservative: errors must never show "wahrscheinlich unfruchtbar" wrongly. When changing it, keep these rules and extend the tests:
  - **Cycle start:** the latest `period_start` at most 45 days ago. `merge_starts` drops a start that is at most 3 days after the previous one.
  - **3-über-6 rule:** 3 higher values must lie on consecutive calendar days. The 3rd must be at least +0.2 °C, otherwise a 4th higher value is enough.
  - **Missing measurement:** a row without `celsius` is a gap for the temperature rule, but its period start and mucus still count.
  - **Infertility timing:** "unfruchtbar" applies only from the day after the confirming day.
  - **Stale rule:** after 18 days, the status falls back to "zu wenig Daten".
  - **Mucus double check:** it applies as soon as any mucus is recorded in the cycle. The peak is the last day with rank ≥ 2 (stricter than Sensiplan, on purpose). Mucus must be recorded on peak+1..+3, and today must be after peak+3. Without any mucus, the result is temperature-only and the label says so.
  - **`next_period`:** first high day + 14 if a shift is confirmed, otherwise the mean of the last ≤6 plausible cycle lengths (15–45 days).
- **Frontend** (`app/templates/index.html`, `app/static/app.js`, `app/static/style.css`): no build step. Chart.js 4.4.7 is vendored in `app/static/vendor/` because the Pi may be offline. `app.js` holds some state that matters:
  - The `dirty` flag keeps typed input when the user switches apps (visibilitychange/pageshow). The date resets only on a new day.
  - `autoTicked`: bleeding of light or more auto-ticks the period start, and the code unticks only what it ticked itself.
  - The y-axis mode is stored in `localStorage.yZoom`. Zoom uses explicit min/max rounded to 0.1 so tick labels stay aligned.
  - Red chart points appear only when the status is "wahrscheinlich unfruchtbar".
- **Server validation:** temperatures must be 34–43 °C, and a comma decimal separator is accepted. The date must not be in the future and at most 365 days back. Mucus keys are `t/o/f/s/sp` and bleeding keys are `spot/light/medium/heavy`; both are stored as NULL when empty. Error messages are in German.

## Conventions

- UI text, error messages and comments are in German.
- `README.md` is the user-facing German doc (Pi setup, backup via `pg_dump`). Update it when behaviour visible to the user changes.
