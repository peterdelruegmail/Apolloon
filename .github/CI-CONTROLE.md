# Algemene Apolloon CI-controle

De workflow **Apolloon CI** draait op elke pull request naar main, ook bij
wijzigingen aan documentatie. Hij draait ook bij pushes naar main en
`codex/**`, en kan handmatig gestart worden. Er zijn geen productiegeheimen,
SMTP-aanmeldingen, FTP-verbindingen, live publicaties of releases.

De workflow controleert:

- Alle Python-tests in `.github/scripts` (wedstrijdvergelijking, rapportage,
  planning, publicatie en assetversies).
- Alle PHP-regressietests en PHP-syntax met PHP 8.3.
- Alle JavaScript-regressietests, syntax van JavaScript en inline scripts in HTML.
- Lokale Handbal Live-assetverwijzingen en, vóór het mergen, ongewijzigde
  versieparameters bij aangepaste JavaScript- of CSS-bestanden. De versiecontrole
  gebruikt een Git-commit als lokale referentie, niet de productie-FTP-server.
- Alle slideshow-regressietests op een Windows-runner en de runtimebibliotheken.

De laatste job **Apolloon CI - alle tests geslaagd** mislukt wanneer een van
de twee voorgaande jobs mislukt, niet is uitgevoerd of is afgebroken. Na een
succesvolle run op main selecteer je exact deze job bij
Settings → Rulesets → Protect main → Require status checks to pass.
Gebruik geen path-filtered productie- of releaseworkflow als verplichte check.

## Waarom de overige workflows blijven bestaan

| Workflow | Eigen taak naast CI |
|---|---|
| Wekelijkse wedstrijdcontrole | Clubee en Twizzit vergelijken en op aanvraag/FastCron mailen. |
| Publish Handbal Live | Productiepublicatie en verificatie van echte livebestanden en caching. |
| PHP Security Scan | Semgrep-veiligheidsanalyse, rapportage aan GitHub Code scanning en wekelijkse scan. |
| Build Slideshow Windows | Windows-executable bouwen, rooktest, ZIP en expliciete releases. |
| CodeQL, Dependency Graph, Dependabot, Pages | GitHub-beheerde beveiliging en sitehosting. |

Deze workflows zijn aanvullend: hun productiestappen of beveiligingsscans
worden niet vervangen door CI. De dubbele tests bij publicatie en release
blijven bewust behouden als laatste, onafhankelijke controle. CodeQL en Semgrep
melden mogelijke beveiligingsproblemen; CI is geen garantie dat er geen
kwetsbaarheden bestaan en controleert niet het gedrag op een echte browser of
fysiek zaalscherm.
