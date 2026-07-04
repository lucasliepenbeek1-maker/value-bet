# Value Bet Finder — Voetbal

Vergelijkt bookmaker-odds tegen gedevigde Pinnacle-odds (sharp benchmark) om
value bets te vinden. Gebruikt lokale caching zodat je binnen de gratis
OddsPapi-tier (250 requests/maand) blijft.

## Setup

```bash
pip install -r requirements.txt
export ODDSPAPI_KEY="jouw_api_key"      # gratis account op oddspapi.io
```

## Configureren

Open `value_bet_finder.py` en pas bovenin aan:

- `TOURNAMENT_IDS` — welke competities je volgt (haal ID's op via `GET /v4/tournaments`)
- `COMPARE_BOOKMAKERS` — welke bookmakers je vergelijkt tegen Pinnacle
- `DAYS_AHEAD` — hoeveel dagen vooruit je scant (kleiner = minder requests)
- `MIN_EDGE_PERCENT` — drempel om iets als "value bet" te tonen
- `CACHE_TTL_HOURS` — hoe lang lokale data hergebruikt wordt voor je een nieuwe request doet

## Draaien

```bash
python value_bet_finder.py
```

Output verschijnt in de terminal én wordt weggeschreven naar `value_bets.csv`.

## Requestverbruik besparen

- De cache (`odds_cache/`) zorgt dat je binnen `CACHE_TTL_HOURS` nooit dubbel
  dezelfde data opvraagt.
- Eén scan kost: 1 request voor de fixture-lijst + 1 request per wedstrijd
  binnen je `DAYS_AHEAD`-venster.
- Draai het script bijvoorbeeld 1x per dag (bv. via cron) i.p.v. continu —
  dat past ruim binnen 250 requests/maand voor 1-2 competities.

## Openstaand (nice-to-have)

- Teamnamen worden nu nog als `Team {id}` getoond. Koppel de
  `GET /v4/participants` endpoint (1x cachen) om echte namen te tonen.
- Alleen de 1X2-markt (markt-ID 101) wordt nu gebruikt. Andere markten
  (Over/Under, Asian Handicap) kunnen op dezelfde manier toegevoegd worden.

## Disclaimer

Dit is een data-tool, geen garantie op winst. Een positieve edge is een
statistische verwachting op lange termijn met voldoende volume, geen
voorspelling per individuele bet.
