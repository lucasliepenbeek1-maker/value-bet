"""
Value Bet Finder - voetbal (The Odds API)
==========================================
Vergelijkt bookmakerprijzen met gedevigede Pinnacle 1X2-odds.

Gratis plan: 500 credits/maand. De standaardconfiguratie scant twee
competities en cachet zes uur. Alleen pre-match h2h/1X2 wordt gebruikt.

Configuratie via environment variables:
    ODDS_API_KEY       Verplicht: API key van https://the-odds-api.com/
    ODDS_API_SPORTS    Komma-gescheiden sport keys (default: soccer_epl,
                       soccer_netherlands_eredivisie)
    ODDS_API_REGIONS   Default: eu
    DAYS_AHEAD         Default: 7
    MIN_EDGE_PERCENT   Default: 3.0
    CACHE_TTL_HOURS    Default: 6
"""

import csv
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

# ─── CONFIG ──────────────────────────────────────────────────────────────

API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
BASE_URL = "https://api.the-odds-api.com/v4"

SPORT_KEYS = [
    value.strip()
    for value in os.environ.get(
        "ODDS_API_SPORTS",
        "soccer_epl,soccer_netherlands_eredivisie",
    ).split(",")
    if value.strip()
]
REGIONS = os.environ.get("ODDS_API_REGIONS", "eu").strip()
DAYS_AHEAD = int(os.environ.get("DAYS_AHEAD", "7"))
MIN_EDGE_PERCENT = float(os.environ.get("MIN_EDGE_PERCENT", "3.0"))
CACHE_DIR = Path(os.environ.get("ODDS_CACHE_DIR", "odds_cache"))
CACHE_TTL_HOURS = float(os.environ.get("CACHE_TTL_HOURS", "6"))

# Sleutels zoals gedocumenteerd voor de EU-regio. Alleen bookmakers die
# daadwerkelijk in een API-response voorkomen, worden meegenomen.
COMPARE_BOOKMAKERS = {
    key.strip()
    for key in os.environ.get(
        "COMPARE_BOOKMAKERS",
        "unibet_nl,williamhill,betfair_ex_eu,pinnacle,betsson,"
        "onexbet,marathonbet,nordicbet,matchbook,coolbet,sport888",
    ).split(",")
    if key.strip()
}

MARKET_KEY = "h2h"
MARKET_NAME = "1X2"
OUTPUT_CSV = "value_bets.csv"
SESSION = requests.Session()


# ─── CACHE / HTTP ────────────────────────────────────────────────────────

def _cache_path(endpoint: str, params: dict) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # De API key wordt bewust nooit in de cachebestandsnaam opgeslagen.
    key = endpoint + "_" + "_".join(
        f"{k}={v}" for k, v in sorted(params.items()) if k != "apiKey"
    )
    safe_key = re.sub(r"[^a-zA-Z0-9_.-]", "_", key)[:180]
    return CACHE_DIR / f"{safe_key}.json"


