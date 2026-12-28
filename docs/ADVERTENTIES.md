# Advertenties

Stand op 28 december 2026: **uit**. Bronnen nagekeken op die datum.

## Eerst dit: er gaat nog niets betaalds live

Het gratis plan van Open-Meteo is alleen voor niet-commercieel gebruik. Als
voorbeeld van commercieel noemen ze sites en apps met abonnementen of
advertenties ([voorwaarden](https://open-meteo.com/en/terms)). Dat geldt dus
ook voor een eigen sponsor en voor de graszode-proef van 5 euro. **Niets
betaalds gaat live vóór er een eigen weerbron is of een betaald abonnement bij
Open-Meteo.**

## Stand "sponsor" (gebouwd)

Instellen in `js/advertentie.js`: `stand: "sponsor"`, `tekst` en/of
`afbeelding` (een bestand direct in `img/`), en een `link` met `https://`. Het
blok staat onder de uitslag met het label "Advertentie". Geen extern script,
geen cookie, geen telling. In de app blijft het dicht.

Voor het aanzetten:

1. Regel het punt hierboven.
2. Pas de privacytekst aan in `tools/gen_pages.py`: daar staat nu "zonder
   bedrijf, adverteerders" en "Geen advertentienetwerken". De eerste zin klopt
   dan niet meer. Draai `npm run build`.
3. Geen alcohol in de advertentie als hij ook op TikTok terugkomt, en geen
   KNVB-huisstijl.

## Stand "netwerk" (niet gebouwd, niet aanzetten)

De code toont in deze stand niets. Dit is wat er eerst moet gebeuren.

### Website (AdSense)

1. **CSP.** Google ondersteunt alleen een strikte CSP met een nonce per
   paginaweergave, geen lijst met domeinen
   ([bron](https://support.google.com/adsense/answer/16283098)). Onze CSP staat
   vast in een `<meta>` van statische bestanden. Kies dus: een Worker die per
   verzoek een nonce zet, of de CSP flink versoepelen. Test met
   `Content-Security-Policy-Report-Only`. Dat laatste kan alleen als header
   (`_headers` of Worker), niet in `<meta>`.
2. **ads.txt** in de root: `google.com, pub-<eigen id>, DIRECT, f08c47fec0942fa0`
   ([bron](https://support.google.com/adsense/answer/12171612)). Zet `ads.txt`
   ook in `FILES` van `tools/build_site.py`.
3. **Toestemming.** Voor gepersonaliseerde advertenties in de EER, het VK en
   Zwitserland is een door Google gecertificeerde CMP (IAB TCF) verplicht
   ([bron](https://support.google.com/adsense/answer/13554116)).
4. **Privacytekst.** Noem dat Google en andere partijen cookies gebruiken, wie
   dat zijn, en hoe je je afmeldt
   ([bron](https://support.google.com/adsense/answer/1348695)). "Geen cookies,
   geen trackers" moet overal weg: privacypagina, metabeschrijving, README.

### App (AdMob)

1. Plugin: `@capacitor-community/admob@8` voor Capacitor 8
   ([bron](https://github.com/capacitor-community/admob)). De eisen van die
   versie zijn niet nagekeken.
2. **app-ads.txt** op de ontwikkelaarswebsite uit de winkelvermelding:
   `https://www.ishetalafgelast.nl/app-ads.txt`, met de regel uit AdMob
   ([bron](https://support.google.com/admob/answer/9363762)). Ook in `FILES`.
3. **Toestemming** met de UMP SDK: bij elke start
   `requestConsentInfoUpdate`, dan het formulier, pas laden als
   `canRequestAds` waar is, en een knop om de keuze te wijzigen
   ([bron](https://developers.google.com/admob/ios/privacy)).
4. **iOS:** `NSUserTrackingUsageDescription` in Info.plist, eerst het
   ATT-antwoord afwachten, en `SKAdNetworkItems`
   ([bron](https://developers.google.com/admob/ios/privacy/strategies)).
5. **Android:** de AdMob-app-ID in `AndroidManifest.xml`; zonder crasht de app
   ([bron](https://developers.google.com/admob/android/quick-start)).
6. Privacytekst en de privacyvragen in App Store Connect en Play Console
   bijwerken. De app-CSP komt uit `tools/build_app.py`.
