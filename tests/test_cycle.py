from datetime import date, timedelta

from app.cycle import cycle, next_period

d0 = date(2026, 12, 1)
LOW = [36.4, 36.5, 36.4, 36.5, 36.4, 36.5]  # Tag 1-6, Max 36.5


def t(n):
    return d0 + timedelta(days=n - 1)


def R(vals, first=1, start=True):
    """Aufeinanderfolgende Tage ab Tag `first`; Periodenstart am ersten Wert."""
    return [(t(first + i), v, start and i == 0, None) for i, v in enumerate(vals)]


def M(rows, mucus):
    """Schleim setzen: {Tag-Nr: Schlüssel}."""
    return [(d, c, p, mucus.get((d - d0).days + 1)) for d, c, p, _ in rows]


def status(rows, n):
    return cycle(rows, t(n))["status"]


def test_cycle():
    assert cycle(R([36.4] * 3, start=False), t(3))["label"] == "Bitte Periodenbeginn eintragen"
    assert cycle(R([36.4] * 3), t(47))["label"] == "Bitte Periodenbeginn eintragen"  # Start > 45 Tage her
    assert status(R([36.4] * 5), 5) == "zu wenig Daten"

    r = cycle(R(LOW + [36.6, 36.6, 36.7]), t(10))
    assert r["status"] == "wahrscheinlich unfruchtbar" and r["cycle_day"] == 10 and r["shift_day"] == "2026-12-09"
    assert "am 09.12." in r["label"] and r["label"].endswith("(nur Temperatur, ohne Schleim-Gegenprobe)")
    assert r["high_days"] == ["2026-12-07", "2026-12-08", "2026-12-09"]
    r = cycle(R(LOW + [36.6, 36.6, 36.7]), t(9))  # bestätigender Tag selbst
    assert r["status"] == "möglicherweise fruchtbar" and "heute Abend" in r["label"] and len(r["high_days"]) == 3
    assert cycle(R(LOW), t(6))["high_days"] == []

    assert status(R(LOW + [36.6, 36.6, 36.65, 36.6]), 11) == "wahrscheinlich unfruchtbar"  # 4. Wert
    assert status(R(LOW + [36.6, 36.6, 36.65]), 9) == "möglicherweise fruchtbar"  # kein 4. Wert
    assert status(R(LOW + [36.6, 36.6, 36.65, 36.5]), 10) == "möglicherweise fruchtbar"  # 4. nicht höher
    assert status(R(LOW + [36.6, 36.6, 36.5]), 9) == "möglicherweise fruchtbar"  # gleich Max zählt nicht
    assert status(R(LOW + [36.4, 36.6, 36.7, 36.8]), 11) == "wahrscheinlich unfruchtbar"  # Kandidat später

    gap = R(LOW + [36.6, 36.7]) + [(t(10), 36.8, False, None)]  # Tag 9 fehlt
    assert cycle(gap, t(12))["shift_day"] is None

    def ohne(rows, *tage):  # Messung vergessen, übrige Angaben bleiben
        return [(d, None if (d - d0).days + 1 in tage else c, p, m) for d, c, p, m in rows]

    assert cycle(ohne(R([36.4] * 3), 1), t(3))["cycle_day"] == 3  # Periodenbeginn zählt auch ohne Messung
    assert status(ohne(R(LOW), 3), 6) == "zu wenig Daten"  # nur 5 Messwerte
    assert cycle(ohne(R(LOW + [36.6, 36.7, 36.8]), 8), t(10))["shift_day"] is None  # Lücke im Anstieg
    r = cycle(ohne(M(R([36.4] * 3), {3: "f"}), 1, 2, 3), t(3))
    assert r["label"] == "fruchtbar (Zervixschleim)"  # Schleim ganz ohne Messung

    shifted = R(LOW + [36.6, 36.7, 36.8])  # bestätigt am 09.12.
    assert status(shifted, 27) == "wahrscheinlich unfruchtbar"
    r = cycle(shifted, t(28))
    assert r["status"] == "zu wenig Daten" and r["label"] == "Neuen Periodenbeginn eintragen?"

    assert cycle([(t(1), 36.4, True, None), (t(3), 36.4, True, None)], t(6))["cycle_day"] == 6  # Doppeleintrag zählt nicht
    assert cycle(shifted + [(t(12), 36.4, True, None)], t(12))["cycle_day"] == 1  # neuer Start setzt zurück
    assert status(shifted + [(t(12), 36.4, True, None)], 12) == "zu wenig Daten"

    before = R([36.4] * 6 + [36.6, 36.7, 36.8], start=False) + [(t(10), 36.4, True, None)]  # Anstieg vor Periodenstart
    assert status(before, 10) == "zu wenig Daten"

    # Schleim-Gegenprobe (Sensiplan): Temperaturanstieg bestätigt am Tag 9, Höhepunkt = letzter fruchtbarer Tag
    base = R(LOW + [36.6, 36.7, 36.8, 36.8, 36.8, 36.8])  # Tag 1-12
    mu = {5: "f", 6: "s", 7: "sp", 8: "sp", 9: "s"}  # Höhepunkt Tag 9
    full = {**mu, 10: "t", 11: "o", 12: "t"}  # Beobachtungen an den 3 Tagen danach
    rows9 = base[:9]
    r = cycle(M(rows9, mu), t(10))
    assert r["peak_day"] == t(9).isoformat()
    assert r["status"] == "möglicherweise fruchtbar" and "warte auf Schleim-Höhepunkt" in r["label"]
    assert status(M(base, full), 12) == "möglicherweise fruchtbar"  # Höhepunkt + 3 noch nicht überschritten
    assert status(M(base, full), 13) == "wahrscheinlich unfruchtbar"  # beides bestätigt
    assert status(ohne(M(base, full), 11, 12), 13) == "wahrscheinlich unfruchtbar"  # Schleim ohne Messung zählt für die Gegenprobe
    r = cycle(M(base, mu), t(13))  # Beobachtungen an Tag 10-12 fehlen
    assert r["status"] == "möglicherweise fruchtbar" and r["label"] == "Schleim an den 3 Tagen nach dem Höhepunkt eintragen"
    assert status(M(base, {**full, 11: None}), 13) == "möglicherweise fruchtbar"  # eine Lücke genügt
    assert cycle(M(base, {4: "f", 8: "sp"}), t(13))["peak_day"] == t(8).isoformat()
    assert cycle(M(base, {4: "sp", 8: "f"}), t(13))["peak_day"] == t(8).isoformat()  # Qualität steigt/fällt: letzter Tag zählt
    assert cycle(M(base, {10: "f", 11: "t", 12: "t"}), t(13))["status"] == "möglicherweise fruchtbar"  # Höhepunkt nach dem Anstieg
    # früher Ausreißer (Tag 3) hebelt die Gegenprobe nicht aus, solange später fruchtbarer Schleim kommt
    early = {3: "sp", 7: "f", 8: "f"}
    assert status(M(base[:10], early), 10) == "möglicherweise fruchtbar"
    assert status(M(base, {**early, 9: "t", 10: "t", 11: "t"}), 12) == "wahrscheinlich unfruchtbar"  # Tag 8 + 3 beobachtet
    r = cycle(M(base, {5: "t", 6: "o"}), t(14))  # kein Höhepunkt (best < 2)
    assert r["status"] == "möglicherweise fruchtbar" and "kein Schleim-Höhepunkt" in r["label"] and r["peak_day"] is None
    assert cycle(base, t(14))["status"] == "wahrscheinlich unfruchtbar"  # ohne Schleim wie bisher
    pre = [(t(-5), 36.4, False, "sp")]  # Schleim vor dem Zyklusstart zählt nicht
    r = cycle(pre + base, t(14))
    assert r["status"] == "wahrscheinlich unfruchtbar" and r["peak_day"] is None
    assert cycle(M(base, {**full, 3: "xx"}), t(13))["status"] == "wahrscheinlich unfruchtbar"  # unbekannter Wert wird übersprungen
    r = cycle(M(base, full), t(28))  # veraltet schlägt Schleim
    assert r["status"] == "zu wenig Daten" and r["label"] == "Neuen Periodenbeginn eintragen?" and r["high_days"]
    r = cycle(M(R([36.4] * 3), {3: "f"}), t(3))  # fruchtbarer Schleim reicht ohne 6 Temperaturen
    assert r["status"] == "möglicherweise fruchtbar" and r["label"] == "fruchtbar (Zervixschleim)"
    assert cycle(M(R([36.4] * 3), {2: "f", 3: "t"}), t(3))["status"] == "zu wenig Daten"  # letzter Schleim trocken


