# Interne Marktplaats-webinterface — technische naslag

Bron: Claude Code-onderzoek 9 december 2026. Bevindingen hieronder zijn als getest gerapporteerd, tenzij expliciet anders aangegeven. Het endpoint is ongedocumenteerd; gedrag kan wijzigen. Toegang is beperkt: zie [access.md](access.md).

## Architectuur en URL's

Next.js zoekpagina `/l/...` bevat bij initiële server-side rendering zoekdata in `__NEXT_DATA__.props.pageProps.searchRequestAndResponse`. De browser vertaalt URL-pad en fragment naar JSON-zoekrequests. Fragment na # wordt niet door HTTP verstuurd. De browser gebruikt arrays met bracketnotatie (qs.stringify). Server-HTML en API bleken met identieke filters dezelfde set en volgorde te geven. Bij vrije tekst kan de volgorde variëren.

```mermaid
flowchart TD
 A[URL en filters] --> B[Next.js serverpagina]
 A --> C[Browser JavaScript]
 C --> D[GET /lrp/api/search]
 D --> E[JSON: listings, topBlock, facets]
 E --> F[Resultaten]
 F --> G[VIP advertentiepagina]
```

## Zoekparameters

| Parameter | Betekenis / valkuil |
|---|---|
| l1CategoryId | Hoofdcategorie; zonder categorie kan 204 volgen |
| l2CategoryIds[] | Subcategorieën als herhaalde array; enkelvoud l2CategoryId genegeerd |
| attributesById[] | Herhaalde facetwaarde-ID's; binnen groep OR, tussen groepen AND |
| attributesByKey[] | Sleutel:waarde; offeredSince:Vandaag/Gisteren/Een week |
| attributeRanges[] | Bijvoorbeeld PriceCents:null:59999 (inclusief bovengrens) |
| query | Zoekt titel en omschrijving; 256gb en 256 gb verschillen; geen betrouwbare OR |
| searchInTitleAndDescription | Browser zet true; in onderzoek geen effect |
| sortBy / sortOrder | SORT_INDEX, PRICE, OPTIMIZED; DECREASING/INCREASING |
| limit / offset | Gebruik 30 en offsets 0,30,60; >30 kan stil advertenties overslaan |
| postcode / distanceMeters | Postcode geeft hemelsbrede afstand; straal beperkt resultaten |
| sellerIds[] | Zoeken per verkoper; geen persoonsgegevens verzamelen |
| viewOptions, asSavedSearch, bypassSpellingSuggestion | Geen invloed op gemeten resultaatset |

Prijsfilter omvat biedingen; alleen `priceInfo.priceType == "FIXED"` is vaste vraagprijs. Geen betrouwbare serverfilter op vaste prijs. Onbekende sortering kan lege resultaten geven.

## Respons en facetten

```json
{
  "listings": [],
  "topBlock": [],
  "facets": [
    {"key":"storage","id":2518,"attributeGroup":[
      {"attributeValueId":12825,"attributeValueLabel":"256 GB","histogramCount":100}
    ]}
  ],
  "totalResultCount": 100,
  "maxAllowedPageNumber": 4,
  "searchRequest":{"originalRequest":{"categories":{"l2Categories":[{"id":1953}]},"attributesById":[12825]}}
}
```
Synthetisch voorbeeld, geen echte advertentiedata. Controleer echo van categorie, IDs en sortering. Facetten bevatten key, label, type, attributeGroup en histogramCount; lees ID's op label. Zoekresultaten bevatten itemId, vipUrl, priceInfo, reserved, location en maximaal enkele kenmerken in extendedAttributes. Afwezig kenmerk is geen bewijs dat het toestel niet voldoet.

### Voorbeeldwaarden (gemeten 9 december 2026)

- iPhone-categorie: L1 820, L2 1953. Modelgroep 1212; opslaggroep 2518; batterijgroep 2944.
- Opslag: 128 GB=12824, 256=12825, 512=12826, 1 TB=13829. Geen 2 TB-waarde waargenomen.
- Conditie: 30 nieuw, 31 zgan, 32 gebruikt, 14050 refurbished, 13940 niet werkend. Levering: 33 ophalen, 34 verzenden. Direct kopen 14055.
- Batterij: 30542 <80%, 30543 80–84%, 30544 85–89%, 30545 90–94%, 30546 95–100%.
- Voor andere categorieën kunnen facetgroep-ID's verschillen; gebruik de respons, niet een universele mapping.

## Paginering en advertenties

30 gewone advertenties per pagina; bij hogere limit springt offset toch met limit. Met limit=100 miste het onderzoek 479 van 719 gewone advertenties. Rond 5.000 resultaten geldt een plafond; lege pagina voorbij plafond is geen bewijs van lege zoekset. Controleer unieke gewone m-ID's tegen totalResultCount (en signaleer live mutaties). Bij SORT_INDEX zijn Admarkt a-ID's in topBlock; andere sorteringen kunnen ze ook tussen gewone resultaten tonen. Dedupliceer op itemId. Dagtoppers zijn reguliere advertenties met priorityProduct=DAGTOPPER. Niet gevonden betekent niet verkocht.

## Advertentiedetails en overige endpoints

| Bron | Gerapporteerde werking |
|---|---|
| Exacte vipUrl /v/... | HTML met window.__CONFIG__.listing en JSON-LD |
| /v/api/seller-profile/{id} | Reviews en verificatie; niet verzamelen zonder geldige grondslag/toestemming |
| /v/api/seller-response-rate/{id} | Reactiesnelheid |
| /v/api/bids/{id} | Vereist login |
| /header/searches/suggestions | Zoeksuggesties |
| /lrp/api/lrp-url-redirect | Website-URL via redirect |
| /v/api/similar-items*, /v/api/feed-items*, /lp/api/listings* | Vermoeden; geteste vormen 404 |

VIP bevat volgens onderzoek batterij, accountleeftijd, levering, stats en status. Gereserveerd kan als OutOfStock in JSON-LD staan; 410 betekent verwijderd of verkocht, niet te onderscheiden. Verzendtarieven van Marktplaats zijn geen garantie voor door verkoper opgegeven kosten. Geen historische prijs- of verkoopdata beschikbaar. Afbeeldingen hebben CDN-maatcodes (14 klein, 86 en 80 groot); niet overnemen zonder rechten. Geen toegangscookies, seller-ID's, telefoonnummers of bijnamen in projectfixtures.

## Grenzen van bewijs

Geen caching-hit gezien in het onderzoek is niet hetzelfde als nooit caching. Geen 429 gezien is geen bewezen rate limit of toestemming. De API is intern, wijzigingen zijn mogelijk. De officiële API staat op https://api.marktplaats.nl/docs/v2/; toegangsrechten en functionaliteit daarvan afzonderlijk verifiëren.
