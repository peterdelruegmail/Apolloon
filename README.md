# Apolloon Spurs

## Handbal Live

- [Wedstrijden en scores](https://apolloon-spurs.be/Handbal-Live/): kies een competitie of alle wedstrijden van onze club. Vanuit het overzicht open je het wedstrijdblad of het scorebord.
- Op het scorebord kun je **Volledig scherm** en **Scherm aanhouden** afzonderlijk inschakelen.
- De [wedstrijdticker](https://apolloon-spurs.be/Handbal-Live/ticker.html) toont ploeglogo’s en haalt de stand bij het openen en daarna om de 120 seconden op.
- [Broncode en documentatie](programmas/) voor Handbal Live en de Windows-slideshow.

## Slideshow voor Windows

[Download Slideshow v19](https://github.com/peterdelruegmail/Apolloon/releases/tag/slideshow-v19). De kleuren van de uitslagenticker stel je nu rechtstreeks in het instellingenvenster in. De bovenste uitslagenticker kan ploeglogo’s tonen met extra ruimte naast de ploegnamen; je zet die aan of uit met **Ploeglogo’s tonen**. Bij een update vervang je alleen `Slideshow-livescores.exe`. Bewaar je eigen `settings.ini`, `competitions.json` en afbeeldingen.

## Rangschikkingen en wedstrijdcontrole

- [Live rangschikkingen](programmas/handbal-live/ranking/): instellingen en onderhoud voor de PHP-hosting. Er zijn geen opgeslagen JSON-standen of aparte FastCron-taken voor de rangschikkingen meer nodig.
- De [oude rankinglink](https://peterdelruegmail.github.io/Apolloon/standings.html?league=Heren1&title=1ste%20Nationale&group=1) blijft werken: GitHub Pages stuurt door naar de live ranking met behoud van de parameters.
- De [wekelijkse wedstrijdcontrole](.github/WEDSTRIJDCONTROLE.md) vergelijkt Clubee met Twizzit. Die staat los van de rangschikkingen en gebruikt wel FastCron.
