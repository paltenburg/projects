# Auditlog v1.8.29

Deploy eerst de aangepaste `worker.js` op de bestaande Cloudflare Worker met de bestaande DB-binding en ACCESS_CODE. GitHub Pages wordt apart gepubliceerd. De Worker initialiseert de audit-tabel en triggers automatisch; bestaande lijstgegevens en toegangscodes blijven behouden.

- Elke succesvolle lijstmutatie krijgt een auditrij in dezelfde SQLite-transactie, ook bij oudere clients. Een afgewezen revisie of ongeldige sleutel krijgt geen rij. Een mislukte audit-insert verhindert de mutatie.
- Server-UTC, revisie, vaste lijst-ID, oplopend volgnummer en voor/na-snapshots bewaren alle punt-ID's, tekst, statussen, volgorde en toewijzingen. Sleutelrotaties schrijven een event zonder de sleutel te loggen.
- De geauthenticeerde GET /history biedt paginering per lijst. De interface toont de afgeleide verschillen, inclusief punt-ID en statusovergang. Afwezig naar actief kan creatie of herstel zijn; de ID blijft hetzelfde bij herstel met dezelfde ID.
- Historische MantleDB-records blijven apart leesbaar met de oorspronkelijke toegangscode. Ze worden niet als betrouwbare serverrecords geïmporteerd. De eerste nieuwe revisie bevat de vorige toestand, maar geen verzonnen historische starttijd. De oude titel blijft zichtbaar tot de eerste expliciete titelwijziging via de nieuwe interface; die en volgende titelwijzigingen worden via D1 opgeslagen. De vorige MantleDB-titel staat niet automatisch in de D1-snapshot. Oude clients kunnen nog steeds buiten D1 een titel wijzigen; ververs alle clients na deployment.
- Geen identiteitsregistratie per gebruiker: gedeelde toegangscode. Geen automatische berekening van actieve duur toegevoegd; de data maakt die berekening mogelijk vanaf betrouwbare statusovergangen. Snapshots nemen extra D1-opslag in; bewaak opslagquota, geen automatische verwijdering.
- De servergeschiedenis blijft toegankelijk na rotatie van de sleutel. Oude MantleDB-geschiedenis blijft gebonden aan de oude sleutel.
