# Live ranking op PHP-hosting

Deze versie vraagt bij elke paginaopening de stand op; de PHP-server deelt succesvolle Clubee-rangschikkingen maximaal vijf minuten tussen bezoekers. Bij een bronfout wordt de laatst succesvolle stand (ten hoogste 24 uur oud) met een expliciete waarschuwing getoond. Zolang de pagina zichtbaar blijft, herhaalt ze dit elke 15 minuten. Op verborgen tabbladen wordt het verversen gepauzeerd. Er zijn geen vaste JSON-standen op de website. Alleen een private tijdelijke servercache wordt gebruikt; de API geeft een dynamisch JSON-antwoord terug.

## Installatie

Upload `standings.html`, `standings.css`, `api.php`, `clubee.php` en `config.php` samen naar een map `ranking` op webhosting met PHP 8.0+ en cURL. Plaats `team-names.js`, `clubee.php` en `server-cache.php` in de bovenliggende Handbal-Live-map, zoals in de repository. De server moet uitgaande HTTPS-verzoeken naar `www.clubee.com` toestaan. GitHub Pages kan de PHP-bestanden niet uitvoeren.

Open `https://JOUW-DOMEIN/ranking/standings.html?league=Heren1&title=1ste%20Nationale&group=1`. De bestaande parameters `league`, `title` en `group` blijven ondersteund. Optioneel kan `season=220` worden toegevoegd. Zonder die parameter wordt het seizoen uit `config.php` gebruikt. Controleer dat seizoen bij een seizoenswissel; deze configuratie staat op seizoen 220 (2026/2027).

Vervang pas na een geslaagde test de iframe-URL op jullie site door de URL op deze PHP-hosting. De bestaande GitHub Pages-versie blijft tot die omschakeling werken met de opgeslagen JSON-bestanden. Schakel Fastcron pas uit als alle iframes overgezet zijn.

## Gedrag

- `Opgehaald bij Clubee` is het tijdstip van de geslaagde aanvraag, geen garantie over het laatste wijzigingstijdstip bij Clubee.
- Bij een fout verschijnt een melding; een oude stand wordt niet als actueel getoond.
- Lege klassementen, meerdere poules en nulwaarden worden ondersteund.
- Geen authenticatiegegevens nodig: alleen openbare Clubee-pagina's worden gelezen.
- Er is geen willekeurige URL-proxy: alleen de ploegen in `config.php` zijn toegestaan.

Dit is een tweede versie naast de bestaande publicatie. De actieve site wordt pas omgeschakeld nadat de PHP-hosting en de nieuwe URL bekend zijn.
