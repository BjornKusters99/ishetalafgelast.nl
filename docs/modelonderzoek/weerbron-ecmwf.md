# Weerbron ECMWF open data

Onderzoek van 28 december 2026. Het gratis plan van Open-Meteo is alleen voor
niet-commercieel gebruik. Dit rapport toetst of ECMWF open data de
modelinvoer kan leveren. `js/engine.js` is niet gewijzigd en gebruikt nog
Open-Meteo.

## Uitkomst

- ECMWF open data mag commercieel, met naamsvermelding.
- Alle modelinvoer is er voor HRES en alle 51 ensembleleden (run 28-12 00z:
  0 ontbrekende velden, `weerbron-ecmwf/manifest.json`), met **één gat**:
  tot en met 90 uur vooruit dekt de windstoot maar 1 van elke 3 uur.
- Temperatuur, neerslag en bodem komen gemiddeld goed overeen met Open-Meteo's
  kopie van dezelfde run. **Sneeuw en windstoten niet:** op dezelfde run geeft
  het sneeuwverschil op 2-1 bij 6 plaatsen 39 tot 84 punten kansverschil.
- Tegenover wat de site nu toont zijn de verschillen groot: tot 39 punten op
  30-12 en tot ruim 80 punten op 2-1. **Niet zonder meer omzetten.** Welke bron
  dichter bij de werkelijkheid zit, is hiermee niet gemeten.

## Licenties

| Wat | Licentie of voorwaarde | Bron |
|---|---|---|
| ECMWF open data | CC BY 4.0 plus ECMWF Terms of Use; "may be redistributed and used commercially, subject to appropriate attribution" | https://www.ecmwf.int/en/forecasts/datasets/open-data |
| ECMWF-voorwaarden en voorgeschreven tekst | zie hieronder | https://apps.ecmwf.int/datasets/licences/general/ |
| CC BY 4.0 | naam noemen, licentie linken, wijzigingen melden | https://creativecommons.org/licenses/by/4.0/ |
| Open-Meteo gratis API | alleen niet-commercieel; sites met advertenties of abonnementen en promotie gelden als commercieel; vrijwillige donaties mogen | https://open-meteo.com/en/terms |
| `eccodes` (alleen lokaal, voor het decoderen) | Apache 2.0 volgens de pakketmetadata | https://github.com/ecmwf/eccodes-python |

Bij een dienst op deze data hoort zichtbaar (bouw.py zet dit in elk bestand):

> This service is based on data and products of the European Centre for
> Medium-Range Weather Forecasts (ECMWF). Source: www.ecmwf.int. This ECMWF
> data is published under CC BY 4.0,
> https://creativecommons.org/licenses/by/4.0/. ECMWF does not accept any
> liability whatsoever for any error or omission in the data, their
> availability, or for any loss or damage arising from their use.

Plus de melding dat de data bewerkt is (punten uit het rooster, dagwaarden).

Dezelfde pagina zegt dat toegang of levering onder servicekosten en een
serviceovereenkomst kan vallen. Dat gaat over levering door ECMWF, de
downloads hier waren kosteloos.

**Elk verdienplan:** zolang de site één Open-Meteo-aanroep doet, is
advertenties of sponsoring niet toegestaan op het gratis plan.

## Modelinvoer en omzetting

| Invoer in engine.js | ECMWF | Omzetting |
|---|---|---|
| daggemiddelde temperatuur | `2t` | uurlijks geïnterpoleerd, lokale dag |
| dagminimum | `mn2t3` / `mn2t6` | minimum van de stappen |
| dagneerslag | `tp` (opgeteld vanaf de start) | verschil op lokale middernacht |
| windstoot | `10fg` / `10fg3` | maximum, m/s naar km/h |
| bodem 0–7 en 7–28 cm | `sot` laag 1 en 2 | koudste 10–14 uur (door engine.js) |
| sneeuwhoogte | `sd` (waterequivalent) en `rsn` | `sd · 1000 / rsn` |

- HRES op 0,1°, ensemble en controlerun op 0,25°. Lid 0 is de `oper`-run,
  leden 1–50 komen uit `enfo`.
- Per plaats het dichtstbijzijnde landpunt van de vier eromheen.
- Verleden dagen: stappen 3–12 van de laatste 00z- of 12z-run ervoor.

