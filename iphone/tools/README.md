# Marktplaats: iPhone-zoekroutine

Lees de centrale [technische kennisbank](../../docs/marktplaats/README.md) en [toegangsvoorwaarden](../../docs/marktplaats/access.md).

## Zoeklogica

- Vaste vraagprijs strikt onder €600, USB-C iPhones vanaf 15 inclusief Air, minstens 256 GB.
- Bij --full dynamische ontdekking van model- en opslag-ID's uit facetten. Per opslagwaarde zoeken met alle relevante model-ID's, zonder verplichte zoekterm.
- SORT_INDEX, 30 per pagina, unieke gewone advertenties vergelijken met totalResultCount. Indien nodig tweede PRICE-pass binnen het budget. Admarkt uit topBlock dedupliceren en onafhankelijk classificeren.
- Tekstaanvulling per generatie volgt de paginering tot het einde, met dezelfde grens van 100 pagina's per zoekopdracht en een gedeeld budget van 150 zoekverzoeken per dagelijkse uitvoering. Geen aparte vijfpaginalimiet. Geen garantie op volledigheid. 16e en 17e tellen mee; Duo/Fold pas na bevestiging dat ze voldoen aan de USB-C-scope.
- Ontbrekende exacte modellen en model/opslagconflicten blijven te controleren in het privérapport. Geen automatische publicatie van die records. Accu, conditie, verkopershistorie en bijkomende kosten niet automatisch bevestigd.
- OSRM-rijafstand indien bekend, anders hemelsbreed.

## Offline regressietests

```bash
python -m unittest discover -s iphone/tools -p 'test_*.py'
```

## Toegang

De dagelijkse workflow is op verzoek van de projecteigenaar hervat (08:00 UTC). MARKTPLAATS_REPORT_PASSWORD blijft vereist voor het versleutelde rapport. Dit is geen toestemming van Marktplaats; zie de toepasselijke voorwaarden. Zoekbudget maximaal 150 verzoeken, met twee seconden tussen zoekverzoeken; afzonderlijke statuscontrole maximaal 250 advertenties. Bij HTTP-fouten of blokkades stoppen; geen omzeiling. Geen persoonsgegevens verzamelen. Losse live diagnostische tests blijven afgeschermd.

De workflow kan een versleuteld privérapport genereren. De JSON bevat query_diagnostics met verwachte en unieke aantallen, gebruikte verzoeken en oorzaken van incomplete_queries. Het rapport bevat kandidaten, geen geverifieerde aanbiedingen.

De publieke inventaris is een momentopname van de laatste geslaagde synchronisatie. Browserfilters en diagram blijven werken. Gebruik de native zoeklinks voor actuele advertenties.
