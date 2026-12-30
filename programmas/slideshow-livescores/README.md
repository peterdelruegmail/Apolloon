# Slideshow met livescores

Onder **Wedstrijden en periode → Wedstrijden van** kies je tussen:

- **Alle matchen van onze club** toont heren, dames, jeugd en bekers, thuis en uit, voor de club die je bij **Onze club** kiest.
- **Een bepaalde reeks** toont alle wedstrijden van die reeks. Wedstrijden staan op datum en uur.

Voor beide keuzes geldt het ingestelde datumbereik, inclusief de einddatum.
Klik op **Opslaan** of **Opslaan en starten** om je keuze vast te leggen in `settings.ini`.
De 79 clubnamen uit Handbal Live zijn in de executable ingebouwd. Bij bestaande Apolloon-instellingen wordt HBC Apolloon Spurs automatisch geselecteerd.

In de clubdropdown verschijnt deze club als **Apolloon Spurs**, alfabetisch onder A.
De opgeslagen naam blijft **HBC Apolloon Spurs**, zodat bestaande instellingen en
de wedstrijdselectie blijven werken. Voor deze aanpassing zijn geen nieuwe bibliotheken nodig.

De clubkeuze doorzoekt de openbare Clubee-competities van het standaardseizoen.
Dubbele wedstrijdnummers verschijnen één keer. De kalender wordt vijf minuten
bewaard; scores worden bij elke ingestelde controle opnieuw opgehaald.
Een mislukte reekscontrole geeft een foutmelding, zodat een onvolledige kalender
niet ongemerkt als volledig wordt getoond. De eerste clubcontrole kan langer duren.

## Presentatie en tickers

Het instellingenvenster heeft drie omlijnde delen: **Presentatie**, **Opties voor ticker** en **Opties voor uitslagenticker**.

Onder **Presentatie** staat **Volledige slide tonen tussen zichtbare tickers**.
Deze optie staat standaard aan, ook bij bestaande instellingen. Alleen zichtbare
balken nemen ruimte in: de uitslagenticker bovenaan en de tekstticker onderaan.
De volledige afbeelding wordt met behoud van de beeldverhouding vergroot of
verkleind naar de resterende ruimte, zonder afsnijden. Er kunnen zwarte randen
naast of boven en onder de afbeelding verschijnen. Na het wijzigen van de
balkhoogtes, zichtbaarheid of venstergrootte wordt de afbeelding opnieuw geschaald.

Met deze optie aan is **Beeldvulling** uitgeschakeld. Uitvinken maakt de bestaande
keuze tussen `contain` (volledig beeld, zonder vergroten) en `cover` (ruimte vullen,
met mogelijk afsnijden) weer beschikbaar. De opgeslagen sleutel is
`Slideshow.FitBetweenTickers`; bestaande instellingen en afbeeldingen blijven bruikbaar.

De optie om wedstrijden van de gekozen club bovenaan te zetten is verwijderd.
Oude `ClubFirst`-instellingen worden genegeerd en verdwijnen bij opslaan.

## Starten vanuit Python op Windows

Installeer Python met Tcl/Tk-ondersteuning. Voer in deze map uit:

```powershell
py -m pip install -r requirements.txt
py slideshow.py
```

Maak een map `Images` met afbeeldingen, of kies je eigen afbeeldingsmap in het instellingenvenster. Pas competitie en datums aan voor gebruik. `settings.ini` bevat voorbeeldinstellingen; het persoonlijke Google Drive-pad is vervangen door `Images`.

Zie ook `LEESMIJ.txt` voor de uitgebreide bediening. De aanvullende clubkeuze staat hierboven beschreven.

## Zelf een Windows-exe bouwen

```powershell
py -m pip install -r requirements.txt -r build-requirements.txt
py -m PyInstaller --onefile --windowed --name Slideshow-livescores slideshow.py
```

Kopieer `competitions.json` en `settings.ini` naast de exe in de map `dist`. Plaats daar ook de afbeeldingsmap of kies je eigen map via de instellingen.

## Uitslagenticker