def cached_get(endpoint: str, params: dict, *, cache_ttl_hours=None):
    """GET met lokale cache; credentials komen uitsluitend uit ODDS_API_KEY."""
    ttl = CACHE_TTL_HOURS if cache_ttl_hours is None else cache_ttl_hours
    path = _cache_path(endpoint, params)

    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            fetched_at = datetime.fromisoformat(cached["_fetched_at"])
            if datetime.now(timezone.utc) - fetched_at < timedelta(hours=ttl):
                print(f"  [cache] {endpoint}")
                return cached["data"], cached.get("headers", {})
        except (ValueError, KeyError, OSError, json.JSONDecodeError):
            # Beschadigde/oude cache: opnieuw ophalen.
            pass

    request_params = {**params, "apiKey": API_KEY}
    url = f"{BASE_URL}{endpoint}"
    print(f"  [API]   {endpoint}")
    response = SESSION.get(url, params=request_params, timeout=20)
    if response.status_code == 401:
        raise RuntimeError("The Odds API heeft de API key geweigerd. Controleer ODDS_API_KEY.")
    if response.status_code == 429:
        raise RuntimeError(
            "The Odds API rate/credit limit is bereikt. Controleer je maandelijkse credits."
        )
    response.raise_for_status()
    data = response.json()
    headers = {
        name: response.headers.get(name)
        for name in ("x-requests-remaining", "x-requests-used", "x-requests-last")
        if response.headers.get(name) is not None
    }

    path.write_text(
        json.dumps({
            "_fetched_at": datetime.now(timezone.utc).isoformat(),
            "data": data,
            "headers": headers,
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    time.sleep(0.25)
    return data, headers


# ─── SPORTS / FIXTURES ───────────────────────────────────────────────────

def get_available_sports() -> list:
    """De sports-endpoint kost volgens The Odds API geen usage credits."""
    data, _ = cached_get("/sports/", {"all": "false"}, cache_ttl_hours=24)
    return data if isinstance(data, list) else []


def validate_sport_keys(sports: list) -> list:
    available = {sport.get("key") for sport in sports}
    valid = [key for key in SPORT_KEYS if key in available]
    invalid = [key for key in SPORT_KEYS if key not in available]
    if invalid:
        print(f"  [waarschuwing] Onbekende/inactieve sport keys: {', '.join(invalid)}")
    if not valid:
        soccer_keys = sorted(
            sport.get("key", "")
            for sport in sports
            if str(sport.get("key", "")).startswith("soccer_")
        )
        raise RuntimeError(
            "Geen ingestelde voetbalcompetitie beschikbaar. "
            "Bekijk de beschikbare keys via /sports en stel ODDS_API_SPORTS in. "
            f"Beschikbare soccer keys: {', '.join(soccer_keys[:40])}"
        )
    return valid


def get_upcoming_fixtures(sport_key: str) -> tuple[list, dict]:
    """Haalt alle beschikbare pre-match 1X2-odds voor één competitie op."""
    params = {
        "regions": REGIONS,
        "markets": MARKET_KEY,
        "oddsFormat": "decimal",
        "dateFormat": "iso",
    }
    data, headers = cached_get(f"/sports/{sport_key}/odds/", params)
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=DAYS_AHEAD)

    fixtures = []
    for event in data if isinstance(data, list) else []:
        try:
            kickoff = datetime.fromisoformat(
                event["commence_time"].replace("Z", "+00:00")
            )
        except (KeyError, ValueError, TypeError):
            continue
        # De API kan live events teruggeven; deze finder is bewust pre-match.
        if now < kickoff <= cutoff:
            event["_sport_key"] = sport_key
            fixtures.append(event)
    return fixtures, headers


# ─── ODDS NORMALISEREN / DEVIGGEN ────────────────────────────────────────

def _outcome_id(name: str, home: str, away: str):
    normalized = str(name).strip().casefold()
    if normalized == home.strip().casefold():
        return "home"
    if normalized == away.strip().casefold():
        return "away"
    if normalized in {"draw", "tie", "x", "gelijkspel"}:
        return "draw"
    return None


def extract_market_prices(bookmaker: dict, home: str, away: str) -> dict:
    """Geeft 1X2-prijzen terug met vaste outcome IDs: home, draw, away."""
    result = {}
    for market in bookmaker.get("markets", []):
        if market.get("key") != MARKET_KEY:
            continue
        for outcome in market.get("outcomes", []):
            oid = _outcome_id(outcome.get("name", ""), home, away)
            price = outcome.get("price")
            if oid and isinstance(price, (int, float)) and price > 1:
                result[oid] = float(price)
    return result


def devig_multiplicative(prices: dict) -> dict:
    """Verwijdert de marge door implied probabilities naar 100% te normaliseren."""
    implied = {oid: 1.0 / price for oid, price in prices.items() if price and price > 1}
    total = sum(implied.values())
    if total <= 0:
        return {}
    return {oid: probability / total for oid, probability in implied.items()}


def bookmaker_title(bookmaker: dict) -> str:
    return bookmaker.get("title") or bookmaker.get("key") or "Onbekend"


# ─── VALUE BETS ──────────────────────────────────────────────────────────

def find_value_bets(event: dict) -> list:
    home = event.get("home_team", "Thuis")
    away = event.get("away_team", "Uit")
    bookmakers = {
        bookmaker.get("key"): bookmaker
        for bookmaker in event.get("bookmakers", [])
        if bookmaker.get("key")
    }

    pinnacle = bookmakers.get("pinnacle")
    if not pinnacle:
        return []

    pinnacle_prices = extract_market_prices(pinnacle, home, away)
    if len(pinnacle_prices) != 3:
        # Geen volledige 1X2-markt: geen betrouwbare devigged referentie.
        return []
    fair_probs = devig_multiplicative(pinnacle_prices)
    if len(fair_probs) != 3:
        return []

    kickoff = event.get("commence_time", "")
    sport_key = event.get("_sport_key", event.get("sport_key", ""))
    value_bets = []

    for book_key, book in bookmakers.items():
        if book_key == "pinnacle":
            continue
        if COMPARE_BOOKMAKERS and book_key not in COMPARE_BOOKMAKERS:
            continue

        book_prices = extract_market_prices(book, home, away)
        for oid, book_price in book_prices.items():
            fair_prob = fair_probs.get(oid)
            if fair_prob is None:
                continue
            edge_percent = (book_price * fair_prob - 1.0) * 100.0
            if edge_percent >= MIN_EDGE_PERCENT:
                label = {"home": home, "draw": "Gelijk", "away": away}[oid]
                value_bets.append({
                    "wedstrijd": f"{home} - {away}",
                    "competitie": sport_key,
                    "kickoff": kickoff,
                    "markt": MARKET_NAME,
                    "bookmaker": bookmaker_title(book),
                    "bookmaker_key": book_key,
                    "uitkomst": label,
                    "odds": round(book_price, 3),
                    "pinnacle_fair_kans_pct": round(fair_prob * 100, 2),
                    "edge_pct": round(edge_percent, 2),
                })
    return value_bets


# ─── MAIN ────────────────────────────────────────────────────────────────

def main():
    if not API_KEY:
        raise SystemExit(
            "API key ontbreekt. Stel eerst ODDS_API_KEY in (zie README.md / .env.example)."
        )
    if not SPORT_KEYS:
        raise SystemExit("Geen sport keys ingesteld in ODDS_API_SPORTS.")

    print(f"Scan gestart: {datetime.now(timezone.utc).isoformat()}")
    print(f"Competities: {', '.join(SPORT_KEYS)}")
    print(f"Regio: {REGIONS} | Markt: 1X2 | Venster: {DAYS_AHEAD} dagen")
    print(f"Min. edge: {MIN_EDGE_PERCENT}% | Cache: {CACHE_TTL_HOURS} uur\n")

    sports = get_available_sports()
    valid_sport_keys = validate_sport_keys(sports)
    all_value_bets = []
    total_fixtures = 0

    for sport_key in valid_sport_keys:
        print(f"\n[{sport_key}]")
        fixtures, headers = get_upcoming_fixtures(sport_key)
        total_fixtures += len(fixtures)
        print(f"  {len(fixtures)} pre-match wedstrijden binnen het venster.")
        if headers.get("x-requests-remaining") is not None:
            print(
                "  API credits: "
                f"{headers.get('x-requests-remaining')} resterend "
                f"(laatste request: {headers.get('x-requests-last', '?')})."
            )
        for event in fixtures:
            all_value_bets.extend(find_value_bets(event))

    all_value_bets.sort(key=lambda bet: bet["edge_pct"], reverse=True)

    print("\n" + "=" * 84)
    print(f"SCAN KLAAR — {total_fixtures} wedstrijden — {len(all_value_bets)} value bets")
    print("=" * 84)
    if not all_value_bets:
        print("Geen value bets boven de ingestelde edge-drempel gevonden.")
    for bet in all_value_bets:
        print(
            f"{bet['wedstrijd']:<34} {bet['uitkomst']:<18} "
            f"@{bet['bookmaker']:<22} odds={bet['odds']:<7} "
            f"fair={bet['pinnacle_fair_kans_pct']}% edge={bet['edge_pct']}%"
        )

    if all_value_bets:
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=all_value_bets[0].keys())
            writer.writeheader()
            writer.writerows(all_value_bets)
        print(f"\n{len(all_value_bets)} value bets opgeslagen in {OUTPUT_CSV}")

    print(
        "\nLet op: een edge is een theoretische prijsvergelijking, geen garantie op winst. "
        "Controleer altijd of de odds nog beschikbaar zijn en vergelijk dezelfde markt."
    )


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        raise SystemExit(f"API/netwerkfout: {str(exc).replace(API_KEY, '[REDACTED]')}") from exc
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
