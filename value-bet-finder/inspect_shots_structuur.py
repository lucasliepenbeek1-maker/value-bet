import requests
import os
from datetime import datetime, timedelta, timezone

API_KEY = os.environ.get("ODDSPAPI_KEY")

SHOTS_MARKET_IDS = {
    "102606", "102608", "102610", "102612", "102614", "102616", "102618", "102620", "102622",
    "102624", "102626", "102628", "102630", "102632", "102634", "102636",
    "10743", "10753",
}

# Alle wedstrijden ophalen voor World Cup + Ierland
r = requests.get(
    "https://api.oddspapi.io/v4/odds-by-tournaments",
    params={"apiKey": API_KEY, "bookmaker": "pinnacle", "tournamentIds": "16,192"},
)
fixtures = r.json()

now = datetime.now(timezone.utc)
soon = sorted(
    (fx for fx in fixtures if fx.get("hasOdds")),
    key=lambda fx: fx["startTime"],
)

with open("shots_structuur.txt", "w", encoding="utf-8") as f:
    f.write(f"Huidige tijd (UTC): {now.isoformat()}\n\n")
    f.write("Eerstvolgende wedstrijden:\n")
    for fx in soon[:5]:
        f.write(f"  {fx['fixtureId']} start om {fx['startTime']}\n")

    if not soon:
        f.write("Geen wedstrijden gevonden.\n")
    else:
        # Pak de eerstvolgende wedstrijd en check op shots-markten bij alle bookmakers
        target = soon[0]
        f.write(f"\nCheck shots-markten voor: {target['fixtureId']}\n\n")
        r2 = requests.get(
            "https://api.oddspapi.io/v4/odds",
            params={"apiKey": API_KEY, "fixtureId": target["fixtureId"]},
        )
        data = r2.json()
        bookmaker_odds = data.get("bookmakerOdds", {})
        gevonden = False
        for book_slug, book_data in bookmaker_odds.items():
            overlap = SHOTS_MARKET_IDS & set(book_data.get("markets", {}).keys())
            if overlap:
                gevonden = True
                f.write(f"--- {book_slug}: {sorted(overlap)} ---\n")
        if not gevonden:
            f.write("Nog steeds geen shots-markten gevonden, ook niet bij de eerstvolgende wedstrijd.\n")

print("Klaar, zie shots_structuur.txt")
