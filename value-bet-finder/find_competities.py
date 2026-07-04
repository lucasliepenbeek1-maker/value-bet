import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/tournaments",
    params={"apiKey": API_KEY, "sportId": 10},
)
data = r.json()

actief = [
    t for t in data
    if t.get("upcomingFixtures", 0) > 0 or t.get("liveFixtures", 0) > 0
]

with open("actieve_competities.txt", "w", encoding="utf-8") as f:
    for t in actief:
        f.write(
            f"{t['tournamentId']} - {t['tournamentName']} "
            f"({t.get('categoryName', '')}) "
            f"upcoming={t['upcomingFixtures']} live={t['liveFixtures']}\n"
        )

print(f"{len(actief)} actieve competities gevonden, weggeschreven naar actieve_competities.txt")
