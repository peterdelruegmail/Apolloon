# Serverweergave van index en ticker

De bestaande adressen index.html en ticker.html blijven bestaan. PHP haalt de competities en scores op, valideert de invoer, kiest de periode, sorteert en bouwt de wedstrijdweergave. De browser ontvangt alleen de benodigde HTML, formulierwaarden en status. index.js verzorgt de bediening en het verversen; ticker.js verzorgt daarnaast de animatie.

Upload de volledige gewijzigde set samen, inclusief de nieuwe CSS-bestanden. De bestaande JSON-adressen blijven beschikbaar voor andere pagina's en koppelingen. De productie-workflow publiceert pas na samenvoegen met main.

De opmaak staat volledig in CSS-bestanden: `styles.css` voor gedeelde kleuren, `index.css`, `score.css`, `ticker.css`, `ticker-voorbeeld.css`, `wedstrijdblad.css` en `ranking/standings.css` voor de pagina's. JavaScript geeft alleen de berekende animatiepositie aan de ticker door via de CSS-variabele `--ticker-offset`. De HTML-download van het wedstrijdblad neemt de geladen stylesheet en weergegeven inhoud mee voor offline gebruik; er is geen afzonderlijke kopie van de opmaak of rapportgenerator meer.

Vereisten blijven PHP 8 met cURL en DOM/XML, uitgaande HTTPS en een schrijfbare tijdelijke map. De cache blijft buiten de webmap. De server geeft geen Clubee-parserdiagnostiek meer door aan bezoekers.

F12 blijft de ontvangen HTML, CSS, kleine browserscripts en netwerkantwoorden tonen. PHP-broncode blijft op de server wanneer PHP correct is geconfigureerd. Dit voorkomt geen kopie van de zichtbare vormgeving of hergebruik van openbare wedstrijdgegevens. Een openbare GitHub-repository maakt ook de PHP-broncode buiten de website zichtbaar; repositorytoegang staat los van deze wijziging.

Controleer na publicatie het competitieformulier, de clubdropdown, vorige/deze/volgende week, de gekozen club bovenaan, automatisch verversen, score- en wedstrijdbladlinks, tickerparameters start/end/speed en Pauzeren. Controleer ook foutmeldingen en herstel wanneer Clubee niet bereikbaar is.

Regressiecontroles: voer vanuit de repository `php .github/tests/test_handbal_views.php`, `node .github/tests/test_handbal_browser.cjs`, `node .github/tests/test_team_names.cjs` en `node .github/tests/test_rank_refresh.cjs` uit. De rangschikking ververst elke 15 minuten zolang de pagina zichtbaar blijft.

Kies in het competitieveld **Alle matchen van onze club** en selecteer de club in de dropdown. De lijst bevat alle ploegen, thuis en uit. De gekozen periode en weekknoppen blijven werken. De deelbare URL gebruikt `source=club&club=...`. Oude links met `source=apolloon` blijven Apolloon selecteren. Deze keuze blijft beschikbaar als het competitiemenu niet kan worden opgehaald. De lijst deelt de cache en live-scorecontroles met de ticker; afgelastingen en mislukte scorecontroles worden ook in de wedstrijdkaarten vermeld. De losse ticker blijft Apolloon tonen.

Zonder `source` in de URL wordt standaard **Alle matchen van onze club** gekozen. Zonder bewaarde clubkeuze worden alleen de keuzelijsten geladen; de kalenderscan en automatische scoreverversing starten pas na de clubkeuze. Een expliciete competitiekeuze in de URL blijft behouden. De clubvoorkeur staat per bezoeker op de server, gekoppeld aan een willekeurige HttpOnly/SameSite-cookie. Zie LEESMIJ.txt voor blijvende private serveropslag met `HANDBAL_LIVE_PREFERENCES_DIR`.

Aanvullende clubcontroles: `php .github/tests/test_handbal_live_clubs.php` en `node .github/tests/test_handbal_live_clubs.cjs`. De meegeleverde clublijst bevat 79 opgeschoonde namen uit de Clubee-kalenders van 4 december 2026. Volledige scans voegen nieuwe clubnamen toe. De koppeling in clubs.php houdt ploegen van onder meer HC/DHC Overpelt en HHV/DHC Meeuwen gescheiden; nieuwe sponsor- of naamsvarianten kunnen een extra alias vereisen.

De weekknoppen gebruiken een opgeslagen volledige clubkalender (maximaal een dag oud), zonder Clubee-verzoeken. Periodieke of handmatige verversing vernieuwt een kalender ouder dan 15 minuten in stappen van maximaal vier reeksen per aanvraag. Menu-ophaling en reeksen worden in afzonderlijke aanvragen verwerkt. De voortgang staat in `calendar-progress-v1.json`; pas na alle reeksen vervangt de volledige kalender de bestaande cache. Bij een fout blijft de laatste volledige kalender beschikbaar. Een eerste laadactie toont voortgang, geen onvolledige wedstrijdlijst. Nieuwe bronpagina's worden na iedere batch vrijgegeven en dezelfde ploegnaam wordt binnen een aanvraag maar eenmaal genormaliseerd.

Geslaagde live-scorecontroles worden apart bewaard en bij weeknavigatie toegevoegd aan de kalender. Zo valt de stand na volgende/vorige week niet terug op een ouder resultaat. Deze live-cache bewaart recente standen en afgelastingen maximaal een dag en voegt updates van verschillende bezoekers samen.

Het vinkje in de kop en het secondenveld (5–3600, standaard 30) bepalen periodieke updates en foutretries. De browser bewaart deze voorkeur in localStorage. Het afronden van een gevraagde scan gebruikt korte vervolgaanvragen, ook als periodieke updates uitstaan. De instellingen blijven tijdens een aanvraag bedienbaar. Lege of afgebroken serverantwoorden geven een leesbare melding; PHP-geheugen- en uitvoeringstijdfouten krijgen waar mogelijk ook een JSON-foutantwoord. Een harde afbreking door de hosting kan alleen door de browser worden herkend.

Regressietests voor deze correctie: `php .github/tests/test_handbal_calendar_cache.php` en `node .github/tests/test_handbal_refresh.cjs`. Een volledige actuele scan is lokaal met PHP 8.4 en `memory_limit=64M` gecontroleerd: 57 reeksen, 5.279 wedstrijden, maximaal 24 MB piekgeheugen per aanvraag. Weekwissels met die opgeslagen kalender gaven geldige HTTP-200/JSON-antwoorden in 20–99 ms. De productiehosting en visuele browserweergave zijn hiermee niet getest.

Ook een geheugenfout is lokaal nagebootst met een bewust te lage limiet van 4 MB: de aanvraag gaf HTTP 500 met een geldig JSON-foutantwoord, in plaats van een leeg of afgebroken antwoord. Eerste laadstappen zonder cache gaven HTTP 202 met JSON-voortgang en geen gedeeltelijke wedstrijdlijst.
