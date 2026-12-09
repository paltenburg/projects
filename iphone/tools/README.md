# Marktplaats: iPhone-zoekroutine

Lees de centrale [technische kennisbank](../../docs/marktplaats/README.md) en [toegangsvoorwaarden](../../docs/marktplaats/access.md).

## Zoeklogica

- Vaste vraagprijs strikt onder €600, USB-C iPhones vanaf 15 inclusief Air, minstens 256 GB.
- Bij --full dynamische ontdekking van model- en opslag-ID's uit facetten. Per opslagwaarde zoeken met alle relevante model-ID's, zonder verplichte zoekterm.
- SORT_INDEX, 30 per pagina, unieke gewone advertenties vergelijken met totalResultCount. Indien nodig tweede PRICE-pass binnen het budget. Admarkt uit topBlock dedupliceren en onafhankelijk classificeren.
- Begrensde tekstaanvulling per generatie; geen garantie op volledigheid. 16e en 17e tellen mee; Duo/Fold pas na bevestiging dat ze voldoen aan de USB-C-scope.
- Ontbrekende exacte modellen en model/opslagconflicten blijven te controleren in het privérapport. Geen automatische publicatie van die records. Accu, conditie, verkopershistorie en bijkomende kosten niet automatisch bevestigd.
- OSRM-rijafstand indien bekend, anders hemelsbreed.

## Offline regressietests

```bash
python -m unittest discover -s iphone/tools -p 'test_*.py'
```

## Toegang

De dagelijkse workflow blijft bestaan maar live toegang staat standaard uit. Pas na gedocumenteerde toestemming voor geautomatiseerd opvragen kan MARKTPLAATS_AUTOMATION_AUTHORIZED worden ingesteld; voor openbare publicatie is apart MARKTPLAATS_PUBLICATION_AUTHORIZED vereist. MARKTPLAATS_REPORT_PASSWORD is het encryptiewachtwoord, geen toestemming. Een gewone codepush triggert geen live probe. Bij HTTP-fouten stoppen. Geen persoonsgegevens verzamelen.

Bij geautoriseerde toegang kan de workflow een versleuteld privérapport genereren. De JSON bevat query_diagnostics met verwachte en unieke aantallen en incomplete_queries. Het rapport bevat kandidaten, geen geverifieerde aanbiedingen.

De bestaande publieke inventaris is een historische momentopname zolang synchronisatie geblokkeerd is. Browserfilters en diagram blijven werken. Gebruik de native zoeklinks voor actuele advertenties.
