# iPhone-zoekonderzoek

Stand 9 december 2026. Bron: Claude Code-kennispakket, 02-iphone-zoekonderzoek.md en mp_api_onderzoek.py. Getallen zijn momentmetingen uit het onderzoek, niet huidige aantallen.

## Scope

USB-C iPhones vanaf 15, inclusief Air, opslag >=256 GB, vaste vraagprijs strikt <700 EUR (max 69999 cent), niet gereserveerd. Heel Nederland; afstand vanaf Roodhuis onafhankelijk berekend, OSRM indien bekend en hemelsbreed als fallback. Een facet is door verkoper ingevuld en geen hardwareverificatie. 16e en 17e vallen in scope. Duo/Fold niet automatisch toevoegen zolang USB-C en relevant model niet zijn bevestigd.

## Modelmapping (snapshot)

| Model | ID |
|---|---:|
| 15 | 14051 |
| 15 Plus | 14052 |
| 15 Pro | 14053 |
| 15 Pro Max | 14054 |
| 16 | 14223 |
| 16 Plus | 14224 |
| 16 Pro | 14225 |
| 16 Pro Max | 14226 |
| 16e | 14227 |
| 17 Air | 448180 |
| 17 Pro | 448181 |
| 17 Pro Max | 448182 |
| 17e | 448183 |
| 18 Pro | 448184 |
| 18 Pro Max | 448185 |
| Duo (onbevestigde scope) | 448186 |
| Overige modellen | 6860 |

Geen basismodel iPhone 17 facet gevonden, dus tekstaanvulling blijft nuttig. Normaliseer 17 Air / Air als alias. Nieuwe model- en opslag-ID's uit facetten ontdekken. Voor exacte opslag apart per opslagwaarde zoeken, gecombineerde model-ID's OR. Dit vermijdt ontbrekende opslagmetadata zonder een exacte capaciteit te verzinnen. Onbekend exact model blijft te controleren, niet automatisch publiceren; conflicterende titel en kenmerken idem. Geen vaste prijs afleiden uit biedbedragen.

## Onderzoeksresultaten

- Identieke filters en vaste sortering: website en API dezelfde set en volgorde.
- Prototype: 716 gewone + 12 Admarkt; 24 pagina's, 1 pass; tekstaanvulling +111.
- 290 vaste-prijsresultaten, waarvan 28 gereserveerd; nog geen bevestigde koopkandidaten.
- Oude candidate() wees 42/204 vaste-prijs niet-gereserveerde facetresultaten af wegens ontbrekende/conflicterende kenmerken (circa 21%). Niet elk afgewezen resultaat is aantoonbaar geldig.
- 256gb vs 256 gb levert andere resultaten. Brede generatiezoekopdrachten en lokale classificatie vinden advertenties buiten ingevulde facetten. Tekstresultaten blijven minder precies.

## Implementatie

`iphone/tools/marktplaats_search.py`: dynamische facetten bij --full, afzonderlijke opslagqueries zonder zoektekst, 30 per pagina, SORT_INDEX, topBlock en listings dedupliceren, tweede PRICE-pass bij ontbrekende gewone facetresultaten en budget, diagnostiek per query. Tekstaanvulling zoekt nu gericht op opslagcapaciteit (beide schrijfwijzen), met grotere opslag eerst en dynamische paginering binnen het gedeelde verzoekbudget. De aparte vijfpaginalimiet is verwijderd. De oude brede iPhone 15-query gaf op 16 december 2462 resultaten en verbruikte 83 pagina's; de uitvoering eindigde tijdens iPhone 16 met HTTP 403. De primaire opslagqueries waren toen al afgerond: 1089 (256 GB), 103 (512 GB), 17 (1 TB), vóór lokale kandidaatfiltering. Dit zijn historische metingen, geen actuele voorraad. Diagnostiek vermeldt gebruikte verzoeken en reden van onvolledigheid; volledigheid niet gegarandeerd. Exact onbekend model blijft alleen in rapport; tegenstrijdige model/opslaggegevens niet automatisch synchroniseren. Ontbrekende batterij is onbekend, geen afwijzingsgrond. De dagelijkse synchronisatie is op verzoek van de eigenaar hervat; zie access.md voor toegangsvoorwaarden.

Bij elke ontvangen pagina wordt een atomair genormaliseerd JSON-checkpoint geschreven. Bij HTTP-fout stopt de keten zonder retry; de workflow archiveert en verwerkt gedeeltelijke kandidaten en slaat verdere Marktplaats-statuschecks over. De website vermeldt expliciet de zoekdekking, ook als geen nieuwe records zijn toegevoegd. Geen automatische live-run door codepush; het bestaande dagschema blijft behouden. Een harde runner-kill vóór archivering blijft een risico.

Open werk: detailverificatie via toegestane bron, modelidentificatie wanneer facet niet in response staat, betrouwbare totale kosten, individuele model- en opslagconflicten, onafhankelijk herhalen van live metingen indien toegestaan.