### Wat ontbreekt

**Windstoten.** In de bestanden zelf heeft `10fg` tot en met stap 90 een
bereik van 1 uur (`stepRange` 2-3, 5-6, …), bij stappen van 3 uur. Van stap 93
tot 144 is er `10fg3` en daarna `10fg` over 6 uur, die dekken alles. Er is in de
index geen andere stootparameter (bijvoorbeeld
`20261227/00z/ifs/0p25/oper/…-6h-oper-fc.index`).

Eigen min Open-Meteo op dezelfde run, windstoot in km/h:

| Dag | Dekking volgens manifest | gemiddeld | grootste |
|---|---|---|---|
| 29-12 | 1 van elke 3 uur | −1,44 | −10,6 |
| 30-12 | 1 van elke 3 uur | −1,72 | −8,1 |
| 31-12 | tot stap 90 1 van 3, daarna alles | −1,31 | −10,6 |
| 1-1 | alles | −0,56 | −12,7 |
| 2-1 | alles | −2,53 | −13,1 |

Het grootste verschil valt dus op een dag met volledige dekking. Het gat kan
niet de enige oorzaak zijn; wat er nog meer speelt is niet uitgezocht
(mogelijk het roosterpunt of hoe Open-Meteo uurwaarden maakt).

Los daarvan: op 28-12 verandert de kans gemiddeld 0,5 punt (maximaal 4) als
alleen de stoot uit Open-Meteo's **actuele** `ecmwf_ifs`-bericht komt. Dat is
niet dezelfde run en meet dus niet alleen het gat.

Niet in de modelinvoer, wel door de site gebruikt en hier niet gebouwd: uurweer
rond de aftrap, regenkans, archiefdagen ouder dan 30 dagen en plaats zoeken
(Open-Meteo geocoding).

**Niet met echte data gebouwd:** het ensemble na stap 144 (stappen van 6 uur).
HRES is daarvoor wel gebouwd: run 28-12, speeldag 11-1 (dag 14, tot stap 360),
op 0,25°, 40 plaatsen, geen lege waarden en geen ontbrekende velden.

## Toets op dezelfde run

`toets_run.py`: eigen HRES-bestanden tegen Open-Meteo `ecmwf_ifs`, run 28-12
00z, 40 plaatsen, 29-12 tot en met 2-1 (n = 200). Eigen min Open-Meteo:

| Invoer | gemiddeld | gemiddeld absoluut | grootste |
|---|---|---|---|
| daggemiddelde (°C) | +0,01 | 0,12 | +0,90 |
| minimum (°C) | −0,32 | 0,42 | −1,86 |
| neerslag (mm) | +0,04 | 0,72 | −7,09 |
| windstoot (km/h) | −1,51 | 2,45 | −13,10 |
| bodem 0–7 cm (°C) | +0,09 | 0,19 | +2,31 |
| sneeuw om 10 uur (cm) | +0,03 | 0,10 | −2,00 |

Het minimum is hier lager omdat `mn2t` het minimum binnen de stap is en de
toets het minimum van uurwaarden neemt.

### Sneeuw op dezelfde run

Op 2-1 ligt de sneeuw om 10 uur in 26 (Open-Meteo) tegen 20 (eigen) plaatsen op
of boven 1 cm. Het kleine gemiddelde in de tabel verbergt het gevolg: in zes
plaatsen ligt er bij Open-Meteo 1 à 2 cm en in onze bestanden niets.
`toets_sneeuw.mjs` rekent onze bestanden opnieuw met alleen Open-Meteo's
sneeuwhoogte:

| Plaats | Gras: eigen → met hun sneeuw | Kunstgras: eigen → met hun sneeuw |
|---|---|---|
| Almere | 57 → 96 | 19 → 92 |
| Amersfoort | 49 → 95 | 14 → 91 |
| Breda | 32 → 93 | 9 → 91 |
| Nieuwegein | 37 → 94 | 10 → 91 |
| Tilburg | 30 → 93 | 7 → 91 |
| Utrecht | 47 → 95 | 14 → 91 |

