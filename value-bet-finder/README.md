# Value Bet Finder — voetbal (The Odds API)

Vergelijkt pre-match 1X2-odds van meerdere bookmakers met de gedevigede Pinnacle-odds als benchmark.

## Datadekking en beperkingen

- **API:** [The Odds API](https://the-odds-api.com/) v4.
- **Gratis plan:** 500 credits per maand (controleer actuele voorwaarden op de website).
- **Regio:** standaard `eu`.
- **Bookmakers:** de EU-feed documenteert onder meer Pinnacle, Betfair Exchange, Unibet NL, William Hill, Betsson, 1xBet, Bet Victor, Marathonbet, NordicBet, Matchbook en Coolbet. Welke daarvan daadwerkelijk odds voor een wedstrijd aanbieden, verschilt per event en sport.
- **Markt:** `h2h` (voetbal 1X2, inclusief gelijkspel). De tool gebruikt alleen wedstrijden waarvoor Pinnacle alle drie uitkomsten levert.
- **Niet inbegrepen:** Bet365 is niet opgenomen in de gepubliceerde EU-bookmakerlijst. `spreads` en `totals` zijn volgens de provider vooral beschikbaar voor Amerikaanse sporten/bookmakers; aanvullende markten zijn beperkt tot geselecteerde sporten en bookmakers. Spelers-/schotenmarkten zijn daarom geen onderdeel van deze gratis versie.

Bronnen: [EU bookmakerlijst](https://the-odds-api.com/sports-odds-data/bookmaker-apis.html), [marktoverzicht](https://the-odds-api.com/sports-odds-data/betting-markets.html), [API-documentatie](https://the-odds-api.com/liveapi/guides/v4/).

## Installatie

1. Maak een gratis API-key aan via [The Odds API](https://the-odds-api.com/).
2. Installeer de dependency:

```bash
pip install -r requirements.txt
```

3. Stel je API-key in als environment variable (niet in de code of Git zetten):

**Windows PowerShell**
```powershell
$env:ODDS_API_KEY="jouw_api_key"
python value_bet_finder.py
```

**Windows CMD**
```cmd
set ODDS_API_KEY=jouw_api_key
python value_bet_finder.py
```

**Linux/macOS**
```bash
export ODDS_API_KEY="jouw_api_key"
python value_bet_finder.py
```

## Configuratie

Alles kan via environment variables:

| Variabele | Standaard | Betekenis |
|---|---|---|
| `ODDS_API_KEY` | verplicht | Persoonlijke API-key |
| `ODDS_API_SPORTS` | `soccer_epl,soccer_netherlands_eredivisie` | Komma-gescheiden sport keys |
| `ODDS_API_REGIONS` | `eu` | Oddsregio |
| `COMPARE_BOOKMAKERS` | EU-bookmakers in script | Optionele allowlist van bookmaker keys |
| `DAYS_AHEAD` | `7` | Aantal dagen vooruit |
| `MIN_EDGE_PERCENT` | `3.0` | Minimale edge in procenten |
| `CACHE_TTL_HOURS` | `6` | Cacheduur |

De beschikbare sport keys kunnen met de gratis `/v4/sports`-endpoint worden opgehaald. Als een ingestelde competitie niet actief/beschikbaar is, meldt het script dit en toont het beschikbare voetbalkeys.

## Draaien

```bash
python value_bet_finder.py
```

Resultaten worden in de terminal getoond en, als er value bets zijn, naar `value_bets.csv` geschreven. De cache staat lokaal in `odds_cache/`. Responses tonen indien beschikbaar ook het resterende API-creditbudget.

## Credits besparen

- De sports-endpoint wordt 24 uur gecachet; oddsresponses 6 uur.
- De odds-endpoint wordt per competitie opgevraagd, niet per wedstrijd.
- Een cache-hit veroorzaakt geen nieuwe API-call.
- Laat de tool niet onnodig vaak draaien; met 500 credits per maand is dagelijks scannen een verstandige start.
- De precieze creditkosten hangen af van regio's, markten en het aantal bookmakers dat de provider voor de query retourneert. Controleer de usage headers en je dashboard.

## Hoe de edge wordt berekend

Pinnacle's drie 1X2-prijzen worden multiplicatief gedevigd tot fair probabilities. Voor elke uitkomst bij een vergelijkingsbookmaker:

`edge (%) = (bookmaker_odds × Pinnacle_fair_probability − 1) × 100`

De tool vergelijkt alleen identieke 1X2-uitkomsten en slaat geen weddenschap op als de Pinnacle-referentie onvolledig is.

## Beveiliging

- Zet `ODDS_API_KEY` uitsluitend in een environment variable.
- Commit nooit API-keys, account exports of lokale odds-caches.
- Als een key eerder in een publieke repository heeft gestaan, trek die in bij de provider en maak een nieuwe aan. Verwijderen uit de huidige bestanden wist de Git-geschiedenis niet.

## Disclaimer

Dit is een data-analysetool, geen garantie op winst. Een positieve edge is een theoretische prijsvergelijking, geen voorspelling van de uitkomst. Controleer odds, marktregels en inzetlimieten bij de bookmaker.
