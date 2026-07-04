import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/markets",
    params={"apiKey": API_KEY, "sportId": 10},
)
data = r.json()

with open("markets_hoofdmarkten.txt", "w", encoding="utf-8") as f:
    f.write(f"Status: {r.status_code}\n")
    if not isinstance(data, list):
        f.write(str(data)[:2000])
    else:
        f.write(f"Totaal aantal markten voor voetbal: {len(data)}\n\n")

        zoektermen = [
            "both teams to score", "btts",
            "over/under", "over under", "total",
            "asian handicap",
            "double chance",
            "full time result", "1x2",
        ]

        gevonden = [
            m for m in data
            if not m.get("playerProp")  # alleen team/wedstrijd-markten, geen player props
            and any(term in str(m.get("marketName", "")).lower() for term in zoektermen)
        ]
        gevonden.sort(key=lambda m: (m.get("marketName", ""), m.get("handicap", 0) or 0))

        for m in gevonden:
            f.write(
                f"id={m.get('marketId'):<8} "
                f"naam='{m.get('marketName')}' "
                f"handicap={m.get('handicap')}\n"
            )
        f.write(f"\nTotaal gevonden: {len(gevonden)}\n")

print("Klaar, zie markets_hoofdmarkten.txt")
