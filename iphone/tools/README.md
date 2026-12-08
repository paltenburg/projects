# Marktplaats: persoonlijke iPhone-zoekroutine

De zoekroutine gebruikt het interne, ongedocumenteerde Marktplaats-zoekendpoint. Beschikbaarheid kan wijzigen; de zoekresultaten zijn kandidaten, geen bevestigde aanbiedingen. Gebruik alleen binnen de toepasselijke voorwaarden: https://help.marktplaats.nl/s/article/gebruiksvoorwaarden

## Dagelijkse synchronisatie via GitHub

1. Open https://github.com/paltenburg/projects/settings/secrets/actions/new
2. Maak de repository secret `MARKTPLAATS_REPORT_PASSWORD` aan met een sterk willekeurig wachtwoord (minimaal 16 tekens). Bewaar dit zelf; deel het niet in chat.
3. De workflow https://github.com/paltenburg/projects/actions/workflows/marktplaats-daily.yml draait dagelijks om 08:00 UTC (09:00 CET, 10:00 CEST). Zoekresultaten worden zonder vaste resultatencap verwerkt in iphone/index.html, bestaande links worden gecontroleerd en bij wijzigingen wordt een nieuwe Pages-build aangevraagd. Het privérapport blijft als aanvullende uitvoer beschikbaar.
4. Download het artifact `marktplaats-private-report` uit een geslaagde run, pak de buitenste ZIP uit en open `marktplaats-report.7z` met 7-Zip en het wachtwoord. Open `overzicht.html` in je browser. De JSON bevat dezelfde kandidaten.

Het openbare artifact bevat alleen een versleuteld archief; gebruik een sterk uniek wachtwoord. De versleutelde prijshistorie wordt best-effort via Actions-cache bewaard, zonder vaste resultatencap. Cacheverwijdering of een gewijzigd wachtwoord kan historie verliezen of een run laten mislukken. Het privérapport bevat alle gevonden kandidaten; het bevat geen verkopersnamen, contactgegevens of advertentiefoto's. De openbare index beperkt nieuwe records tot zakelijke basiskenmerken en directe links.

## Lokaal draaien

Vanuit de repository met Python 3:

```powershell
python iphone/tools/marktplaats_search.py --pages 25 --broad-pages 5 --max-requests 100 --full --history "$env:LOCALAPPDATA/MarktplaatsSearch/history.json" --output "$env:LOCALAPPDATA/MarktplaatsSearch/candidates.json" --report "$env:LOCALAPPDATA/MarktplaatsSearch/overzicht.html"
```

Open het lokale HTML-bestand. De zoekroutine vergelijkt ook met de bestaande iPhone-pagina. Nieuwe kandidaten en prijsdalingen staan bovenaan. Zonder uitvoeropties worden alleen geaggregeerde aantallen gelogd.

## Grenzen

- Vaste vraagprijs strikt lager dan €600, opslag minimaal 256 GB, USB-C-generaties vanaf iPhone 15. Bijkomende kosten niet bevestigd.
- Specifieke opslagqueries plus begrensde brede fallback. Paginering, zoekindex, sortering en maximaal 100 requests per uitvoering beperken volledigheid.
- Rijafstanden worden waar mogelijk geschat met OSRM op basis van afgeronde plaatscoördinaten en vergeleken met de route Roodhuis–Utrecht. Onbekende afstand wordt expliciet vermeld. Geen automatische bevestiging van verkopershistorie, totale verzendkosten, fysieke staat, iCloud/MDM of actuele voorraad; open de advertentie en controleer voor aankoop.
- De openbare index bevat links en beperkte feitelijke gegevens, geen automatisch overgenomen advertentieteksten of foto's. Nieuwe kandidaten blijven ongeverifieerd totdat directe controle een status oplevert; verwijderde records worden bewaard maar standaard verborgen. De toepasselijke voorwaarden blijven gelden.
- HTTP-fouten stoppen de run; geen omzeiling van blokkades.
