import os
import sys
from datetime import date, timedelta

import requests

BASE = os.environ.get("BASE_URL", "http://localhost:8000")
API = BASE + "/api/temperatures"
first = requests.get(API).json()
if first["data"]:
    sys.exit("Abbruch: Es sind bereits Daten vorhanden. Der Smoke-Test läuft nur auf einer leeren Installation.")
today = date.fromisoformat(first["today"])
days = [(today - timedelta(days=i)).isoformat() for i in (3, 2, 1, 0)]

assert requests.get(BASE + "/health").text == "ok"
assert requests.get(BASE + "/").status_code == 200

for d, v in zip(days, ["36,40", 36.5, 36.6, 36.7]):  # Komma wird akzeptiert
    r = requests.post(API, json={"day": d, "celsius": v, "period_start": d == days[0]})
    assert r.status_code == 200, r.text

r = requests.post(API, json={"day": days[1], "celsius": 36.5, "mucus": "o", "bleeding": "light", "sex": True})
assert r.status_code == 200 and r.json()["mucus"] == "o", r.text
r = requests.post(API, json={"day": days[-1], "celsius": 36.9})  # Upsert
assert r.status_code == 200

for bad in [
    {"day": days[0]},  # ganz ohne Angaben
    {"day": days[0], "celsius": "", "mucus": "", "bleeding": "", "sex": False},
    {"day": days[0], "celsius": 50},
    {"day": days[0], "celsius": "abc"},
    {"day": days[0], "celsius": 36.5, "period_start": "yes"},
    {"day": days[0], "celsius": 36.5, "mucus": "x"},
    {"day": days[0], "celsius": 36.5, "bleeding": "x"},
    {"day": days[0], "celsius": 36.5, "sex": "yes"},
    {"day": "kaputt", "celsius": 36.5},
    {"day": (today + timedelta(days=2)).isoformat(), "celsius": 36.5},
]:
    r = requests.post(API, json=bad)
    assert r.status_code == 400 and r.json()["error"], bad

j = requests.get(API).json()
assert [d["day"] for d in j["data"]] == days
assert j["data"][-1]["celsius"] == 36.9
assert j["stats"]["max"] == 36.9 and j["stats"]["min"] == 36.4
assert [d["period_start"] for d in j["data"]] == [True, False, False, False]
assert (j["data"][1]["mucus"], j["data"][1]["bleeding"], j["data"][1]["sex"]) == ("o", "light", True)
assert j["data"][0]["mucus"] is None and j["data"][0]["sex"] is False
assert j["cycle"]["cycle_day"] == 4 and j["cycle"]["status"] == "zu wenig Daten"
assert j["next_period"] is None and j["cycle"]["high_days"] == []
assert j["trend"]["label"] == "steigend" and j["trend"]["prediction"] is not None

r = requests.post(API, json={"day": days[-1], "celsius": "", "mucus": "t", "sex": True})  # Messung vergessen
assert r.status_code == 200 and r.json()["celsius"] is None, r.text
j = requests.get(API).json()
assert j["data"][-1]["celsius"] is None and j["data"][-1]["mucus"] == "t"
assert j["stats"]["max"] == 36.6

assert requests.delete(f"{API}/{days[0]}").status_code == 204
j = requests.get(API).json()
assert len(j["data"]) == 3 and j["cycle"]["cycle_day"] is None

for d in days[1:]:  # aufräumen
    requests.delete(f"{API}/{d}")
j = requests.get(API).json()
assert j["data"] == [] and j["stats"] is None and j["trend"]["label"] == "zu wenig Daten"
print("Smoke-Test OK")
sys.exit(0)
