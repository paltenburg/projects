# Routewacht

[Open Routewacht](https://paltenburg.github.io/projects/routewacht/)

Monitor vaste autoroutes op geplande verkeershinder uit de [NDW DATEX II v3-planningsfeed](https://docs.ndw.nu/producten/situatieberichten-v3/werkzaamheden-evenementen/). De bron wordt ieder uur opgehaald door GitHub Actions. De browser leest alleen de geografische tegels die rond de route liggen.

## Gebruik

1. Voeg start, bestemming en eventuele tussenpunten toe via de PDOK-adreszoeker of kaart.
2. Bereken de route met OSRM of importeer een GPX-track met één segment.
3. Kies reisdagen, tijdvensters, zoekafstand en type hinder. Sla de route op.
4. De lijst en kaart tonen mogelijke stremmingen. De route wordt opgeslagen in localStorage, niet in de publieke repository.

Adreszoekopdrachten gaan naar PDOK; routepunten voor routeberekening naar de publieke OSRM-demoservice. GPX-import vermijdt die routeberekening. De kaart gebruikt OpenStreetMap. Deze publieke diensten hebben geen gegarandeerde beschikbaarheid.

## Meldingen wanneer de browser gesloten is

Optioneel: exporteer routes via de pagina. Maak bij een ntfy-server een **afgeschermd** topic met authenticatie en installeer de ntfy-app op je telefoon. Voeg in [repository Actions secrets](https://github.com/paltenburg/projects/settings/secrets/actions) deze repositorysecrets toe:

- ROUTEWACHT_CONFIG: de volledige inhoud van de geëxporteerde JSON.
- ROUTEWACHT_NTFY_URL: de HTTPS-publicatie-URL van het privé-topic.
- ROUTEWACHT_NTFY_TOKEN: het bijbehorende toegangstoken.

Voer [Routewacht NDW index](https://github.com/paltenburg/projects/actions/workflows/routewacht.yml) handmatig uit voor een eerste controle. De workflow controleert daarna ieder uur (GitHub kan runs vertragen). Na gewijzigde routes moet je de secret opnieuw instellen. Routes of tokens nooit committen. Alleen HMAC-hashes van eerdere matches komen in de Actions-cache; geen routegegevens. Beheerders van de repository en iedereen die workflows kan aanpassen moeten vertrouwd worden. Op een privé-repository of eigen server is dit veiliger voor gevoelige routes.

De eerste achtergrondrun meldt alle gevonden matches; volgende runs alleen nieuwe of gewijzigde. Als de cache wegvalt, kunnen meldingen herhalen. Verwijderde meldingen verdwijnen uit de lijst; er wordt nog geen afzonderlijke annuleringsmelding verstuurd. Bij een grote hoeveelheid nieuwe matches vat de melding de eerste acht samen. Het dashboard toont alle matches.

## Beperkingen

- Geometrische nabijheid is geen bewijs dat dezelfde rijbaan daadwerkelijk getroffen wordt. Rijrichting, viaducten, parallelwegen en voertuigrestricties zijn nog niet volledig verwerkt.
- Records zonder bruikbare geometrie zijn niet matchbaar. Het dashboard rapporteert het aantal overgeslagen records, landelijk.
- Herhalende tijdvensters worden conservatief als het hele geldigheidsinterval behandeld; dit kan extra meldingen veroorzaken.
- De terugreis gebruikt dezelfde geometrie in omgekeerde richting. Voor een afwijkende terugroute: maak een aparte route.
- De feed is niet gegarandeerd volledig gelijk aan de Melvin-publiekskaart. Geen melding betekent niet gegarandeerd vrije doorgang.
- Bij een mislukte download of niet-herkend feedformaat blijft de laatste index bewaard. Een index ouder dan drie uur wordt geweigerd.
- Live validatie van de parser is afhankelijk van de eerste succesvolle workflow-run.

## Ontwikkeling

Python 3.12: `pip install shapely pyproj`, `python -m unittest discover -s routewacht`, `python routewacht/update.py`. De updater publiceert uitsluitend publieke NDW-meldingen onder data/. De monitor gebruikt uitsluitend private configuratie uit omgevingsvariabelen. Geen private configuratie of state in git opslaan.

Bron: Nationaal Dataportaal Wegverkeer (NDW), [open data](https://opendata.ndw.nu/).