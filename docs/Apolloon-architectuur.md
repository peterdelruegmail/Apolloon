# Apolloon Spurs — technische architectuur

> Markdown-versie van [Apolloon-architectuur.pdf](Apolloon-architectuur.pdf).
> Oorspronkelijke momentopname: 22 december 2026, GitHub main `74fcb08`.
> De korte actualisatie onderaan vermeldt de veranderingen tot `7987c0b` (29 december 2026).

## 1. Hoe alles samenwerkt

De drie programma's gebruiken dezelfde wedstrijdbasis, maar draaien op verschillende plaatsen.

```mermaid
flowchart TD
    C["Clubee / Handball Belgium<br/>Kalender, ranking, wedstrijdblad<br/>JSON: scores en details"]
    T["Twizzit<br/>iCalendar-export"]
    C --> W["Handbal Live<br/>PHP-webhosting<br/>Kalender- en scorecache"]
    C --> S["Slideshow Windows<br/>Python / Tkinter (v16)<br/>5 min kalendercache"]
    C --> A["Wedstrijdcontrole<br/>GitHub Actions / Python"]
    T --> A
    F["FastCron<br/>Donderdag 05:56"] --> A
    W --> B["Browser / clubwebsite<br/>Wedstrijden, scorebord, ticker,<br/>wedstrijdblad en ranking"]
    S --> P["Scherm / beamer<br/>Lokale afbeeldingen, uitslagen,<br/>tekstticker en instellingen"]
    A --> R["Rapport HTML + TXT<br/>GitHub Actions-artifact"]
    A --> M["Gmail SMTP<br/>Bestemmelingen"]
```

| Onderdeel | Omgeving | Functie |
|---|---|---|
| Handbal Live | PHP-webhosting | Clubee lezen, filteren, server-side HTML genereren; kalender- en scorecache |
| Slideshow | Windows-pc in de sporthal | Lokale slides, bovenste uitslagenticker met optionele logo's, onderste tekstticker |
| Wedstrijdcontrole | GitHub Actions / Python | Clubee met Twizzit vergelijken; datum, uur, zaal en ontbrekende wedstrijden rapporteren |

Handbal Live biedt een clubkeuze, scorebord met afzonderlijke opties voor volledig scherm en scherm aanhouden, een ticker die om de 120 seconden ververst, wedstrijdbladen en actuele rangschikkingen.

De vergelijking is alleen-lezen: ze wijzigt niets in Clubee of Twizzit.

## 2. Broncode, publicatie en tests

```mermaid
flowchart TD
    G["GitHub main<br/>Broncode, documentatie en tests"]
    G --> W["Publish Handbal Live<br/>GitHub Actions"]
    W --> H["FTP naar PHP-webhosting<br/>Bij relevante wijzigingen op main"]
    G --> S["PyInstaller<br/>Windows-build"]
    S --> R["GitHub Releases<br/>Slideshow v16 EXE"]
    R --> P["Windows-pc<br/>Eigen instellingen blijven lokaal"]
    G --> C["Wekelijkse wedstrijdcontrole"]
    F["FastCron"] -->|workflow_dispatch| C
    C --> A["Rapport / mail optioneel<br/>Pushtest zonder mail"]
```

De Windows-release bevat de executable; gebruikers behouden hun lokale `settings.ini`, afbeeldingen en andere instellingen. De wekelijkse wedstrijdcontrole publiceert **niet** naar de website: dit gebeurt uitsluitend via de afzonderlijke publicatieworkflow.

## 3. Van codebestand naar functie

### 3.1. Handbal Live (PHP, HTML, CSS en JavaScript)

Map: [`programmas/handbal-live/`](../programmas/handbal-live/).

```mermaid
flowchart LR
    I["index.html + index.js"] --> V["view.php + server-view.php"]
    V --> D["club-ticker-data.php"]
    V --> E["competition-data.php<br/>competition-menu.php"]
    T["ticker.html + ticker.js"] --> TV["view.php?view=ticker"]
    TV --> D
    SC["score.html<br/>score-wake-lock.js"] --> M["match.php"]
    M --> C["clubee.php"]
    WB["wedstrijdblad.html + .js"] --> WD["wedstrijdblad-data.php"]
    WD --> WP["wedstrijdblad-parser.php"]
    WD --> CB["Clubee gamesheet / lineup<br/>Aanvullende scènegegevens"]
    E --> C
    D --> C
    C --> B["Clubee-pagina's en JSON-API"]
    CB --> B
```