Stel onder **Opties voor uitslagenticker** de **Tekstkleur** en **Achtergrondkleur**
in met de kleurkiezer of een geldige kleurcode. De twee balken behouden elk hun
eigen kleuren in `settings.ini` (`LiveScores` en `Ticker`). Bij gesloten
competitie- en clubkeuzelijsten scrolt het muiswiel door het instellingenvenster,
zonder de selectie te wijzigen. Open de keuzelijst om door de opties te scrollen
en selecteer vervolgens de gewenste waarde.


De uitslagenticker tekent alleen de zichtbare korte tekststukken. Dit voorkomt
het stilvallen van lange lijsten met alle Apolloon-wedstrijden wanneer Windows
een ver naar links verschoven tekst niet meer correct tekent. De volledige
wedstrijdlijst blijft behouden. Letterbreedtes worden alleen bij gewijzigde
tekst of letterinstellingen opnieuw berekend.

Bij HBC Apolloon Spurs vervalt ook het voorvoegsel HBC, inclusief bij jeugdploegen.

Ploegnamen worden in de ticker getoond zonder de laatste afsluitende
haakjesgroep, bijvoorbeeld Apolloon Spurs (M) wordt Apolloon Spurs.

## Uitslagen en planning

Een uitslag verschijnt alleen als Clubee beide scores doorgeeft. Een ontbrekende
score wordt niet meer door nul vervangen; een expliciete 0-0 blijft zichtbaar.
Bij een verplaatsing neemt de ticker datum en uur samen over uit de wedstrijdbron.
Wedstrijden die daardoor buiten de gekozen periode vallen, verdwijnen uit de lijst.
Ochtendwedstrijden staan ook bij een uur zonder voorloopnul in de juiste volgorde.

## Bijwerken

Download de nieuwste executable via de releaselink in de README van de repository.
Vervang alleen Slideshow-livescores.exe. Bewaar je eigen settings.ini,
competitions.json en afbeeldingen.


## Ploeglogo’s in de uitslagenticker

De bovenste ticker gebruikt kleine Clubee-logo’s: het thuislogo staat na de
thuisploeg, het uitlogo vóór de uitploeg. Als een logo ontbreekt blijft de
ploegnaam leesbaar. Met **Ploeglogo’s tonen** zet je de afbeeldingen aan of uit.
Vanaf v19 krijgt elk daadwerkelijk getoond logo een extra spatie, geschaald met het
lettertype. Ontbrekende of uitgeschakelde logo’s voegen geen extra ruimte toe.
De logohoogte volgt de gemeten hoogte van het lettertype, inclusief Windows-schaling.
Bij een andere lettergrootte worden de logo’s opnieuw geschaald met behoud van hun beeldverhouding.
Uitgeschakeld worden de logobestanden niet opgehaald. De onderste tekstticker en het ingestelde verversingsinterval
blijven ongewijzigd. Bewaar bij een update je eigen `settings.ini` en afbeeldingen.

## Windows-build in GitHub Actions

De workflow **Build Slideshow Windows** draait op een Windows-runner en test de
broncode, controleert de bibliotheken en bouwt de executable met PyInstaller.
Daarna test hij de verpakte executable zelf zonder een internetverbinding of
persoonlijke instellingen te gebruiken. De ZIP bevat alleen de executable en
de voorbeeldbestanden `settings.ini`, `competitions.json` en `LEESMIJ.txt`.

Bij relevante pushes en pull requests ontstaat een downloadbaar testpakket
onder Actions. Voor een release verhoog je `VERSION` (een geheel getal), werk
je `RELEASE-NOTES.md`, de downloadlinks en `LEESMIJ.txt` bij. Publiceer bewust:

- Handmatig via Run workflow op `main`, met `publish_release` aangevinkt.
- Voor een geteste taakbranch: `codex/slideshow-release-vN` waarbij de
  publicatiecommit exact als boodschap `Release slideshow-vN` heeft. De
  workflow controleert dat `N` gelijk is aan `VERSION`, bouwt en test eerst,
  en maakt alleen een nieuwe release aan als die tag nog niet bestaat.

Een gewone build of pull request schrijft geen releases. De publicatiejob
gebruikt de bestanden uit dezelfde geslaagde build en verifieert de inhoud,
versie, broncommit en SHA-256-controlesommen. De uitvoerbare versie en ZIP
worden samen gepubliceerd met de tag `slideshow-vN`. Er zijn geen aparte
GitHub-tokens, Gmail- of FTP-geheimen nodig.
