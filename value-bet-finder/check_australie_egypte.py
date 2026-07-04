import requests
import os

API_KEY = os.environ.get("ODDSPAPI_KEY")

SHOTS_MARKET_IDS = {
    "102606", "102608", "102610", "102612", "102614", "102616", "102618", "102620", "102622",
    "102624", "102626", "102628", "102630", "102632", "102634", "102636",
    "10743", "10753",
}

with open("australie_egypte.txt", "w", encoding="utf-8") as f:
    # Stap 1: participant-namen tabel ophalen om de ID's van Australië en Egypte te vinden
    r1 = requests.get(
        "https://api.oddspapi.io/v4/participants",
        params={"apiKey": API_KEY, "sportId": 10},
    )
    namen = r1.json()

    australie_ids = [pid for pid, naam in namen.items() if "australia" in naam.lower()]
    egypte_ids = [pid for pid, naam in namen.items() if "egypt" in naam.lower()]
    f.write(f"Australië ID's gevonden: {australie_ids}\n")
    f.write(f"Egypte ID's gevonden: {egypte_ids}\n\n")

    # Stap 2: alle World Cup fixtures ophalen en zoeken naar de match
    r2 = requests.get(
        "https://api.oddspapi.io/v4/odds-by-tournaments",
        params={"apiKey": API_KEY, "bookmaker": "pinnacle", "tournamentIds": "16"},
    )
    fixtures = r2.json()

    match = None
    for fx in fixtures:
        p1, p2 = str(fx.get("participant1Id")), str(fx.get("participant2Id"))
        if (p1 in australie_ids and p2 in egypte_ids) or (p2 in australie_ids and p1 in egypte_ids):
            match = fx
            break

    if not match:
        f.write("Geen wedstrijd Australië - Egypte gevonden in de World Cup fixtures.\n")
        f.write(f"Totaal aantal WK-fixtures gecheckt: {len(fixtures)}\n")
    else:
        f.write(f"Wedstrijd gevonden: {match['fixtureId']}, start: {match['startTime']}\n\n")

        # Stap 3: alle bookmaker-odds ophalen en checken op shots-markten
        r3 = requests.get(
            "https://api.oddspapi.io/v4/odds",
            params={"apiKey": API_KEY, "fixtureId": match["fixtureId"]},
        )
        data = r3.json()
        bookmaker_odds = data.get("bookmakerOdds", {})
        f.write(f"Aantal bookmakers met odds voor deze wedstrijd: {len(bookmaker_odds)}\n\n")

        gevonden = False
        for book_slug, book_data in bookmaker_odds.items():
            overlap = SHOTS_MARKET_IDS & set(book_data.get("markets", {}).keys())
            if overlap:
                gevonden = True
                f.write(f"{book_slug}: shots-markten {sorted(overlap)}\n")

        if not gevonden:
            f.write("Geen shots-markten gevonden bij geen enkele bookmaker voor deze wedstrijd.\n")

print("Klaar, zie australie_egypte.txt")
