import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/markets",
    params={"apiKey": API_KEY, "sportId": 10},
)
data = r.json()

with open("markets_schoten_detail.txt", "w", encoding="utf-8") as f:
    if isinstance(data, list):
        # Alleen voetbal (sportId 10) + player props met "Shots" in de naam,
        # exclusief varianten met "(incl. overtime)" duplicaten - we laten
        # alles zien zodat je zelf kunt kiezen.
        gevonden = [
            m for m in data
            if m.get("sportId") == 10
            and m.get("playerProp") is True
            and "shot" in str(m.get("marketName", "")).lower()
        ]
        gevonden.sort(key=lambda m: (m.get("marketName", ""), m.get("handicap", 0)))
        for m in gevonden:
            f.write(
                f"id={m.get('marketId'):<8} "
                f"naam='{m.get('marketName')}' "
                f"handicap={m.get('handicap')}\n"
            )
        f.write(f"\nTotaal: {len(gevonden)} markten\n")
    else:
        f.write(str(data)[:2000])

print("Klaar, zie markets_schoten_detail.txt")
