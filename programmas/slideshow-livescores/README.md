# Slideshow met livescores

Onder **Wedstrijden en periode → Wedstrijden van** kies je tussen:

- **Alle matchen van onze club** toont heren, dames, jeugd en bekers, thuis en uit, voor de club die je bij **Onze club** kiest.
- **Een bepaalde reeks** toont alle wedstrijden van die reeks. Met **Wedstrijden van onze club bovenaan** geef je de gekozen club voorrang in de ticker.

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
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --name Slideshow-livescores slideshow.py
```

Kopieer `competitions.json` en `settings.ini` naast de exe in de map `dist`. Plaats daar ook de afbeeldingsmap of kies je eigen map via de instellingen.

## Herstel lange uitslagenticker (v8)

De uitslagenticker tekent alleen de zichtbare korte tekststukken. Dit voorkomt
het stilvallen van lange lijsten met alle Apolloon-wedstrijden wanneer Windows
een ver naar links verschoven tekst niet meer correct tekent. De volledige
wedstrijdlijst blijft behouden. Letterbreedtes worden alleen bij gewijzigde
tekst of letterinstellingen opnieuw berekend.

Werk bij door de nieuwe executable te vervangen, of pak het v8-pakket uit in
een nieuwe map en kopieer je bestaande settings.ini ernaartoe. Bewaar je eigen
afbeeldingen en competitions.json. De bestaande Python-bibliotheken in
requirements.txt volstaan; er zijn geen extra bibliotheken nodig.

Bij HBC Apolloon Spurs vervalt ook het voorvoegsel HBC, inclusief bij jeugdploegen.

Ploegnamen worden in de ticker getoond zonder de laatste afsluitende
haakjesgroep, bijvoorbeeld Apolloon Spurs (M) wordt Apolloon Spurs.

## Betrouwbaarheid uitslagen en planning (v10)

Een uitslag verschijnt alleen als Clubee beide scores doorgeeft. Een ontbrekende
score wordt niet meer door nul vervangen; een expliciete 0-0 blijft zichtbaar.
Bij een verplaatsing neemt de ticker datum en uur samen over uit de wedstrijdbron.
Wedstrijden die daardoor buiten de gekozen periode vallen, verdwijnen uit de lijst.
Ochtendwedstrijden staan ook bij een uur zonder voorloopnul in de juiste volgorde.

Vervang voor deze update de executable. Je bestaande settings.ini,
competitions.json en afbeeldingen kunnen blijven staan. De bestaande bibliotheken
in requirements.txt volstaan; er zijn geen extra afhankelijkheden.


## Ploeglogo’s in de uitslagenticker

De bovenste ticker gebruikt kleine Clubee-logo’s: het thuislogo staat na de
thuisploeg, het uitlogo vóór de uitploeg. Als een logo ontbreekt blijft de
ploegnaam leesbaar. Met **Ploeglogo’s tonen** zet je de afbeeldingen aan of uit.
Uitgeschakeld worden de logobestanden niet opgehaald. De onderste tekstticker en het ingestelde verversingsinterval
blijven ongewijzigd. Bewaar bij een update je eigen `settings.ini` en afbeeldingen.
