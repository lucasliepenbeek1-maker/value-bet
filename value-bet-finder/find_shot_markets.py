import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/markets",
    params={"apiKey": API_KEY, "sportId": 10},
)
data = r.json()

with open("markets_schoten.txt", "w", encoding="utf-8") as f:
    f.write(f"Status: {r.status_code}\n")
    f.write(f"Totaal aantal markten: {len(data) if isinstance(data, list) else 'onbekend (geen lijst)'}\n\n")

    if isinstance(data, list):
        zoektermen = ["shot", "shots"]
        gevonden = [
            m for m in data
            if any(term in str(m.get("marketName", "")).lower() for term in zoektermen)
        ]
        for m in gevonden:
            f.write(f"{m}\n")
        f.write(f"\n{len(gevonden)} markten gevonden met 'shot' in de naam.\n")
    else:
        f.write(str(data)[:2000])

print("Klaar, zie markets_schoten.txt")
