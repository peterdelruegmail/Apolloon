## Slideshow v19 – ruimte naast ploeglogo’s

- Een extra spatie naast elk zichtbaar ploeglogo in de uitslagenticker, met de grootte van de spatie aangepast aan het tickerlettertype.
- Bij ontbrekende of uitgeschakelde logo’s blijft de tekstweergave onveranderd.
- Alle verbeteringen uit v18 blijven behouden.

**Bijwerken:** vervang alleen `Slideshow-livescores.exe`. Bewaar `settings.ini`, `competitions.json` en afbeeldingen.

**Controles:** Windows-regressietests voor de plaatsing, lettergrootte en ontbrekende logo’s, de v18-instellingen en de gebouwde executable. De fysieke schermen van de sporthal moeten nog ter plaatse worden getest.

## Slideshow v18 – instellingen en kleuren

- Onder **Opties voor uitslagenticker** kunnen tekst- en achtergrondkleur nu afzonderlijk worden gekozen, net zoals bij de tekstticker. De bestaande instellingen worden uit de INI geladen en blijven na opslaan behouden.
- **Algemene opties** heet voortaan **Presentatie**.
- Scrollen over de gesloten competitie- of clubkeuzelijst verandert de waarde niet meer, maar scrolt door het instellingenvenster. Een geopende lijst kan gewoon worden gescrold en een keuze kan worden gemaakt.
- Ongeldige kleuren worden gemeld vóór het opslaan; de bestaande INI blijft in dat geval ongewijzigd.

**Bijwerken:** vervang alleen `Slideshow-livescores.exe`. Bewaar je eigen `settings.ini`, `competitions.json` en afbeeldingen. Nieuw installeren kan met de volledige ZIP; Python installeren is niet nodig.

**Controles:** regressietests voor de twee onafhankelijke kleurkiezers, opslaan en tonen van kleuren, validatie van kleurcodes en muiswielbediening van gesloten en geopende keuzelijsten. De praktijktest op de fysieke schermen van de sporthal en een echte scorewijziging moeten nog ter plaatse gebeuren.
