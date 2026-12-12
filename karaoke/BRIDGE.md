# Karaoke Maker – private YouTube-audiobridge

De browser doet de AI-stemscheiding. GitHub Pages kan geen Python of yt-dlp uitvoeren. De bridge haalt uitsluitend audio op waarvoor je toestemming hebt. Er wordt niets permanent opgeslagen. De officiële YouTube API biedt geen audio-downloadfunctie. Respecteer de voorwaarden en rechten van de bron.

## Windows

1. Download [deze projectmap via de repository](https://github.com/paltenburg/projects/tree/main/karaoke) (of clone de repository). Bewaar index.html en bridge.py samen.
2. Installeer Python, FFmpeg en Deno als ze nog ontbreken:

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Gyan.FFmpeg
winget install -e --id DenoLand.Deno
```

Open een nieuw PowerShell-venster in de karaoke-map:

```powershell
py -3.12 -m pip install -U "yt-dlp[default]"
py -3.12 bridge.py
```

Open http://127.0.0.1:8765/ op die pc. Kopieer de getoonde bridge-sleutel naar het formulier.

## Telefoon, via private HTTPS

Installeer Tailscale op de pc en telefoon en verbind beide met dezelfde tailnet. Laat de bridge draaien op de pc. Gebruik Tailscale Serve (niet Funnel) met:

```powershell
tailscale serve --bg 8765
```

Open de HTTPS-URL die Tailscale toont op je telefoon. Of open https://paltenburg.github.io/projects/karaoke/ en vul die HTTPS-URL in bij Bridge-adres. Vul ook de bridge-sleutel in. De sleutel verandert bij elke restart, tenzij je zelf de omgevingsvariabele KARAOKE_TOKEN instelt. Deel hem niet.

Plak een toegestane YouTube-link, bevestig toestemming en klik op Maak karaokeversie. Begin met 30 seconden. De bridge importeert het volledige bronbestand (maximaal 20 minuten en 25 MiB); de browser beperkt de daadwerkelijke AI-verwerking tot het geselecteerde fragment.

## Beperkingen

- Geen publieke bridge gehost; zonder een draaiende bridge werkt YouTube-import niet.
- Gebruik geen cookies, proxy's of andere mechanismen om toegangsbeperkingen te omzeilen. Niet alle video's zijn beschikbaar voor import.
- GitHub Pages staat los van de bridge. Lokale audio en directe audiolinks blijven zonder bridge werken.
- HTTPS is aanbevolen voor WebGPU. CPU kan op mobiel traag zijn.
- De bridge en AI-verwerking zijn nog niet end-to-end getest. Als yt-dlp faalt, wordt de fout weergegeven.
- De server bindt standaard alleen aan localhost. Publiceer hem niet via een publieke tunnel; gebruik een private tailnet.
