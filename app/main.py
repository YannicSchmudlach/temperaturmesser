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


MUCUS = {"t", "o", "f", "s", "sp"}
BLEEDING = {"spot", "light", "medium", "heavy"}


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
                    "day DATE PRIMARY KEY, celsius NUMERIC(4,2))"
                )
                c.execute("ALTER TABLE temperatures ALTER COLUMN celsius DROP NOT NULL")  # Tage ohne Messung
                c.execute("ALTER TABLE temperatures ADD COLUMN IF NOT EXISTS period_start BOOLEAN NOT NULL DEFAULT false")
                for col in ("mucus TEXT", "bleeding TEXT", "sex BOOLEAN NOT NULL DEFAULT false"):
                    c.execute(f"ALTER TABLE temperatures ADD COLUMN IF NOT EXISTS {col}")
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
            "SELECT day, celsius, period_start, mucus, bleeding, sex FROM temperatures WHERE day > %s AND day <= %s ORDER BY day",
            (t - timedelta(days=60), t),  # Zyklus braucht mehr als das 30-Tage-Fenster
        ).fetchall()
        starts = [r[0] for r in c.execute(
            "SELECT day FROM temperatures WHERE period_start AND day > %s AND day <= %s ORDER BY day",
            (t - timedelta(days=365), t),
        ).fetchall()]
    all_rows = [(d, None if v is None else float(v), p, mu, bl, sx) for d, v, p, mu, bl, sx in rows]
    window = [r for r in all_rows if r[0] > t - timedelta(days=30)]
    pts = [(r[0], r[1]) for r in window if r[1] is not None]
    vals = [v for _, v in pts]
    stats = (
        {"avg": round(sum(vals) / len(vals), 2), "max": max(vals), "min": min(vals)}
        if vals
        else None
    )
    cyc = cycle([r[:4] for r in all_rows], t)
    # veralteter Anstieg ("Neuen Periodenbeginn eintragen?") taugt nicht für die Vorhersage
    high = date.fromisoformat(cyc["high_days"][0]) if cyc["high_days"] and cyc["status"] != "zu wenig Daten" else None
    return jsonify(
        data=[{"day": d.isoformat(), "celsius": v, "period_start": p, "mucus": mu, "bleeding": bl, "sex": sx}
              for d, v, p, mu, bl, sx in all_rows],  # 60 Tage (Vorbelegung, Zyklus)
        cycle=cyc,
        next_period=next_period(starts, t, high),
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
    mucus = body.get("mucus") or None
    if mucus is not None and not (isinstance(mucus, str) and mucus in MUCUS):
        return bad("Ungültiger Wert für Zervixschleim.")
    bleeding = body.get("bleeding") or None
    if bleeding is not None and not (isinstance(bleeding, str) and bleeding in BLEEDING):
        return bad("Ungültiger Wert für Blutung.")
    sex = body.get("sex", False)
    if not isinstance(sex, bool):
        return bad("Ungültiger Wert für Geschlechtsverkehr.")
    celsius = body.get("celsius")
    if celsius is None or celsius == "":  # Messung vergessen
        celsius = None
        if not (period_start or mucus or bleeding or sex):
            return bad("Bitte die Temperatur oder mindestens eine andere Angabe eintragen.")
    else:
        try:
            celsius = round(float(str(celsius).replace(",", ".")), 2)
        except ValueError:
            return bad("Ungültige Temperatur.")
        if not 34.0 <= celsius <= 43.0:
            return bad("Die Temperatur muss zwischen 34,0 und 43,0 °C liegen.")
    with db() as c:
        c.execute(
            "INSERT INTO temperatures (day, celsius, period_start, mucus, bleeding, sex) VALUES (%s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (day) DO UPDATE SET celsius = EXCLUDED.celsius, period_start = EXCLUDED.period_start, "
            "mucus = EXCLUDED.mucus, bleeding = EXCLUDED.bleeding, sex = EXCLUDED.sex",
            (day, celsius, period_start, mucus, bleeding, sex),
        )
    return jsonify(day=day.isoformat(), celsius=celsius, period_start=period_start, mucus=mucus, bleeding=bleeding, sex=sex)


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
