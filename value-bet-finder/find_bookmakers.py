import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

r = requests.get(
    "https://api.oddspapi.io/v4/bookmakers",
    params={"apiKey": API_KEY},
)
data = r.json()

with open("bookmakers.txt", "w", encoding="utf-8") as f:
    f.write(f"Status code: {r.status_code}\n\n")
    f.write(str(data)[:4000])

print("Weggeschreven naar bookmakers.txt")
