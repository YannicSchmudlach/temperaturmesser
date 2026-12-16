from datetime import date, timedelta

from app.trend import trend

d0 = date(2026, 1, 1)


def pts(vals):
    return [(d0 + timedelta(days=i), v) for i, v in enumerate(vals)]


def test_trend():
    assert trend(pts([36.5, 36.6]), d0)["label"] == "zu wenig Daten"
    up = trend(pts([36.4, 36.5, 36.6, 36.7]), d0 + timedelta(days=4))
    assert up["label"] == "steigend" and abs(up["prediction"] - 36.8) < 0.01
    assert trend(pts([36.7, 36.6, 36.5]), d0)["label"] == "fallend"
    assert trend(pts([36.5, 36.5, 36.5]), d0)["label"] == "stabil"
    # Lücken zählen: Tage 0, 2, 4 mit +0.1 je 2 Tage = 0.05/Tag
    gap = [(d0, 36.5), (d0 + timedelta(days=2), 36.6), (d0 + timedelta(days=4), 36.7)]
    assert abs(trend(gap, d0)["slope"] - 0.05) < 1e-6
    # Werte älter als 10 Tage vor dem Zieltag zählen nicht
    assert trend(pts([36.4, 36.5, 36.6]), d0 + timedelta(days=20))["label"] == "zu wenig Daten"


if __name__ == "__main__":
    test_trend()
    print("ok")
