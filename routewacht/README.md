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

Open [Meldingen instellen](https://paltenburg.github.io/projects/routewacht/setup.html). Maak een ntfy-account aan, verifieer je e-mailadres en maak een ntfy-toegangstoken aan. Abonneer je in de ntfy-app op hetzelfde topic. De configuratiepagina bundelt je opgeslagen routes, topic, token en e-mailoptie in één privéconfiguratie.

Voer lokaal met [GitHub CLI](https://cli.github.com/) uit:

```sh
gh auth login
gh secret set ROUTEWACHT_CONFIG --repo paltenburg/projects
```

Plak de privéconfiguratie op de invoerprompt van gh. De CLI versleutelt de configuratie voor GitHub Actions. Je kunt in plaats daarvan hetzelfde secret handmatig instellen via [Actions secrets](https://github.com/paltenburg/projects/settings/secrets/actions). Wis de gekopieerde configuratie uit je klembord en eventuele klembordgeschiedenis. Geen routegegevens of ntfy-token committen. Het scherm laadt geen scripts van derden en verstuurt zelf geen configuratie via het netwerk.

Test vervolgens push én e-mail:

```sh
gh workflow run routewacht.yml --repo paltenburg/projects -f test_notification=true
```

Controleer de [workflow](https://github.com/paltenburg/projects/actions/workflows/routewacht.yml) én de daadwerkelijke ontvangst. Daarna draait de controle ieder uur (GitHub kan runs vertragen). Bij gewijzigde routes moet je het secret opnieuw instellen. Verwijder het secret om meldingen uit te zetten.

Op ntfy.sh zijn gratis topics openbaar; een willekeurige topicnaam is geen toegangscontrole. Standaard versturen we daarom uitsluitend een generieke melding zonder routegegevens. Schakel details alleen in voor een topic dat met toegangscontrole is afgeschermd (betaalde reservering of eigen server). ntfy.sh vereist verificatie en authenticatie voor e-mail en vermeldt een limiet van vijf e-mails per dag voor gratis gebruikers: [documentatie](https://docs.ntfy.sh/publish/#e-mail-notifications). Push en e-mail worden met hetzelfde verzoek verstuurd. Bij een fout wordt niet gemarkeerd als verzonden, zodat een volgende uitvoering opnieuw kan proberen; bij onzekere aflevering kan een melding dubbel aankomen.

De oudere secrets ROUTEWACHT_NTFY_URL en ROUTEWACHT_NTFY_TOKEN blijven ondersteund. De nieuwe configuratie neemt voorrang. Alleen HMAC-hashes van eerdere matches komen in de Actions-cache; geen routegegevens. Beheerders van de repository en iedereen die workflows kan aanpassen moeten vertrouwd worden. Op een privé-repository of eigen server is dit veiliger voor gevoelige routes.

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