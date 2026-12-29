# Clubee-API en gegevensbronnen van Handbal Live

Dit document beschrijft de Clubee-aanroepen die Handbal Live gebruikt, gecontroleerd in de broncode op 4 december 2026. De toepassing gebruikt één JSON-API-endpoint en leest daarnaast openbare Clubee-webpagina's uit. Die webpagina's zijn geen afzonderlijke JSON-API's.

## JSON-API voor wedstrijdgegevens

`GET https://apiv3.clubee.com/scenes/{wedstrijdnummer}?language=en`

Deze aanroep levert gegevens van één wedstrijd als JSON. Handbal Live gebruikt onder meer:

- `team1` en `team2`: ploegnamen en beschikbare logo's.
- `score1` en `score2`: score van beide ploegen; ontbrekende scores worden niet als nul behandeld.
- `start_date`: datum en uur van de wedstrijd.
- `cancelled`: aanduiding dat de wedstrijd afgelast is.
- `officials`: beschikbare scheidsrechters en andere officials, met hun rol.

De server stuurt de headers `Accept: application/json`, `X-Website: handballbelgium` en `Cache-Control: no-cache` mee. De code gebruikt geen API-sleutel of aanmelding voor deze aanroepen.

Dit endpoint wordt gebruikt voor live-scorecontroles in het wedstrijdoverzicht en de ticker, voor de losse scorepagina en voor aanvullende gegevens op het wedstrijdblad. Niet iedere aanroep of wedstrijd bevat noodzakelijk alle velden.

Broncode: [clubee.php](clubee.php), [club-ticker-data.php](club-ticker-data.php), [view.php](view.php), [match.php](match.php) en [wedstrijdblad-data.php](wedstrijdblad-data.php).

## Openbare webpagina's

Alle onderstaande pagina's worden met een HTTP GET-verzoek opgehaald. De server leest de HTML of de daarin ingebedde Clubee-/Next.js-gegevens uit.

| Adres | Gebruik in Handbal Live |
|---|---|
| `https://www.clubee.com/handballbelgium` | Competitiemenu uitlezen om de keuzelijst en de lijst met te doorzoeken competities samen te stellen. |
| `https://www.clubee.com/handballbelgium/{competitiepagina}` | Kalender en uitslagen van een competitie uitlezen. Bij **Alle matchen van onze club** worden meerdere competities doorzocht en worden de wedstrijden van de gekozen club bewaard. |
| `https://www.clubee.com/handballbelgium/{competitiepagina}/leagues/{competitie-id}/seasons/{seizoen-id}` | Ondersteunde competitielink met een expliciete competitie en een expliciet seizoen. |
| `https://www.clubee.com/handballbelgium/standings-371073v4/leagues/{competitie-id}/seasons/{seizoen-id}` | Rangschikking uitlezen voor de aparte rankingmodule. **Open Ranking** opent deze pagina rechtstreeks in de browser. |
| `https://www.clubee.com/handballbelgium/games/{wedstrijdnummer}/gamesheet` | Wedstrijdgebeurtenissen, zoals doelpunten en straffen, uitlezen voor het wedstrijdblad. |
| `https://www.clubee.com/handballbelgium/games/{wedstrijdnummer}/lineup` | Spelerslijsten, beschikbare spelersstatistieken en ploegstaf uitlezen voor het wedstrijdblad. |
| `https://www.clubee.com/handballbelgium/games/{wedstrijdnummer}` | Terugval voor de losse scorepagina wanneer de JSON-API geen bruikbaar antwoord geeft. |

Een voorbeeld van een competitiepagina is `first-division-m--982001v4`. De codes in die paginanamen komen uit het Clubee-menu. Competitie- en seizoennummers identificeren respectievelijk de reeks en het seizoen; het zijn geen wedstrijdnummers.

Broncode: [competition-menu.php](competition-menu.php), [competition-data.php](competition-data.php), [club-ticker-data.php](club-ticker-data.php), [ranking-links.php](ranking-links.php), [ranking/api.php](ranking/api.php), [ranking/clubee.php](ranking/clubee.php), [wedstrijdblad-data.php](wedstrijdblad-data.php), [wedstrijdblad-parser.php](wedstrijdblad-parser.php) en [match.php](match.php).

## Wedstrijdblad: verlengingen en strafworpen

Het wedstrijdblad leest de Clubee-periode (H1/H2, ET1–ET4 enz.) en wedstrijdklok afzonderlijk uit alle herkenbare gamesheet-acties. De unieke actie-IDs worden uit de ingebedde Clubee-samenvatting gekoppeld aan de zichtbare acties. De volgorde is periode, wedstrijdtijd en bij gelijke tijd oplopend actie-ID; de tussenstand wordt daarna opnieuw berekend. Als bij gelijke tijden de IDs niet betrouwbaar gekoppeld kunnen worden, meldt het blad dat expliciet. Elke verlengingsperiode krijgt een eigen kop; rust wordt alleen bij de eerste helft getoond. Onbekende periodecodes blijven zichtbaar en niet-verwerkbare bronacties worden expliciet vermeld, zodat een onvolledige verwerking niet als geslaagd wordt gepresenteerd.

Bij bekerwedstrijd 3053732 registreert Clubee de strafworpen als een reeks acties in ET4 bij 80:00, zonder aparte strafworpenperiode. Wanneer een reeks aan het bekende eindtijdstip volgt op een gelijke stand, beide ploegen deelnemen en de acties en eindstand overeenkomen, toont het wedstrijdblad de afgeleide strafworpenreeks apart. Bij geverifieerde actievolgorde staat na iedere tien geregistreerde strafworpen zowel de stand van de reeks als de cumulatieve tussenstand; bij een kortere reeks worden geen extra worpen toegevoegd. Zonder voldoende aanwijzingen blijven de acties in hun oorspronkelijke periode staan. Het officiële totaal en de spelersstatistieken blijven zoals Clubee ze aanlevert.

## Logo's en zichtbare links

Logo's worden met de door Clubee geleverde afbeeldingsadressen geladen. De toegestane hosts in de code zijn `www.clubee.com`, `clubee.com`, `clubee-websites-prod.s3.eu-central-1.amazonaws.com` en `d28kyj1r8oju1l.cloudfront.net`. Dit zijn afbeeldingsbronnen, geen extra wedstrijd-API's.

De links **Open scorepagina** en **Open op Clubee** zijn uit de wedstrijdkaarten verwijderd. De losse scorepagina en de benodigde Clubee-aanroepen bestaan nog. Het verwijderen van een zichtbare link schakelt de gegevensbron voor scores of wedstrijdbladen niet uit.

## Onderhoud

De competitie- en clubkalenders en keuzelijsten gebruiken een gedeelde servercache van 12 uur; live-scorecontroles delen de scènes-cache van 15 seconden. De rankingmodule gebruikt een cache van 5 minuten. Zie [SERVERCACHE.md](SERVERCACHE.md) voor verzoekgrenzen en uitvalgedrag. Zie ook [SERVER-WEERGAVE.md](SERVER-WEERGAVE.md) en [ranking/README.md](ranking/README.md).

Wijzigingen aan de Clubee-paginastructuur of ingebedde gegevens kunnen aanpassingen aan onze uitleescode vereisen. Dit overzicht beschrijft wat onze toepassing gebruikt; het is geen volledige Clubee-API-documentatie of garantie over ondersteuning door Clubee.
