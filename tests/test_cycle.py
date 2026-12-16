from datetime import date, timedelta

from app.cycle import cycle, next_period

d0 = date(2026, 12, 1)
LOW = [36.4, 36.5, 36.4, 36.5, 36.4, 36.5]  # Tag 1-6, Max 36.5


def t(n):
    return d0 + timedelta(days=n - 1)


def R(vals, first=1, start=True):
    """Aufeinanderfolgende Tage ab Tag `first`; Periodenstart am ersten Wert."""
    return [(t(first + i), v, start and i == 0) for i, v in enumerate(vals)]


def status(rows, n):
    return cycle(rows, t(n))["status"]


def test_cycle():
    assert cycle(R([36.4] * 3, start=False), t(3))["label"] == "Bitte Periodenbeginn eintragen"
    assert cycle(R([36.4] * 3), t(47))["label"] == "Bitte Periodenbeginn eintragen"  # Start > 45 Tage her
    assert status(R([36.4] * 5), 5) == "zu wenig Daten"

    r = cycle(R(LOW + [36.6, 36.6, 36.7]), t(10))
    assert r["status"] == "wahrscheinlich unfruchtbar" and r["cycle_day"] == 10 and r["shift_day"] == "2026-12-09"
    assert r["label"].endswith("am 09.12.")
    assert r["high_days"] == ["2026-12-07", "2026-12-08", "2026-12-09"]
    r = cycle(R(LOW + [36.6, 36.6, 36.7]), t(9))  # bestätigender Tag selbst
    assert r["status"] == "möglicherweise fruchtbar" and "heute Abend" in r["label"] and len(r["high_days"]) == 3
    assert cycle(R(LOW), t(6))["high_days"] == []

    assert status(R(LOW + [36.6, 36.6, 36.65, 36.6]), 11) == "wahrscheinlich unfruchtbar"  # 4. Wert
    assert status(R(LOW + [36.6, 36.6, 36.65]), 9) == "möglicherweise fruchtbar"  # kein 4. Wert
    assert status(R(LOW + [36.6, 36.6, 36.65, 36.5]), 10) == "möglicherweise fruchtbar"  # 4. nicht höher
    assert status(R(LOW + [36.6, 36.6, 36.5]), 9) == "möglicherweise fruchtbar"  # gleich Max zählt nicht
    assert status(R(LOW + [36.4, 36.6, 36.7, 36.8]), 11) == "wahrscheinlich unfruchtbar"  # Kandidat später

    gap = R(LOW + [36.6, 36.7]) + [(t(10), 36.8, False)]  # Tag 9 fehlt
    assert cycle(gap, t(12))["shift_day"] is None

    shifted = R(LOW + [36.6, 36.7, 36.8])  # bestätigt am 09.12.
    assert status(shifted, 27) == "wahrscheinlich unfruchtbar"
    r = cycle(shifted, t(28))
    assert r["status"] == "zu wenig Daten" and r["label"] == "Neuen Periodenbeginn eintragen?"

    assert cycle([(t(1), 36.4, True), (t(3), 36.4, True)], t(6))["cycle_day"] == 6  # Doppeleintrag zählt nicht
    assert cycle(shifted + [(t(12), 36.4, True)], t(12))["cycle_day"] == 1  # neuer Start setzt zurück
    assert status(shifted + [(t(12), 36.4, True)], 12) == "zu wenig Daten"

    before = R([36.4] * 6 + [36.6, 36.7, 36.8], start=False) + [(t(10), 36.4, True)]  # Anstieg vor Periodenstart
    assert status(before, 10) == "zu wenig Daten"


def test_next_period():
    assert next_period([], t(1)) is None and next_period([t(1)], t(1)) is None
    r = next_period([t(1), t(29), t(58)], t(60))  # 28, 29 Tage -> Ø 28,5 -> aufgerundet 29
    assert r == {"date": t(58 + 29).isoformat(), "avg_length": 28.5}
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


if __name__ == "__main__":
    test_cycle()
    test_next_period()
    print("ok")
