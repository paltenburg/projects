# Openbare Routewacht-dienst

Status: code en geautomatiseerde lifecycle-tests klaar. **Niet live geactiveerd.** De bestaande privéopties blijven werken.

## Eenmalige toegang

De provisioningworkflow maakt een afzonderlijke Cloudflare Worker, D1-database en Turnstile-widget genaamd `routewacht-public`. Zij wijzigt geen bestaande andere projecten. Geen wachtwoorden of API-sleutels in de repository, in service.json of in chat plakken.

1. In [Cloudflare](https://dash.cloudflare.com/profile/api-tokens) maak je een API-token voor uitsluitend het bedoelde account met Workers Scripts:Edit, D1:Edit en Turnstile:Edit, plus de noodzakelijke leesrechten voor het account/subdomain. Zorg dat het workers.dev-subdomein actief is. Kopieer het account-ID.
2. In [Brevo](https://app.brevo.com/) activeer je transactionele e-mail, configureer/verifieer een afzender en het verzenddomein, en maak een API-key aan. Er is geen betaalde dienst vereist in de code. Verifieer de actuele limieten en eventuele kosten vóór activering.
3. In [GitHub Actions secrets](https://github.com/paltenburg/projects/settings/secrets/actions) stel je de volgende secrets in:
   - `ROUTEWACHT_CF_TOKEN`: het beperkte Cloudflare API-token.
   - `ROUTEWACHT_BREVO_API_KEY`: de Brevo API-key.
   - `ROUTEWACHT_SCAN_KEY`: onafhankelijk willekeurig geheim (minimaal 32 tekens).
   - `ROUTEWACHT_RATE_KEY`: ander onafhankelijk willekeurig geheim (minimaal 32 tekens); **bewaar dit stabiel**, anders vervallen bestaande beheerlinks.
   In [GitHub Actions variables](https://github.com/paltenburg/projects/settings/variables/actions) stel je `ROUTEWACHT_CF_ACCOUNT_ID` en `ROUTEWACHT_SENDER_EMAIL` in.

Je kunt de twee willekeurige secrets ook lokaal genereren zonder ze zichtbaar te maken, met GitHub CLI en Python (eerst `gh auth login`):

```sh
python -c "import secrets; print(secrets.token_hex(32))" | gh secret set ROUTEWACHT_SCAN_KEY --repo paltenburg/projects
python -c "import secrets; print(secrets.token_hex(32))" | gh secret set ROUTEWACHT_RATE_KEY --repo paltenburg/projects
```

## Automatische provisioning

Start [Routewacht provision public service](https://github.com/paltenburg/projects/actions/workflows/routewacht-provision.yml) op main. Het script maakt de resources als ze nog niet bestaan, initialiseert het schema, deployt de Worker en configureert de secrets. Alleen de publieke API-URL en Turnstile-sitekey worden in service.json gecommit. Het script weigert een bestaande actieve dienst naar een ander endpoint om te zetten. De eerste deployment blijft aan de voorkant uitgeschakeld. De Cloudflare API-provisioning is nog niet live getest; mogelijk zijn aanvullende accountrechten nodig.

## Activeren na verificatie

- Vul de werkelijke identiteit, privacycontact, grondslag, rechten van betrokkenen en relevante verwerkers/overdrachtinformatie in privacy.html in; dit is nu een concept. Controleer verwerkersafspraken, NDW-hergebruik en bewaartermijnen.
- Test de echte verificatiemail, bevestiging, wijziging, waarschuwing en verwijdering met een eigen testadres. De huidige tests gebruiken een in-memory SQLite-database en een gemockte Brevo/Turnstile-service, niet echte externe accounts. Voor de eerste echte proef kan service.json tijdelijk worden geactiveerd; zet hem bij een mislukte proef weer uit en verwijder het proefabonnement. 
- Zet service.json enabled op true nadat de proef succesvol is. De [uurlijkse scan](https://github.com/paltenburg/projects/actions/workflows/routewacht-public.yml) leest uitsluitend actuele NDW-data en haalt met een geheim de actieve routeconfiguraties op. De runner verwerkt geen gebruikers-e-mailadressen. Mailverzending gebeurt door de Worker. Geen routes in GitHub-commits, artifacts of normale logs.
- Test ook mislukte NDW-download, ontbrekende geometrie, providerlimiet en foutieve e-mail. Bij een mislukte mail wordt de melding niet als verstuurd gemarkeerd; bij onzekere aflevering kan de volgende run dubbel versturen.
- De proeflimieten zijn maximaal 500 gelijktijdige abonnementen, maximaal 40 aanmeld-/herstelaanvragen per UTC-dag en 250 uitgaande pogingen per UTC-dag. Dit zijn technische limieten, geen aangetoonde capaciteit of bezorggarantie. GitHub Actions kan vertraagd worden en de gratis Workers CPU-limiet kan bij grotere aanvragen knellen. Verhoog pas na belastingtests; bij een fout geen onterechte vrije-doorgangmelding.
- De bestaande route-matching blijft een geometrische indicatie; rijrichting en terugkerende intervallen worden nog niet volledig verwerkt. De service is geen navigatie- of veiligheidsgarantie.

Abonnementen verlopen na 365 dagen zonder wijziging. Onbevestigde aanvragen verlopen na 24 uur. Verlopen records worden opgeschoond tijdens de scan. Een beheerlink is een geheime toegangssleutel; gebruikers kunnen het abonnement verwijderen en via e-mail een nieuw abonnement aanvragen als de link is gelekt.

Broncode: backend/worker.mjs, backend/schema.sql, backend/provision.py, public_scan.py en abonnement.html.
