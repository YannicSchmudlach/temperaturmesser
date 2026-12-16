from datetime import timedelta

SHIFT = 0.2  # °C über dem Maximum der 6 Vortage
STALE_DAYS = 18  # so lange nach dem Anstieg bleibt die Aussage gültig (Lutealphase)


def merge_starts(starts):
    """Ein Periodenbeginn höchstens 3 Tage nach dem vorigen ist ein Doppeleintrag und zählt nicht."""
    out = []
    for d in starts:
        if not out or (d - out[-1]).days > 3:
            out.append(d)
    return out


def cycle(rows, today):
    """rows: [(date, celsius, period_start)] aufsteigend. 3-über-6-Regel im aktuellen Zyklus."""
    starts = [d for d in merge_starts([d for d, _, p in rows if p]) if d <= today and (today - d).days <= 45]
    if not starts:
        return {"status": "zu wenig Daten", "label": "Bitte Periodenbeginn eintragen", "cycle_day": None, "shift_day": None, "high_days": []}
    start = max(starts)
    vals = [(d, c) for d, c, _ in rows if start <= d <= today]
    out = {"status": "zu wenig Daten", "label": "zu wenig Daten", "cycle_day": (today - start).days + 1, "shift_day": None, "high_days": []}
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
        elif today > day:  # erst ab dem Abend des bestätigenden Tages
            out.update(status="wahrscheinlich unfruchtbar",
                       label=f"wahrscheinlich unfruchtbar – Temperaturanstieg bestätigt am {day:%d.%m.}")
        else:
            out.update(status="möglicherweise fruchtbar", label="Anstieg bestätigt – ab heute Abend wahrscheinlich unfruchtbar")
        return out
    if len(vals) >= 6:
        out.update(status="möglicherweise fruchtbar", label="möglicherweise fruchtbar")
    return out


def next_period(starts, today):
    """starts: Daten der Periodenbeginne aufsteigend. Vorhersage = letzter Start + gerundeter Mittelwert."""
    starts = merge_starts(starts)
    if not starts or (today - starts[-1]).days > 45:  # veraltet: Periodenbeginn fehlt vermutlich
        return None
    lengths = [(b - a).days for a, b in zip(starts, starts[1:])][-6:]
    lengths = [n for n in lengths if 15 <= n <= 45]
    if not lengths:
        return None
    avg = sum(lengths) / len(lengths)
    return {"date": (starts[-1] + timedelta(days=int(avg + 0.5))).isoformat(), "avg_length": round(avg, 1)}
