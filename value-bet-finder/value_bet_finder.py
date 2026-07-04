"""
Value Bet Finder - Voetbal
===========================
Vergelijkt bookmaker-odds tegen gedevigde Pinnacle-odds (sharp benchmark)
om value bets te vinden. Gebruikt lokale caching om zo min mogelijk
OddsPapi-requests te verbruiken (belangrijk op de gratis tier: 250/maand).

Setup:
    pip install requests
    Zet je API key als environment variable:
        export ODDSPAPI_KEY="jouw_key_hier"
    of vul 'm hieronder direct in bij API_KEY.

Gebruik:
    python value_bet_finder.py
"""

import csv
import json
import os
import time
from datetime import datetime, timedelta, timezone

import requests

# ─── CONFIG ──────────────────────────────────────────────────────────────

API_KEY = os.environ.get("ODDSPAPI_KEY", "PLAK_HIER_JE_API_KEY")
BASE_URL = "https://api.oddspapi.io/v4"

# Welke competities volgen (tournamentId's).
# Haal de actuele lijst met ID's op via GET /v4/tournaments in je account,
# hieronder staan alvast de twee uit de docs-voorbeelden.
TOURNAMENT_IDS = {
    16: "World Cup",
    192: "Premier Division Ireland",
}

# Bookmakers om te vergelijken tegen de Pinnacle-benchmark
COMPARE_BOOKMAKERS = ["bet365", "unibet", "williamhill", "betfair-spb"]

# Alleen wedstrijden binnen dit aantal dagen scannen (spaart requests)
DAYS_AHEAD = 7

# Minimale edge (%) om als "value bet" te tellen
MIN_EDGE_PERCENT = 3.0

# Cache-instellingen: hergebruik data binnen dit venster i.p.v. opnieuw op te vragen
CACHE_DIR = "odds_cache"
CACHE_TTL_HOURS = 6

MARKET_1X2 = "101"
OUTCOME_LABELS = {"101": "Thuis", "102": "Gelijk", "103": "Uit"}

# Marktfamilies die we meenemen naast 1X2. Kost geen extra requests: /odds
# geeft toch alle markten terug, we filteren alleen welke we gebruiken.
MARKET_IDS = {
    "101": "1X2",
    "104": "Both Teams To Score",
    "106": "Over/Under 0.5 goals",
    "108": "Over/Under 1.5 goals",
    "1010": "Over/Under 2.5 goals",
    "1012": "Over/Under 3.5 goals",
    "1064": "Asian Handicap -1",
    "1068": "Asian Handicap -0.5",
    "1072": "Asian Handicap 0",
    "1076": "Asian Handicap +0.5",
    "1080": "Asian Handicap +1",
    "101902": "Double Chance",
}


# ─── CACHE HELPERS ───────────────────────────────────────────────────────

