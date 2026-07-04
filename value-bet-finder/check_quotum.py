import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/account",
    params={"apiKey": API_KEY},
)

with open("account_status.txt", "w", encoding="utf-8") as f:
    f.write(f"Status: {r.status_code}\n\n")
    f.write(str(r.json())[:2000])

print("Klaar, zie account_status.txt")