def test_next_period():
    assert next_period([], t(1)) is None and next_period([t(1)], t(1)) is None
    r = next_period([t(1), t(29), t(58)], t(60))  # 28, 29 Tage -> Ø 28,5 -> aufgerundet 29
    assert r == {"date": t(58 + 29).isoformat(), "avg_length": 28.5, "source": "nach Zykluslänge"}
    assert next_period([t(1), t(10)], t(10)) is None  # 9 Tage unplausibel
    assert next_period([t(1), t(10), t(38)], t(40))["avg_length"] == 28  # 9 ignoriert
    assert next_period([t(1), t(70), t(98)], t(100))["avg_length"] == 28  # 69 > 45 ignoriert
    s = [t(1), t(45), t(89)]  # nur die letzten 6 Längen zählen
    for _ in range(6):
        s.append(s[-1] + timedelta(days=20))
    assert next_period(s, s[-1])["avg_length"] == 20
    assert next_period([t(1), t(29)], t(29 + 45)) is not None
    assert next_period([t(1), t(29)], t(29 + 46)) is None  # veraltet
    assert next_period([t(1), t(3), t(30)], t(31))["avg_length"] == 29  # Doppeleintrag t(3) zählt nicht
    r = next_period([t(1), t(29)], t(40), first_high=t(37))  # Temperaturanstieg + 14 Tage
    assert r["date"] == t(51).isoformat() and r["source"] == "nach Temperaturanstieg" and r["avg_length"] == 28
    r = next_period([t(1)], t(20), first_high=t(15))  # ohne Zykluslänge
    assert r["date"] == t(29).isoformat() and r["avg_length"] is None
    assert next_period([t(1)], t(60), first_high=t(15)) is None  # veraltet
    # alter Anstieg: Funktion bleibt rechnerisch konsistent (Startdatum alt genug nur bis 45 Tage)
    assert next_period([t(1)], t(40), first_high=t(8))["date"] == t(22).isoformat()


if __name__ == "__main__":
    test_cycle()
    test_next_period()
    print("ok")