In het 0,1°-rooster (stap 129) is het gekozen punt bij alle zes sneeuwvrij en
ligt in minstens een van de acht buurpunten ruim 2 cm (bij Almere alleen aan de
zuidkant). **Waarschijnlijke oorzaak: de puntkeuze** (dichtstbijzijnde
landpunt, tegen mogelijk een andere keuze bij Open-Meteo). Dat is niet bewezen.
Dit moet eerst uitgezocht zijn.

## Verschil in kans met de huidige bron

"Huidig" is wat engine.js nu ophaalt (Open-Meteo, beste model), gemeten op
28-12 rond 21:00 uur. "Eigen" is de 00z-run van die dag. Een deel van het
verschil komt dus door een ander model en een nieuwere run.

Eigen min huidig, in procentpunten:

| Speeldag | Plaatsen | Gras: gemiddeld / gem. absoluut / grootste | Kunstgras: idem | Ensemble gras: idem |
|---|---|---|---|---|
| 28-12 | 40 | −5,2 / 5,2 / −17 | −1,2 / 1,2 / −4 | −4,3 / 4,4 / −12 |
| 30-12 | 40 | −14,8 / 16,3 / −39 | −4,0 / 4,4 / −13 | −7,1 / 7,4 / −18 |
| 2-1 | 27 | −1,0 / 24,9 / +75 | −2,0 / 33,6 / −86 | −3,5 / 4,3 / −10 |

Voor 2-1 haalde Open-Meteo's uurlimiet 13 van de 40 plaatsen weg.

Waar het vandaan komt:

- **28-12 en 30-12: vooral model en run.** Op 28-12 is het verschil met
  Open-Meteo's eigen ECMWF (`ecmwf_ifs`) gemiddeld −0,8 punt, met de huidige
  bron −5,2. Op 30-12 is het verschil met `ecmwf_ifs` juist +10,4: Open-Meteo's
  actuele bericht had daar gemiddeld 7 mm minder regen, terwijl de regen op 30-12
  op dezelfde run nauwelijks verschilt (gemiddeld −0,06 mm, grootste −3,6).
- **2-1: sneeuw**, mogelijk deels door onze puntkeuze (zie hierboven). De
  vorstlaag schakelt hard bij 1 cm. Van de 27 plaatsen
  staan er 10 aan verschillende kanten van die drempel. Bij gelijke
  sneeuwstand is het verschil op gras gemiddeld 6 punten (max. 18), op
  kunstgras 6 (max. 36).
- **Het ensemblegemiddelde verschilt veel minder** dan de enkele run op 2-1
  (max. 10 tegen 86 punten).

## Zelf draaien

```sh
python3 -m venv .weerbron/venv
.weerbron/venv/bin/pip install eccodes==2.51.0 numpy
.weerbron/venv/bin/python tools/weerbron/bouw.py --datum 2027-01-02
node tools/weerbron/vergelijk.mjs > .weerbron/vergelijk.json
python3 tools/weerbron/toets_run.py
node tools/weerbron/toets_sneeuw.mjs 2027-01-02
```

Speeldagen tot 14 dagen na de run, net als de site. ECMWF bewaart op zijn eigen
portaal maar 2–3 dagen; de toets van oudere runs hangt aan de spiegels.

De bestanden staan in `.weerbron/data/<plaats>/{hres,ens}.json` (buiten git), in
de vorm van Open-Meteo. De bouw voor drie speeldagen tot vijf dagen vooruit
haalde 8,2 GB op en duurde ongeveer een kwartier: de roosters zijn
wereldwijd en per veld, per lid en per stap moet het hele veld binnen. Met
`--geen-ens` is het 1,3 GB. De Google-spiegel is de standaard; de AWS-spiegel
gaf bij het verkennen `SlowDown`.

## Voorstel

1. Nog niet omzetten. Eerst de sneeuwverschillen uitzoeken (puntkeuze), anders
   meet een proef deels onze eigen omzetting. Daarna een paar weken dagelijks
   beide bronnen naast de echte afgelastingen leggen.
2. Voor productie is een plek nodig die dagelijks bouwt en de bestanden
   aanbiedt; de browser kan dit niet zelf.
