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

Zusätzliche Tagesangaben (optional, auch ohne Temperatur, wenn das Messen vergessen wurde): Zervixschleim (trocken, nichts, feucht, cremig = S, spinnbar = S+), Blutung (Schmier, leicht, mittel, stark) und Geschlechtsverkehr. Sobald im aktuellen Zyklus Schleim eingetragen ist, gilt die Sensiplan-Doppelprüfung: "wahrscheinlich unfruchtbar" erst, wenn der Temperaturanstieg bestätigt ist UND mehr als 3 Tage seit dem Schleim-Höhepunkt (letzter Tag mit mindestens feuchtem Schleim) vergangen sind und an diesen 3 Tagen Schleim eingetragen wurde. Ein Tag ohne Messung ist eine Lücke: Fehlt er mitten im Anstieg, gilt dieser nicht als bestätigt. Fruchtbarer Schleim zeigt "fruchtbar", auch bei wenigen Temperaturwerten. Die nächste Periode wird nach bestätigtem Temperaturanstieg als erster höherer Wert + 14 Tage vorhergesagt, sonst aus der durchschnittlichen Zykluslänge.

## Backup

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql
```
