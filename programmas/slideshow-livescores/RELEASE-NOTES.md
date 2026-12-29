## Slideshow v17 – beveiligingsupdate

- Pillow bijgewerkt van 12.3.0 naar 13.0.0. Dit verhelpt bekende kwetsbaarheden in de afbeeldingsbibliotheek; de overige functionaliteit blijft behouden.
- Lokale slides worden vóór conversie gecontroleerd op ondersteund afbeeldingsformaat (JPEG, PNG, BMP of WebP), bestandsgrootte (maximaal 128 MiB) en afmetingen (maximaal 40 miljoen pixels). Onleesbare en te grote afbeeldingen worden gemeld zonder de slideshow te stoppen.
- Ook de ploeglogo's worden uitsluitend in bekende rasterformaten gelezen. De bestaande grenzen voor logobestanden en pixels blijven van toepassing.
- Permanente Windows-buildworkflow met gepinde bouwversies, automatische regressietests en een rooktest van de verpakte executable.

**Bijwerken:** vervang alleen `Slideshow-livescores.exe`. Bewaar je eigen `settings.ini`, `competitions.json` en afbeeldingen. Nieuw installeren kan met de volledige ZIP; Python installeren is niet nodig.

**Beperkingen:** de geautomatiseerde Windows-tests en rooktest zijn geen praktijktest met de fysieke schermen van de sporthal. De afhankelijkheidscontrole meldt nog één openbaar gemelde kwetsbaarheid zonder beschikbare fix (CVE-2026-137940, ImageMath); de slideshow gebruikt ImageMath niet. Een beveiligingsupdate garandeert geen volledige veiligheid.
