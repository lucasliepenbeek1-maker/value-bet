import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

# Dit zijn een paar participantId's die we eerder zagen in de output
# (Team 4819, Team 4753, Team 4789, Team 4481)
test_ids = "4819,4753,4789,4481"

import time

pogingen = [
    ("participantIds + sportId", {"apiKey": API_KEY, "sportId": 10, "participantIds": test_ids}),
]

with open("participants_test.txt", "w", encoding="utf-8") as f:
    for naam, params in pogingen:
        r = requests.get("https://api.oddspapi.io/v4/participants", params=params)
        f.write(f"--- Poging: {naam} ---\n")
        f.write(f"Status: {r.status_code}\n")
        f.write(f"URL: {r.url}\n")
        f.write(str(r.json())[:1500])
        f.write("\n\n")
        time.sleep(3)

print("Klaar, zie participants_test.txt")
