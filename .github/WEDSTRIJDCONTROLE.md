# Wekelijkse wedstrijdcontrole

FastCron start de workflow iedere donderdag om 05:56 uur in Europe/Brussels via
`workflow_dispatch` op `main`, met `send_email: true`. De workflow vergelijkt de
komende Apolloon-wedstrijden uit het huidige openbare Clubee-seizoen met de
openbare Twizzit-wedstrijdexport. Zomer- en wintertijd volgen de ingestelde tijdzone.

De automatische GitHub-planning om 05:56 en de inhaalcontrole om 08:47 zijn
uitgeschakeld: FastCron verzorgt de wekelijkse start. De workflow blijft actief
voor FastCron, handmatige starts en controles bij codewijzigingen. Een pushtest
verstuurt geen e-mail. Handmatige starts met e-mail en herhaalde FastCron-aanvragen
kunnen wel extra rapporten versturen; start daarom geen tweede aanvraag wanneer
de controle al loopt of het rapport al verzonden is.

Afzender en ontvanger zijn instelbaar met MAIL_FROM en MAIL_TO.
De controle verandert niets in Clubee of Twizzit.

## Versie herkennen

De wedstrijdcontrole heeft een eigen versienummer, los van de slideshow.
De huidige versie is **1.3.1**: Sportcentrum Mimosa Kortrijk wordt ook met het
Mimosalaan-adres als dezelfde zaal herkend. Zaalverschillen worden alleen bij
thuiswedstrijden gecontroleerd. De afwijkingen staan in één chronologische lijst, met Clubee en
Twizzit naast elkaar in de e-mail en het HTML-rapport. Het onderwerp van iedere e-mail eindigt
op `- v1.3.1`; bovenaan het rapport in de mail, `rapport.txt` en `rapport.html`
staat dezelfde versie. Dit geldt ook voor een onvolledige controle.
Op GitHub staat daarnaast de broncodecommit in het rapport, zodat de exacte
uitgevoerde code terug te vinden is.

`VERSION` bovenaan `.github/scripts/check_match_calendar.py` is de centrale
versie-instelling. Verhoog die bij iedere wijziging aan de werking of rapportage:
bijvoorbeeld `1.0.1` voor een foutcorrectie en `1.1.0` voor nieuwe functionaliteit.
Werk deze uitleg dan ook bij. Met de optie `--version` kun je de versie opvragen
zonder kalenders op te halen of mail te versturen.

## E-mail instellen

Stel bij GitHub > Settings > Secrets and variables > Actions > Variables de
repositoryvariabelen in (tabblad Variables, knop New repository variable):

- MAIL_FROM: het Gmail-adres waarmee je verstuurt, bijvoorbeeld peter.delrue@gmail.com.
- MAIL_TO: het adres dat het wekelijkse rapport moet ontvangen.

Directe link: https://github.com/peterdelruegmail/Apolloon/settings/variables/actions .
Je kunt beide adressen daar later wijzigen zonder code te bewerken. Als een
variabele ontbreekt of leeg is, gebruikt het programma voor dat adres
peter.delrue@gmail.com. De afzender blijft onafhankelijk van de ontvanger.
Het Gmail-appwachtwoord moet altijd bij MAIL_FROM horen.

1. Maak voor het verzendaccount een Gmail-appwachtwoord:
   https://myaccount.google.com/apppasswords . Hiervoor is tweestapsverificatie nodig.
   Zie https://support.google.com/mail/answer/185833 .
2. Open https://github.com/peterdelruegmail/Apolloon/settings/secrets/actions/new
   en sla het appwachtwoord op als repository secret GMAIL_APP_PASSWORD.
3. Stel MAIL_FROM en MAIL_TO in zoals hierboven beschreven.
4. Start een handmatige uitvoering met e-mail ingeschakeld en controleer de inbox.

Verzending loopt via smtp.gmail.com:587 met STARTTLS. Zet wachtwoorden nooit in
broncode of chat. Zonder GMAIL_APP_PASSWORD mislukt verzending met een duidelijke
melding. Een ontbrekende mailconfiguratie wordt nooit als verzonden gemeld.

De workflow staat in .github/workflows/check-match-calendar.yml. De planning werkt
vanaf de standaardbranch main. Pushes testen en maken een rapport zonder e-mail.
Via Actions > Wekelijkse wedstrijdcontrole > Run workflow kan een handmatige test
worden gestart. Alleen met het vakje voor e-mail aangevinkt wordt dan mail verstuurd.
Na succesvolle SMTP-overdracht moet ontvangst nog in de inbox worden gecontroleerd.

## Rapport en beperkingen