| Bestanden | Verantwoordelijkheid |
|---|---|
| `index.html`, `index.js` | Wedstrijdenoverzicht, clubkeuze, periode, verversing |
| `view.php`, `server-view.php` | Server-side weergave van overzicht en ticker |
| `competition-data.php`, `competition-menu.php` | Competities uitlezen, wedstrijdfiltering en brongegevens |
| `club-ticker-data.php` | Gedeelde kalender- en live-scorecache voor de club |
| `ticker.html`, `ticker.js` | Scrollende ticker |
| `score.html`, `score-wake-lock.js` | Scorebord, fullscreen en scherm aanhouden |
| `match.php`, `clubee.php` | Matchdetails, score, Clubee-scène en fallback op webpagina |
| `wedstrijdblad.html`, `wedstrijdblad.js` | Wedstrijdblad, spelers, gebeurtenissen en afdrukweergave |
| `wedstrijdblad-data.php`, `wedstrijdblad-parser.php` | Gamesheet, lineup en aanvullende scènegegevens verwerken |

### 3.2. Ranking

```mermaid
flowchart LR
    G["docs/standings.html<br/>GitHub Pages"] -->|redirect| H["ranking/standings.html<br/>15 min refresh zolang zichtbaar"]
    H --> A["ranking/api.php"]
    A --> P["ranking/clubee.php"]
    P --> C["Clubee<br/>actuele rangschikking"]
```

De ranking haalt de stand dynamisch op. Er worden geen aparte JSON-bestanden met rangschikkingen op schijf bewaard; er is geen FastCron-taak nodig voor rangschikkingen.

### 3.3. Windows-slideshow

Map: [`programmas/slideshow-livescores/`](../programmas/slideshow-livescores/).

| Bestanden | Verantwoordelijkheid |
|---|---|
| `slideshow.py` | Tkinter-interface, slides, lokale instellingen |
| `livescores.py` | Clubee, kalendercache, scores en logo's |
| `scrolling_ticker.py` | Tekst- en scoreanimatie |
| `club_names.py` | Naamnormalisatie en keuze van club |
| `date_controls.py`, `competitions.json` | Datuminstellingen en competitiekeuze |
| `settings.ini` | Lokale configuratie |

### 3.4. Automatisering

Map: [`.github/workflows/`](../.github/workflows/) en [`.github/scripts/`](../.github/scripts/).

| Workflow | Aanroepen en verwerking |
|---|---|
| `check-match-calendar.yml` | `guard_match_calendar.py` → `check_match_calendar.py` → HTML/TXT + optionele SMTP-mail |
| `publish-handbal-live.yml` | `test_publish.py` en publicatiesafeguards → `publish_handbal_live.py` → FTP → livecontrole |

Regressietests zijn aanwezig voor Python, PHP en JavaScript.

## 4. Actualisatie sinds de originele PDF

De PDF vermeldt wedstrijdcontrole **v1.2.0**. De stand van main op 29 december 2026 is:

- Wedstrijdcontrole **v1.3.1**: de zaal wordt bij uitwedstrijden niet meer vergeleken; de bekende adresvarianten van Sportcentrum Mimosa gelden als dezelfde zaal.
- Wedstrijdblad: verlengingen en strafworpen worden verwerkt. Bij gelijke speeltijd wordt de Clubee-actie-ID gebruikt; cumulatieve tussenstanden en een tussenstand na tien strafworpen worden getoond als de bronvolgorde het toelaat.
- Publish Handbal Live: controle vóór upload of gewijzigde JavaScript/CSS-bestanden een nieuwe versie krijgen; controle na publicatie van live bestanden en cacheheaders. De afzonderlijke publicatieworkflow verzorgt FTP.
- Windows-slideshow: release **v16**; instellingen en bestanden blijven lokaal.

Bron: [Apolloon op GitHub](https://github.com/peterdelruegmail/Apolloon/tree/7987c0bf0570bf758ff63a5521a03a9364581800).