def _cache_path(key: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    safe_key = "".join(c if c.isalnum() else "_" for c in key)[:180]
    return os.path.join(CACHE_DIR, f"{safe_key}.json")


def cached_get(endpoint: str, params: dict) -> dict:
    """GET met lokale cache. Voorkomt onnodige requests binnen CACHE_TTL_HOURS."""
    key = endpoint + "_" + "_".join(f"{k}={v}" for k, v in sorted(params.items()))
    path = _cache_path(key)

    if os.path.exists(path):
        with open(path, "r") as f:
            cached = json.load(f)
        fetched_at = datetime.fromisoformat(cached["_fetched_at"])
        if datetime.now(timezone.utc) - fetched_at < timedelta(hours=CACHE_TTL_HOURS):
            print(f"  [cache] {endpoint} {params.get('fixtureId', params.get('tournamentIds', ''))}")
            return cached["data"]

    print(f"  [API]   {endpoint} {params.get('fixtureId', params.get('tournamentIds', ''))}")
    call_params = {**params, "apiKey": API_KEY}
    resp = requests.get(f"{BASE_URL}{endpoint}", params=call_params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    with open(path, "w") as f:
        json.dump({"_fetched_at": datetime.now(timezone.utc).isoformat(), "data": data}, f)

    time.sleep(0.5)  # vriendelijk zijn voor rate limits
    return data


# ─── DEVIGGING ───────────────────────────────────────────────────────────

def devig_multiplicative(prices: dict) -> dict:
    """
    Verwijdert de bookmaker-marge (overround) uit odds via de multiplicatieve
    methode: deel elke implied probability door de som van alle implied probs.

    prices: {"101": 2.10, "102": 3.40, "103": 3.60}
    returns: {"101": fair_prob, ...}  (sommeert tot 1.0)
    """
    implied = {oid: 1 / price for oid, price in prices.items() if price}
    total = sum(implied.values())
    if total == 0:
        return {}
    return {oid: p / total for oid, p in implied.items()}


# ─── DATA OPHALEN ────────────────────────────────────────────────────────

def get_upcoming_fixtures() -> list:
    """Eén request per scan: haalt fixtures + Pinnacle-odds op voor gevolgde competities."""
    params = {
        "bookmaker": "pinnacle",
        "tournamentIds": ",".join(str(t) for t in TOURNAMENT_IDS),
    }
    data = cached_get("/odds-by-tournaments", params)

    cutoff = datetime.now(timezone.utc) + timedelta(days=DAYS_AHEAD)
    fixtures = []
    for fx in data:
        if not fx.get("hasOdds"):
            continue
        start = datetime.fromisoformat(fx["startTime"].replace("Z", "+00:00"))
        if start <= cutoff:
            fixtures.append(fx)
    return fixtures


def get_participant_names() -> dict:
    """
    Eén request per scan (hergebruikt via cache): haalt de volledige naam-tabel
    op voor voetbal (sportId=10) en levert {participantId_str: naam}.
    """
    data = cached_get("/participants", {"sportId": 10})
    return data if isinstance(data, dict) else {}


def get_all_bookmaker_odds(fixture_id: str) -> dict:
    """Eén request per fixture: haalt Pinnacle + vergelijkingsbookmakers in één keer op."""
    params = {
        "fixtureId": fixture_id,
        "bookmakers": "pinnacle," + ",".join(COMPARE_BOOKMAKERS),
    }
    return cached_get("/odds", params)


# ─── VALUE BEPALEN ───────────────────────────────────────────────────────

def extract_market_prices(bookmaker_data: dict, market_id: str):
    """
    Haalt uit een markt zowel de prijzen als leesbare labels op.
    We matchen odds tussen bookmakers op de outcome-ID (oid), want die is
    consistent binnen OddsPapi's eigen taxonomie. bookmakerOutcomeId kan per
    bookmaker anders zijn en gebruiken we alleen voor weergave.

    Returns: (prices: {oid: price}, labels: {oid: leesbare naam})
    """
    market = bookmaker_data.get("markets", {}).get(market_id, {})
    prices, labels = {}, {}
    for oid, outcome in market.get("outcomes", {}).items():
        player0 = outcome.get("players", {}).get("0", {})
        price = player0.get("price")
        if price:
            prices[oid] = price
            labels[oid] = player0.get("bookmakerOutcomeId", oid)
    return prices, labels


def find_value_bets(fixture_id: str, home: str, away: str, kickoff: str) -> list:
    odds_data = get_all_bookmaker_odds(fixture_id)
    bookmaker_odds = odds_data.get("bookmakerOdds", {})

    pinnacle = bookmaker_odds.get("pinnacle")
    if not pinnacle:
        return []  # geen sharp-referentie beschikbaar voor deze wedstrijd

    value_bets = []
    for market_id, market_naam in MARKET_IDS.items():
        pinnacle_prices, pinnacle_labels = extract_market_prices(pinnacle, market_id)
        if len(pinnacle_prices) < 2:
            continue  # Pinnacle biedt deze markt niet voor deze wedstrijd

        fair_probs = devig_multiplicative(pinnacle_prices)

        for book_name in COMPARE_BOOKMAKERS:
            book = bookmaker_odds.get(book_name)
            if not book:
                continue
            book_prices, _ = extract_market_prices(book, market_id)
            for oid, book_price in book_prices.items():
                fair_prob = fair_probs.get(oid)
                if not fair_prob:
                    continue
                edge_percent = (book_price * fair_prob - 1) * 100
                if edge_percent >= MIN_EDGE_PERCENT:
                    value_bets.append({
                        "wedstrijd": f"{home} - {away}",
                        "kickoff": kickoff,
                        "markt": market_naam,
                        "bookmaker": book_name,
                        "uitkomst": pinnacle_labels.get(oid, oid),
                        "odds": book_price,
                        "fair_kans_pct": round(fair_prob * 100, 1),
                        "edge_pct": round(edge_percent, 2),
                    })
    return value_bets


# ─── MAIN ────────────────────────────────────────────────────────────────

def main():
    if API_KEY in (None, "", "PLAK_HIER_JE_API_KEY"):
        print("Zet eerst je OddsPapi API key: export ODDSPAPI_KEY=... (of vul in bovenin dit script)")
        return

    print(f"Scan gestart: {datetime.now(timezone.utc).isoformat()}")
    print(f"Competities: {', '.join(TOURNAMENT_IDS.values())}")
    print(f"Venster: komende {DAYS_AHEAD} dagen | Min. edge: {MIN_EDGE_PERCENT}%\n")

    fixtures = get_upcoming_fixtures()
    print(f"\n{len(fixtures)} wedstrijden gevonden binnen het venster.\n")

    namen = get_participant_names()

    all_value_bets = []
    for fx in fixtures:
        p1 = str(fx.get("participant1Id"))
        p2 = str(fx.get("participant2Id"))
        home = namen.get(p1, f"Team {p1}")
        away = namen.get(p2, f"Team {p2}")
        bets = find_value_bets(fx["fixtureId"], home, away, fx["startTime"])
        all_value_bets.extend(bets)

    all_value_bets.sort(key=lambda b: b["edge_pct"], reverse=True)

    print("\n" + "=" * 72)
    print("VALUE BETS GEVONDEN")
    print("=" * 72)
    if not all_value_bets:
        print("Geen value bets boven de drempel gevonden in dit venster.")
    for b in all_value_bets:
        print(
            f"{b['wedstrijd']:<28} {b['markt']:<22} {b['uitkomst']:<7} "
            f"@{b['bookmaker']:<11} odds={b['odds']:<6} "
            f"fair={b['fair_kans_pct']}% edge={b['edge_pct']}%"
        )

    if all_value_bets:
        with open("value_bets.csv", "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=all_value_bets[0].keys())
            writer.writeheader()
            writer.writerows(all_value_bets)
        print(f"\n{len(all_value_bets)} value bets weggeschreven naar value_bets.csv")

        beste = all_value_bets[0]  # al gesorteerd op edge_pct, hoogste eerst
        print("\n" + "=" * 72)
        print("AANBEVOLEN WEDDENSCHAP (hoogste edge)")
        print("=" * 72)
        print(f"Wedstrijd:    {beste['wedstrijd']} ({beste['kickoff']})")
        print(f"Markt:        {beste['markt']}")
        print(f"Uitkomst:     {beste['uitkomst']}")
        print(f"Bookmaker:    {beste['bookmaker']} @ {beste['odds']}")
        print(f"Fair kans:    {beste['fair_kans_pct']}% (gedevigde Pinnacle-schatting)")
        print(f"Edge:         {beste['edge_pct']}%")
        print(
            f"\nOnderbouwing: Pinnacle (sharp benchmark, kleinste marge) schat de kans "
            f"op '{beste['uitkomst']}' op {beste['fair_kans_pct']}%. {beste['bookmaker']} "
            f"biedt hiervoor odds van {beste['odds']}, wat overeenkomt met een impliciete "
            f"kans van {round(100 / beste['odds'], 1)}%. Het verschil tussen wat de markt "
            f"(Pinnacle) inschat en wat deze bookmaker uitbetaalt, is de edge van "
            f"{beste['edge_pct']}%."
        )
        if beste["edge_pct"] > 8:
            print(
                "\nLET OP: dit is een ongebruikelijk hoge edge. Dat is vaker een teken van "
                "een prijsfout, verouderde odds, of een lage-liquiditeitsmarkt dan een "
                "echte kans. Controleer de odds handmatig bij de bookmaker voor je iets "
                "overweegt."
            )

    print(
        "\nLet op: een positieve edge is een statistische verwachting, geen "
        "garantie per bet. Alleen op lange termijn en met voldoende volume "
        "vertaalt een structurele edge zich naar winst, en zelfs dan blijft "
        "er variantie."
    )


if __name__ == "__main__":
    main()
