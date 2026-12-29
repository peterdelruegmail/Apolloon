# Gedeelde servercache en Clubee-verzoeklimieten

De servercache bevindt zich buiten de webmap, in de bestaande tijdelijke
Handbal Live-map (`HANDBAL_LIVE_CACHE_DIR` optioneel). De submap `upstream-v1`
is privé (0700), en gegevens zijn gekoppeld aan hun volledige gevalideerde
sleutel. De PHP-cachebestanden worden gecomprimeerd en atomair vervangen.
Vaste, begrensde slots per gegevensgroep voorkomen onbeperkte groei door steeds
nieuwe wedstrijdnummers of competitie-URL's. Een slotbotsing mag alleen een
cachemis opleveren, nooit gegevens van een andere wedstrijd/competitie. Een
te groot cachebestand wordt niet bewaard; de geldige respons blijft bruikbaar.

| Gegevens | Geldigheid servercache |
|---|---:|
| Live wedstrijdscore (gedeeld tussen scorepagina, alle club- en competitiematches en ticker) | 15 seconden |
| Competitie- en clubkeuze | 12 uur |
| Competitie- en clubwedstrijdkalender | 12 uur |
| Rangschikkingen | 5 minuten |

De browser blijft het scorebord om de 30 seconden en de ticker om de 120
seconden verversen. Aan deze browserintervallen en de cacheheaders van HTML,
JavaScript en CSS is niets veranderd. De clubkeuzelijst heeft een ingebouwde
basis en wordt aangevuld bij een volledige clubkalendercontrole; alleen het
openen van de dropdown start geen scan. Volledige clubkalenders delen de
onderliggende Clubee-competitiepagina's en behouden het **oudste** ophaaltijdstip,
zodat meerdere cachelagen de termijn niet verlengen. Een nieuwe selectie of
handmatige verversing kan een nog geldige kalendercache niet omzeilen. Snelle
weeknavigatie blijft de eerder opgehaalde kalender gebruiken; wanneer die
vervallen is, wordt dit vermeld en vernieuwt de volgende gewone controle.

Een kalender bepaalt nog welke wedstrijddagen worden getoond, maar de
geplande aanvangstijd is geen voorwaarde om een live score te controleren.
Wedstrijden vanaf de kalenderdatum tot vandaag worden rechtstreeks via het
scènes-endpoint gecontroleerd (ook gisteren wanneer de cache over middernacht
loopt). De ophaaltijd van de score is die van de daadwerkelijke Clubee-respons,
niet van elk bezoek aan de servercache. Afwezige/deels bekende scores worden
niet als nul weergegeven. Onbereikbare live scores blijven een expliciete
waarschuwing en worden niet als nieuwe, actuele gegevens gepresenteerd.
Een geslaagde oudere wedstrijdkalender of rangschikking kan als duidelijk
aangeduide uitvalreserve dienen. De wedstrijdbladparser blijft de bron lezen;
die requests vallen eveneens onder de grootte- en verbindingslimieten.

## Verzoekgrenzen

- Per bron wordt één cachevernieuwing tegelijk uitgevoerd. Andere verzoeken
  wachten kort op de gedeelde respons; bij een fout geldt vijf seconden backoff.
- Maximaal 6 parallelle Clubee-verbindingen per verzoek en 12 over alle
  PHP-processen samen (via tijdelijke slotlocks).
- Maximaal 240 **echte upstream-aanvragen per minuut** binnen deze PHP-installatie;
  cachehits tellen niet mee. Bij overbelasting wordt de bestaande fout- of
  uitvalreserve gebruikt. Er is geen harde bezoekerslimiet per IP-adres,
  zodat bezoekers op hetzelfde sporthalnetwerk niet nodeloos geblokkeerd worden.
- Maximaal 8.000.000 bytes HTML en 2.000.000 bytes scène-JSON per bronrespons;
  een te grote of onvolledige respons wordt afgebroken en niet in cache gezet.
- Uitgaande verbindingen blijven beperkt tot de bestaande Clubee HTTPS-hosts,
  zonder redirects en met verificatie van TLS-certificaten.

De globale limieten beschermen één server/cache-directory. Bij meerdere
webservers zonder gedeelde opslag is centrale configuratie of een hosting-WAF
nodig voor een gezamenlijke limiet. Volg na publicatie het aantal cachemissers
en eventuele foutmeldingen op voordat strengere bezoekerslimieten worden ingesteld.
