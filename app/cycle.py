from datetime import timedelta

SHIFT = 0.2  # °C über dem Maximum der 6 Vortage
RANK = {"t": 0, "o": 1, "f": 2, "s": 3, "sp": 4}  # Zervixschleim
STALE_DAYS = 18  # so lange nach dem Anstieg bleibt die Aussage gültig (Lutealphase)


def merge_starts(starts):
    """Ein Periodenbeginn höchstens 3 Tage nach dem vorigen ist ein Doppeleintrag und zählt nicht."""
    out = []
    for d in starts:
        if not out or (d - out[-1]).days > 3:
            out.append(d)
    return out


def cycle(rows, today):
    """rows: [(date, celsius oder None, period_start, mucus)] aufsteigend. 3-über-6-Regel im aktuellen Zyklus,
    mit Schleim-Gegenprobe (Sensiplan), sobald im Zyklus Schleim eingetragen ist."""
    starts = [d for d in merge_starts([d for d, _, p, _ in rows if p]) if d <= today and (today - d).days <= 45]
    if not starts:
        return {"status": "zu wenig Daten", "label": "Bitte Periodenbeginn eintragen", "cycle_day": None, "shift_day": None, "high_days": [], "peak_day": None}
    start = max(starts)
    cyc = [r for r in rows if start <= r[0] <= today]
    vals = [(d, c) for d, c, _, _ in cyc if c is not None]  # Tag ohne Messung = Lücke
    mucus = [(d, RANK[m]) for d, _, _, m in cyc if m in RANK]  # unbekannte Werte werden übersprungen
    # Höhepunkt = letzter Tag mit fruchtbarem Schleim (Rang >= 2); strenger als Sensiplan (bester Tag), mit Absicht:
    # ein früher Ausreißer soll die Gegenprobe nicht aushebeln.
    peak = max((d for d, r in mucus if r >= 2), default=None)
    seen = {d for d, _ in mucus}  # Tage mit eingetragenem Schleim (auch trocken)
    out = {"status": "zu wenig Daten", "label": "zu wenig Daten", "cycle_day": (today - start).days + 1, "shift_day": None, "high_days": [],
           "peak_day": peak.isoformat() if peak else None}
    one = timedelta(days=1)
    for i in range(6, len(vals)):
        high = max(c for _, c in vals[i - 6 : i])
        nxt = vals[i : i + 4]
        # die höheren Werte müssen an aufeinanderfolgenden Kalendertagen liegen
        run = []
        for k, n in enumerate(nxt):
            if n[0] != nxt[0][0] + k * one or n[1] <= high:
                break
            run.append(n)
        if len(run) >= 3 and run[2][1] - high >= SHIFT - 1e-9:
            run = run[:3]
        elif len(run) == 4:
            pass
        else:
            continue
        day = run[-1][0]
        out["shift_day"] = day.isoformat()
        out["high_days"] = [d.isoformat() for d, _ in run]
        if (today - day).days > STALE_DAYS:
            out["label"] = "Neuen Periodenbeginn eintragen?"
        elif today > day and mucus and not (peak and today > peak + 3 * one):
            out.update(status="möglicherweise fruchtbar", label="Temperaturanstieg bestätigt – " + (
                "warte auf Schleim-Höhepunkt + 3 Tage" if peak else "kein Schleim-Höhepunkt erkennbar"))
        elif today > day and mucus and not all(peak + k * one in seen for k in (1, 2, 3)):
            out.update(status="möglicherweise fruchtbar", label="Schleim an den 3 Tagen nach dem Höhepunkt eintragen")
        elif today > day:  # erst ab dem Abend des bestätigenden Tages
            out.update(status="wahrscheinlich unfruchtbar",
                       label=f"wahrscheinlich unfruchtbar – Temperaturanstieg bestätigt am {day:%d.%m.}"
                       + ("" if mucus else " (nur Temperatur, ohne Schleim-Gegenprobe)"))
        else:
            out.update(status="möglicherweise fruchtbar", label="Anstieg bestätigt – ab heute Abend wahrscheinlich unfruchtbar")
        return out
    if mucus and mucus[-1][1] >= 2:  # Schleim allein reicht für "fruchtbar", nie für "unfruchtbar"
        out.update(status="möglicherweise fruchtbar", label="fruchtbar (Zervixschleim)")
    elif len(vals) >= 6:
        out.update(status="möglicherweise fruchtbar", label="möglicherweise fruchtbar")
    return out


def next_period(starts, today, first_high=None):
    """starts: Daten der Periodenbeginne aufsteigend. Vorhersage: erster höherer Wert + 14 Tage, sonst letzter Start + gerundeter Mittelwert."""
    starts = merge_starts(starts)
    if not starts or (today - starts[-1]).days > 45:  # veraltet: Periodenbeginn fehlt vermutlich
        return None
    lengths = [(b - a).days for a, b in zip(starts, starts[1:])][-6:]
    lengths = [n for n in lengths if 15 <= n <= 45]
    avg = sum(lengths) / len(lengths) if lengths else None
    if first_high:  # Lutealphase ~14 Tage nach dem ersten höheren Wert
        return {"date": (first_high + timedelta(days=14)).isoformat(), "avg_length": avg and round(avg, 1), "source": "nach Temperaturanstieg"}
    if avg is None:
        return None
    return {"date": (starts[-1] + timedelta(days=int(avg + 0.5))).isoformat(), "avg_length": round(avg, 1), "source": "nach Zykluslänge"}