3. Alternatief zonder eigen bouw: een betaald Open-Meteo-plan
   (https://open-meteo.com/en/pricing; prijs niet nagekeken).

## Kans per plaats

Huidig → eigen, in procenten (verschil). "–" is niet opgehaald door de
uurlimiet. Ruwe cijfers: `weerbron-ecmwf/vergelijk.json`.

<!--tabellen-->

### Gras (HRES)

| Plaats | ma 28-12 | wo 30-12 | za 2-1 |
|---|---|---|---|
| Alkmaar | 11 → 11 (+0) | 35 → 50 (+15) | 49 → 67 (+18) |
| Almelo | 19 → 11 (-8) | 38 → 31 (-7) | 26 → 94 (+68) |
| Almere | 15 → 9 (-6) | 56 → 31 (-25) | 95 → 57 (-38) |
| Amersfoort | 15 → 7 (-8) | 61 → 26 (-35) | 96 → 49 (-47) |
| Amsterdam | 15 → 9 (-6) | 63 → 38 (-25) | 98 → 68 (-30) |
| Apeldoorn | 20 → 10 (-10) | 62 → 29 (-33) | 94 → 93 (-1) |
| Arnhem | 25 → 8 (-17) | 62 → 23 (-39) | 95 → 94 (-1) |
| Assen | 16 → 10 (-6) | 52 → 27 (-25) | 29 → 14 (-15) |
| Breda | 11 → 7 (-4) | 30 → 14 (-16) | 95 → 32 (-63) |
| Delft | 10 → 8 (-2) | 46 → 36 (-10) | 98 → 98 (+0) |
| Den Bosch | 14 → 7 (-7) | 31 → 14 (-17) | 94 → 93 (-1) |
| Den Haag | 9 → 9 (+0) | 44 → 56 (+12) | 79 → 94 (+15) |
| Deventer | 16 → 11 (-5) | 38 → 30 (-8) | 25 → 93 (+68) |
| Dordrecht | 11 → 6 (-5) | 36 → 22 (-14) | 95 → 95 (+0) |
| Ede | 16 → 8 (-8) | 48 → 24 (-24) | 95 → 94 (-1) |
| Eindhoven | 11 → 7 (-4) | 24 → 14 (-10) | 94 → 23 (-71) |
| Emmen | 14 → 10 (-4) | 35 → 31 (-4) | 17 → 92 (+75) |
| Enschede | 18 → 10 (-8) | 31 → 28 (-3) | 94 → 94 (+0) |
| Gouda | 12 → 7 (-5) | 48 → 31 (-17) | 54 → 96 (+42) |
| Groningen | 13 → 9 (-4) | 37 → 22 (-15) | 20 → 14 (-6) |
| Haarlem | 13 → 9 (-4) | 62 → 49 (-13) | 75 → 89 (+14) |
| Heerlen | 8 → 7 (-1) | 12 → 11 (-1) | 14 → 17 (+3) |
| Helmond | 9 → 8 (-1) | 18 → 14 (-4) | 93 → 19 (-74) |
| Hilversum | 18 → 9 (-9) | 64 → 31 (-33) | 97 → 96 (-1) |
| Hoorn | 15 → 9 (-6) | 48 → 43 (-5) | 52 → 55 (+3) |
| Leeuwarden | 15 → 15 (+0) | 23 → 24 (+1) | 14 → 19 (+5) |
| Leiden | 12 → 12 (+0) | 57 → 50 (-7) | 80 → 91 (+11) |
| Lelystad | 16 → 10 (-6) | 59 → 37 (-22) | – |
| Maastricht | 7 → 6 (-1) | 13 → 9 (-4) | – |
| Nieuwegein | 15 → 6 (-9) | 50 → 23 (-27) | – |
| Nijmegen | 15 → 10 (-5) | 34 → 18 (-16) | – |
| Oss | 15 → 8 (-7) | 33 → 17 (-16) | – |
| Rotterdam | 9 → 6 (-3) | 50 → 31 (-19) | – |
| Roosendaal | 10 → 5 (-5) | 34 → 12 (-22) | – |
| Spijkenisse | 8 → 7 (-1) | 41 → 27 (-14) | – |
| Tilburg | 11 → 6 (-5) | 28 → 13 (-15) | – |
| Utrecht | 19 → 7 (-12) | 58 → 27 (-31) | – |
| Vlaardingen | 11 → 7 (-4) | 54 → 32 (-22) | – |
| Zwolle | 18 → 13 (-5) | 45 → 36 (-9) | – |
| Alphen aan den Rijn | 13 → 9 (-4) | 57 → 39 (-18) | – |

### Kunstgras (HRES)

| Plaats | ma 28-12 | wo 30-12 | za 2-1 |
|---|---|---|---|
| Alkmaar | 2 → 2 (+0) | 6 → 10 (+4) | 14 → 26 (+12) |
| Almelo | 4 → 2 (-2) | 8 → 6 (-2) | 7 → 91 (+84) |
| Almere | 3 → 2 (-1) | 12 → 5 (-7) | 92 → 19 (-73) |
| Amersfoort | 3 → 2 (-1) | 14 → 4 (-10) | 92 → 14 (-78) |
| Amsterdam | 3 → 2 (-1) | 14 → 6 (-8) | 94 → 28 (-66) |
| Apeldoorn | 5 → 2 (-3) | 16 → 5 (-11) | 91 → 91 (+0) |
| Arnhem | 6 → 2 (-4) | 17 → 4 (-13) | 92 → 91 (-1) |
| Assen | 3 → 2 (-1) | 11 → 5 (-6) | 8 → 3 (-5) |
| Breda | 2 → 1 (-1) | 6 → 2 (-4) | 92 → 9 (-83) |
| Delft | 2 → 2 (+0) | 9 → 6 (-3) | 94 → 94 (+0) |
| Den Bosch | 3 → 2 (-1) | 6 → 2 (-4) | 91 → 91 (+0) |
| Den Haag | 2 → 2 (+0) | 8 → 12 (+4) | 39 → 75 (+36) |
| Deventer | 3 → 2 (-1) | 8 → 6 (-2) | 6 → 91 (+85) |
| Dordrecht | 2 → 1 (-1) | 7 → 4 (-3) | 92 → 92 (+0) |
| Ede | 3 → 2 (-1) | 10 → 4 (-6) | 91 → 91 (+0) |
| Eindhoven | 2 → 1 (-1) | 5 → 3 (-2) | 91 → 5 (-86) |
| Emmen | 3 → 2 (-1) | 7 → 6 (-1) | 4 → 91 (+87) |
| Enschede | 4 → 2 (-2) | 6 → 5 (-1) | 91 → 91 (+0) |
| Gouda | 3 → 2 (-1) | 10 → 5 (-5) | 19 → 92 (+73) |
| Groningen | 3 → 2 (-1) | 7 → 4 (-3) | 5 → 3 (-2) |
| Haarlem | 3 → 2 (-1) | 15 → 10 (-5) | 34 → 56 (+22) |
| Heerlen | 2 → 1 (-1) | 2 → 2 (+0) | 3 → 4 (+1) |
| Helmond | 2 → 2 (+0) | 3 → 3 (+0) | 91 → 4 (-87) |
| Hilversum | 4 → 2 (-2) | 16 → 5 (-11) | 93 → 92 (-1) |
| Hoorn | 3 → 2 (-1) | 10 → 8 (-2) | 16 → 18 (+2) |
| Leeuwarden | 3 → 3 (+0) | 4 → 5 (+1) | 4 → 4 (+0) |
| Leiden | 3 → 3 (+0) | 12 → 10 (-2) | 41 → 64 (+23) |
| Lelystad | 3 → 2 (-1) | 14 → 7 (-7) | – |
| Maastricht | 1 → 1 (+0) | 2 → 2 (+0) | – |
| Nieuwegein | 3 → 1 (-2) | 11 → 4 (-7) | – |
| Nijmegen | 3 → 2 (-1) | 7 → 3 (-4) | – |
| Oss | 3 → 2 (-1) | 7 → 3 (-4) | – |
| Rotterdam | 2 → 1 (-1) | 10 → 5 (-5) | – |
| Roosendaal | 2 → 1 (-1) | 6 → 2 (-4) | – |
| Spijkenisse | 2 → 1 (-1) | 8 → 5 (-3) | – |
| Tilburg | 2 → 1 (-1) | 5 → 2 (-3) | – |
| Utrecht | 4 → 2 (-2) | 14 → 5 (-9) | – |
| Vlaardingen | 2 → 1 (-1) | 11 → 5 (-6) | – |
| Zwolle | 4 → 3 (-1) | 10 → 7 (-3) | – |
| Alphen aan den Rijn | 3 → 2 (-1) | 12 → 7 (-5) | – |

### Gras, gemiddelde van de 51 ensembleleden

| Plaats | ma 28-12 | wo 30-12 | za 2-1 |
|---|---|---|---|
| Alkmaar | 11 → 12 (+1) | 21 → 26 (+5) | 47 → 52 (+5) |
| Almelo | 19 → 10 (-9) | 33 → 21 (-12) | 43 → 36 (-7) |
| Almere | 12 → 8 (-4) | 27 → 18 (-9) | 45 → 45 (+0) |
| Amersfoort | 14 → 7 (-7) | 30 → 16 (-14) | 42 → 39 (-3) |
| Amsterdam | 11 → 8 (-3) | 28 → 20 (-8) | 50 → 53 (+3) |
| Apeldoorn | 19 → 10 (-9) | 33 → 18 (-15) | 40 → 40 (+0) |
| Arnhem | 20 → 8 (-12) | 36 → 18 (-18) | 41 → 36 (-5) |
| Assen | 15 → 10 (-5) | 26 → 19 (-7) | 41 → 38 (-3) |
| Breda | 9 → 6 (-3) | 20 → 13 (-7) | 44 → 34 (-10) |
| Delft | 9 → 7 (-2) | 28 → 20 (-8) | 72 → 65 (-7) |
| Den Bosch | 11 → 6 (-5) | 22 → 13 (-9) | 36 → 34 (-2) |
| Den Haag | 8 → 7 (-1) | 24 → 21 (-3) | 71 → 66 (-5) |
| Deventer | 15 → 11 (-4) | 26 → 21 (-5) | 35 → 31 (-4) |
| Dordrecht | 11 → 6 (-5) | 24 → 14 (-10) | 46 → 38 (-8) |
| Ede | 15 → 8 (-7) | 30 → 17 (-13) | 42 → 37 (-5) |
| Eindhoven | 9 → 7 (-2) | 18 → 15 (-3) | 39 → 32 (-7) |
| Emmen | 16 → 10 (-6) | 27 → 19 (-8) | 36 → 39 (+3) |
| Enschede | 16 → 11 (-5) | 29 → 23 (-6) | 47 → 39 (-8) |
| Gouda | 11 → 7 (-4) | 27 → 17 (-10) | 53 → 48 (-5) |
| Groningen | 12 → 8 (-4) | 19 → 16 (-3) | 40 → 36 (-4) |
| Haarlem | 14 → 9 (-5) | 30 → 27 (-3) | 63 → 61 (-2) |
| Heerlen | 8 → 6 (-2) | 14 → 15 (+1) | 35 → 35 (+0) |
| Helmond | 8 → 8 (+0) | 17 → 17 (+0) | 37 → 33 (-4) |
| Hilversum | 16 → 8 (-8) | 33 → 18 (-15) | 47 → 44 (-3) |
| Hoorn | 14 → 8 (-6) | 27 → 22 (-5) | 49 → 49 (+0) |
| Leeuwarden | 18 → 16 (-2) | 26 → 25 (-1) | 50 → 40 (-10) |
| Leiden | 14 → 11 (-3) | 32 → 28 (-4) | 75 → 72 (-3) |
| Lelystad | 14 → 10 (-4) | 28 → 23 (-5) | – |
| Maastricht | 7 → 6 (-1) | 14 → 14 (+0) | – |
| Nieuwegein | 13 → 6 (-7) | 30 → 16 (-14) | – |
| Nijmegen | 10 → 10 (+0) | 21 → 20 (-1) | – |
| Oss | 10 → 7 (-3) | 19 → 15 (-4) | – |
| Rotterdam | 9 → 6 (-3) | 26 → 18 (-8) | – |
| Roosendaal | 10 → 5 (-5) | 22 → 13 (-9) | – |
| Spijkenisse | 9 → 7 (-2) | 23 → 18 (-5) | – |
| Tilburg | 8 → 5 (-3) | 20 → 13 (-7) | – |
| Utrecht | 14 → 6 (-8) | 32 → 17 (-15) | – |
| Vlaardingen | 11 → 6 (-5) | 30 → 20 (-10) | – |
| Zwolle | 18 → 13 (-5) | 31 → 23 (-8) | – |
| Alphen aan den Rijn | 13 → 9 (-4) | 29 → 22 (-7) | – |
