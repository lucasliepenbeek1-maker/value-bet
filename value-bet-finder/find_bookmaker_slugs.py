import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/bookmakers",
    params={"apiKey": API_KEY},
)
data = r.json()

zoektermen = ["bet365", "unibet", "william", "betfair", "pinnacle"]

with open("bookmakers_gefilterd.txt", "w", encoding="utf-8") as f:
    f.write(f"Totaal aantal bookmakers: {len(data)}\n\n")
    for b in data:
        naam = b.get("bookmakerName", "").lower()
        slug = b.get("slug", "").lower()
        if any(term in naam or term in slug for term in zoektermen):
            f.write(f"naam='{b.get('bookmakerName')}'  slug='{b.get('slug')}'\n")

print("Klaar, zie bookmakers_gefilterd.txt")
