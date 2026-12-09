# Marktplaats — centrale technische kennisbank

Stand: 9 december 2026. Bron: aangeleverd `marktplaats-kennispakket.zip` van Claude Code, met 01-naslag-marktplaats.md, 02-iphone-zoekonderzoek.md, mp_client.py, mp_api_onderzoek.py en architectuurdiagram. Onderzoeksmetingen zijn door Claude Code gerapporteerd; niet alle metingen zijn in deze repository onafhankelijk herhaald.

## Documentatie

- [Technische API-naslag](api.md)
- [iPhone-zoekonderzoek en implementatie](iphone-search.md)
- [Toegang en gebruiksvoorwaarden](access.md)
- [Projectimplementatie](../../iphone/tools/README.md)

Lees dit vóór het ontwerpen van een nieuwe Marktplaats-integratie. De interne website-API is niet hetzelfde als de officiële Marktplaats API 2.0. Voor geautomatiseerde toegang: gebruik uitsluitend een toegestane route en respecteer robots.txt en de voorwaarden. Geen automatische opslag van verkopersgegevens of contactgegevens.

## Kennisbeheer

Leg per bevinding vast: datum, bron, geteste request/responsevorm (geschoond van persoonsgegevens), verschil tussen observatie en aanname, en gevolgen voor bestaande code. Houd technische details hier centraal; projectdocumentatie verwijst hiernaar. Tests met synthetische fixtures draaien zonder Marktplaats te benaderen. Het oorspronkelijke volledige kennispakket is bij de gebruiker beschikbaar; deze map bevat een samengevoegde, praktische naslag, geen integrale kopie van het archief.
