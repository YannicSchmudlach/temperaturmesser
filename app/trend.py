THRESHOLD = 0.03  # °C pro Tag


def trend(points, target):
    """points: [(date, float)] aufsteigend. Lineare Regression über die letzten <=7 Einträge."""
    pts = [p for p in points[-7:] if (target - p[0]).days <= 10]  # alte Werte sind nicht mehr aussagekräftig
    if len(pts) < 3:
        return {"label": "zu wenig Daten", "slope": None, "prediction": None}
    xs = [d.toordinal() for d, _ in pts]
    ys = [v for _, v in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    pred = my + slope * (target.toordinal() - mx)
    label = "steigend" if slope > THRESHOLD else "fallend" if slope < -THRESHOLD else "stabil"
    return {"label": label, "slope": round(slope, 4), "prediction": round(pred, 2)}
