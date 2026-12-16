# Temperatur-Tracker

Flask + PostgreSQL + uvicorn, läuft komplett in Docker (auch auf dem Raspberry Pi, arm64).

## Start auf dem Pi

```sh
cp .env.example .env     # Passwort in .env ändern
docker compose up -d --build
```

Dann `http://<pi-ip>:8000` öffnen.

## Smoke-Test

```sh
docker compose exec web python scripts/smoke_test.py
```

Der Test läuft nur auf einer leeren Installation (er bricht ab, sobald Daten vorhanden sind) und löscht seine Testeinträge wieder.

Trend-Selbsttest:

```sh
docker compose exec web python -m tests.test_trend
docker compose exec web python -m tests.test_cycle
```

## Zyklus-Status

Beim ersten Tag der Periode die Checkbox "Periode hat heute begonnen" setzen. Die App wertet die Temperaturmethode (3-über-6-Regel) im aktuellen Zyklus aus: Steigen drei Messwerte in Folge über das Maximum der 6 Vortage (der dritte um mindestens 0,2 °C, sonst reicht ein vierter höherer Wert), gilt der Tag als "wahrscheinlich unfruchtbar". Nur zur Orientierung, kein Verhütungsmittel.

## Backup

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql
```
