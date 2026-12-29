# PHP-beveiligingscontrole

CodeQL ondersteunt PHP niet. De afzonderlijke workflow [PHP Security Scan](workflows/php-security-scan.yml) vult CodeQL daarom aan met:

- **PHP 8.3:** syntaxcontrole van alle PHP-bestanden in Git en uitvoering van alle bestaande PHP-regressietests in `.github/tests`.
- **Semgrep Community Edition:** statische analyse van de PHP-programmacode onder `programmas/`, met de onderhouden `p/php`-regels. De workflow controleert dat alle door Git gevolgde PHP-programmabestanden daadwerkelijk gescand zijn. Semgrep draait met telemetrie uit en zonder Semgrep-account of API-sleutel.
- **GitHub Code scanning:** de scanresultaten (SARIF) zijn zichtbaar bij [Security and quality → Code scanning](https://github.com/peterdelruegmail/Apolloon/security/code-scanning), filter op Semgrep. De uitvoeringslogs, het aantal gescande bestanden en de meldingen zijn ook terug te vinden bij Actions → PHP Security Scan.

## Wanneer?

- Bij relevante pushes naar `main` en `codex/**`.
- Bij pull requests naar `main`.
- Wekelijks op maandag om 03:23 UTC (04:23 Belgische wintertijd, 05:23 zomertijd).
- Handmatig via Run workflow zodra de workflow op de standaardbranch staat.

De workflow test en analyseert uitsluitend; geen publicatie, mailverzending of productiegeheimen. Alleen de SARIF-job heeft schrijfrechten voor beveiligingsmeldingen. Syntax-, test- en scanuitvoeringsfouten doen de workflow falen. Beveiligingsmeldingen worden aanvankelijk gerapporteerd zonder de workflow te blokkeren, zodat ze eerst beoordeeld kunnen worden. Geen meldingen is niet hetzelfde als een bewijs van volledige veiligheid: Semgrep CE analyseert niet alle gegevensstromen over bestandsgrenzen heen en de regels worden door de registry onderhouden. Herzie de versiepin van de scanner periodiek.
