import os
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from asgiref.wsgi import WsgiToAsgi
from flask import Flask, jsonify, render_template, request

from app.cycle import cycle, next_period
from app.trend import trend

app = Flask(__name__)
TZ = ZoneInfo(os.environ.get("TZ", "Europe/Berlin"))


def db():
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


def init_db():
    for attempt in range(15):
        try:
            with db() as c:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS temperatures ("
                    "day DATE PRIMARY KEY, celsius NUMERIC(4,2) NOT NULL)"
                )
                c.execute("ALTER TABLE temperatures ADD COLUMN IF NOT EXISTS period_start BOOLEAN NOT NULL DEFAULT false")
            return
        except psycopg.OperationalError:
            if attempt == 14:
                raise
            time.sleep(1)


def today():
    return datetime.now(TZ).date()


def bad(msg):
    return jsonify(error=msg), 400


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    return "ok"


@app.get("/api/temperatures")
def list_temperatures():
    t = today()
    with db() as c:
        rows = c.execute(
            "SELECT day, celsius, period_start FROM temperatures WHERE day > %s AND day <= %s ORDER BY day",
            (t - timedelta(days=60), t),  # Zyklus braucht mehr als das 30-Tage-Fenster
        ).fetchall()
        starts = [r[0] for r in c.execute(
            "SELECT day FROM temperatures WHERE period_start AND day > %s AND day <= %s ORDER BY day",
            (t - timedelta(days=365), t),
        ).fetchall()]
    all_rows = [(d, float(v), p) for d, v, p in rows]
    window = [r for r in all_rows if r[0] > t - timedelta(days=30)]
    pts = [(d, v) for d, v, _ in window]
    vals = [v for _, v in pts]
    stats = (
        {"avg": round(sum(vals) / len(vals), 2), "max": max(vals), "min": min(vals)}
        if vals
        else None
    )
    return jsonify(
        data=[{"day": d.isoformat(), "celsius": v, "period_start": p} for d, v, p in all_rows],  # 60 Tage (Vorbelegung, Zyklus)
        cycle=cycle(all_rows, t),
        next_period=next_period(starts, t),
        stats=stats,
        trend=trend(pts, t + timedelta(days=1)),
        today=t.isoformat(),
    )


@app.post("/api/temperatures")
def save_temperature():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return bad("Ungültige Anfrage.")
    try:
        day = date.fromisoformat(str(body.get("day")))
    except ValueError:
        return bad("Ungültiges Datum.")
    if day > today():
        return bad("Das Datum darf nicht in der Zukunft liegen.")
    if day < today() - timedelta(days=365):
        return bad("Das Datum darf höchstens ein Jahr zurückliegen.")
    period_start = body.get("period_start", False)
    if not isinstance(period_start, bool):
        return bad("Ungültiger Wert für Periodenbeginn.")
    try:
        celsius = round(float(str(body.get("celsius")).replace(",", ".")), 2)
    except ValueError:
        return bad("Ungültige Temperatur.")
    if not 34.0 <= celsius <= 43.0:
        return bad("Die Temperatur muss zwischen 34,0 und 43,0 °C liegen.")
    with db() as c:
        c.execute(
            "INSERT INTO temperatures (day, celsius, period_start) VALUES (%s, %s, %s) "
            "ON CONFLICT (day) DO UPDATE SET celsius = EXCLUDED.celsius, period_start = EXCLUDED.period_start",
            (day, celsius, period_start),
        )
    return jsonify(day=day.isoformat(), celsius=celsius, period_start=period_start)


@app.delete("/api/temperatures/<day>")
def delete_temperature(day):
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return bad("Ungültiges Datum.")
    with db() as c:
        c.execute("DELETE FROM temperatures WHERE day = %s", (d,))
    return "", 204


init_db()
asgi_app = WsgiToAsgi(app)