Elke uitvoering bewaart rapport.txt en rapport.html als workflowartifact
wedstrijdcontrole gedurende 30 dagen, ook wanneer ophalen of verzenden mislukt.
Ook zonder verschillen wordt bij een geplande uitvoering een rapport verstuurd.
De e-mail bevat zowel HTML als platte tekst. De tabel markeert afwijkende datums,
uren en locaties (alleen bij thuiswedstrijden), en benoemt welke bron geen kandidaat geeft. Een onzekere
koppeling krijgt een aparte melding. Bij een datumverschil bepaalt de vroegste
bekende datum en tijd uit beide bronnen de positie in de lijst.
Een onvolledige broncontrole krijgt een duidelijke foutmelding en een mislukte
workflowstatus; het gedeeltelijke rapport wordt wel per e-mail aangeboden als SMTP werkt.

De vergelijking gebruikt ploeg, thuis/uit, genormaliseerde tegenstander en datum.
Unieke overeenkomsten op dezelfde datum krijgen eerst voorrang. Daarna wordt
een wedstrijd met een andere datum alleen gekoppeld als die in beide bronnen
nog uniek is; het rapport vermeldt dan een mogelijke verplaatsing.
Bij meerdere kandidaten wordt geen keuze gegokt, ook niet als meerdere
Clubee-wedstrijden dezelfde Twizzit-activiteit opeisen. Twizzit-activiteiten zonder
koppeling kunnen ook tornooien, oefenwedstrijden of samengestelde activiteiten zijn.
De twee U12-ploegen kunnen bij gelijknamige tegenstanders handmatige controle vragen.

Locaties worden alleen bij thuiswedstrijden vergeleken als beide bronnen er een
vermelden; afwijkende zaalnamen worden ter controle gemeld. De schrijfwijzen
**Sportcentrum Mimosa Kortrijk** en **Sportcentrum Mimosa - Mimosalaan, 8500 Kortrijk, Belgium**
gelden als dezelfde zaal; het adresverschil leidt niet tot een melding. Bij uitwedstrijden
worden zaalverschillen genegeerd, maar de locatie blijft informatief zichtbaar
als de wedstrijd om een andere reden in het rapport staat. Deze controle bewijst
niet dat alle zalen overeenkomen. Clubee geeft in de API een UTC-suffix, terwijl de zichtbare kalender
hetzelfde uur zonder omzetting toont. Het rapport volgt daarom het zichtbare
Clubee-uur. Twizzit UTC-tijden worden wel naar Europe/Brussels omgerekend.

De Clubee-competitielijst wordt elke keer opnieuw opgehaald. Wijzigingen in HTML,
de openbare kalenderlink, clubnamen of ploegnamen kunnen aanpassing vereisen.
Een seizoen zonder herkenbare Apolloon-wedstrijden wordt als fout gemeld.
Er worden geen Twizzit-beschrijvingen met interne opmerkingen in het rapport overgenomen.

## Ophalen en snelheid

Twizzit en het Clubee-menu worden tegelijk opgehaald. Zodra een competitiepagina
binnen is, kunnen de bijbehorende wedstrijddetails starten, ook als andere
competitiepagina's nog onderweg zijn. Er lopen maximaal vijf verzoeken tegelijk
en ieder uniek wedstrijdnummer wordt eenmaal gecontroleerd. Ook oude wedstrijden
blijven detailcontrole krijgen, zodat een verplaatsing naar de toekomst wordt gevonden.

Voor het vergelijken worden indexen per ploeg, tegenstander, thuis/uit en datum
opgebouwd; de volledige Twizzit-lijst wordt niet voor iedere wedstrijd opnieuw doorzocht.
Tijdelijke netwerkfouten krijgen maximaal drie pogingen. Permanente HTTP-fouten,
ongeldige UTF-8 en antwoorden groter dan 12 MB worden direct als bronfout gemeld.
Een te groot antwoord wordt nooit afgekapt als volledige kalender gebruikt.

Bij een push naar een `codex/`-taakbranch die de kalendercode, kalendertests,
rapportopmaak of workflow wijzigt, lopen dezelfde controles zonder e-mail.

## Lokaal controleren

Python 3.11 of nieuwer, zonder extra bibliotheken op Linux:

    python3 -m unittest discover -s .github/scripts -p 'test*calendar*.py'
    python3 .github/scripts/check_match_calendar.py --output /tmp/wedstrijdcontrole

Op Windows kan het Python-pakket tzdata nodig zijn voor Europe/Brussels.
De opdracht zonder --send-email verstuurt niets. Het programma leest MAIL_FROM
en MAIL_TO ook bij lokaal gebruik uit de omgevingsvariabelen.
Met --recipient kan de ontvanger voor een enkele uitvoering worden overschreven.
