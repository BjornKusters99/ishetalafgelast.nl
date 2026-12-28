#!/usr/bin/env python3
"""Genereer alle statische pagina's vanuit index.html als sjabloon.

Loop:  python3 tools/gen_pages.py
Output: plaatsen/<slug>.html   (volledige check, plaats vooringevuld)
        plaatsen/index.html, sponsor.html, privacy.html, 404.html
        sitemap.xml

De homepage (index.html) is de bron: blokken tussen <!--seo:x--> en
<!--/seo:x--> worden per plaats vervangen. Wijzig dus index.html en draai
dit script opnieuw.
"""
from __future__ import annotations

import json
import logging
import math
import html
import re
import unicodedata
from functools import cache
from pathlib import Path
from urllib.parse import quote

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://www.ishetalafgelast.nl"

# Adverteren staat voorlopig uit. Op True zetten om sponsor.html weer te
# genereren, in de sitemap op te nemen en in de footer te linken.
SPONSOR_LIVE = False

# <lastmod> in de sitemap. Met de hand bijwerken bij een inhoudelijke wijziging
# van de pagina's: CI eist dat de gegenereerde bestanden gelijk blijven.
LASTMOD = "2026-11-18"
PARK_LASTMOD = "2026-12-28"

# (naam, provincie, lat, lon) — coördinaten sync met backend DUTCH_CITIES
PLAATSEN: list[tuple[str, str, float, float]] = [
    ("Alkmaar", "Noord-Holland", 52.6324, 4.7534),
    ("Almelo", "Overijssel", 52.3567, 6.6685),
    ("Almere", "Flevoland", 52.3508, 5.2647),
    ("Amersfoort", "Utrecht", 52.1561, 5.3878),
    ("Amsterdam", "Noord-Holland", 52.3676, 4.9041),
    ("Apeldoorn", "Gelderland", 52.2112, 5.9699),
    ("Arnhem", "Gelderland", 51.9851, 5.8987),
    ("Assen", "Drenthe", 52.9925, 6.5625),
    ("Breda", "Noord-Brabant", 51.5719, 4.7683),
    ("Delft", "Zuid-Holland", 52.0116, 4.3571),
    ("Den Bosch", "Noord-Brabant", 51.6978, 5.3037),
    ("Den Haag", "Zuid-Holland", 52.0705, 4.3007),
    ("Deventer", "Overijssel", 52.2660, 6.1552),
    ("Dordrecht", "Zuid-Holland", 51.8133, 4.6901),
    ("Ede", "Gelderland", 52.0484, 5.6640),
    ("Eindhoven", "Noord-Brabant", 51.4416, 5.4697),
    ("Emmen", "Drenthe", 52.7792, 6.9069),
    ("Enschede", "Overijssel", 52.2215, 6.8937),
    ("Gouda", "Zuid-Holland", 52.0175, 4.7086),
    ("Groningen", "Groningen", 53.2194, 6.5665),
    ("Haarlem", "Noord-Holland", 52.3874, 4.6462),
    ("Heerlen", "Limburg", 50.8882, 5.9713),
    ("Helmond", "Noord-Brabant", 51.4758, 5.6611),
    ("Hilversum", "Noord-Holland", 52.2292, 5.1669),
    ("Hoorn", "Noord-Holland", 52.6422, 5.0593),
    ("Leeuwarden", "Friesland", 53.2012, 5.7999),
    ("Leiden", "Zuid-Holland", 52.1601, 4.4970),
    ("Lelystad", "Flevoland", 52.5185, 5.4714),
    ("Maastricht", "Limburg", 50.8514, 5.6910),
    ("Nieuwegein", "Utrecht", 52.0286, 5.0817),
    ("Nijmegen", "Gelderland", 51.8126, 5.8372),
    ("Oss", "Noord-Brabant", 51.7649, 5.5181),
    ("Rotterdam", "Zuid-Holland", 51.9225, 4.4792),
    ("Roosendaal", "Noord-Brabant", 51.5348, 4.4555),
    ("Spijkenisse", "Zuid-Holland", 51.8450, 4.3292),
    ("Tilburg", "Noord-Brabant", 51.5555, 5.0913),
    ("Utrecht", "Utrecht", 52.0907, 5.1214),
    ("Vlaardingen", "Zuid-Holland", 51.9117, 4.3422),
    ("Zwolle", "Overijssel", 52.5168, 6.0830),
    ("Alphen aan den Rijn", "Zuid-Holland", 52.1292, 4.6554),
]

INTROS = [
    "Regen, vorst of storm afgelopen nacht? Voor elke wedstrijd in {p} halen we "
    "het weerbericht van die dag en de zeven dagen ervoor op. Want een veld dat "
    "al een week water slurpt, keurt de scheids sneller af.",
    "Of je potje in {p} doorgaat, hangt af van het weer op de dag zelf en van de "
    "week ervoor. Vul je wedstrijd in: we rekenen het voor je uit, van de "
    "hoofdklasse tot de kelderklasse.",
    "Wedstrijd in {p} en slecht weer voorspeld? Bel de terreinmeester nog niet. "
    "Check eerst de kans op afgelasting, gebaseerd op het weerbericht voor {p} "
    "en omgeving.",
]


def slug(naam: str) -> str:
    s = naam.lower().replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def afstand(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def dichtstbijzijnde(plaats: tuple, n: int = 4) -> list[str]:
    anderen = [p for p in PLAATSEN if p[0] != plaats[0]]
    gesorteerd = sorted(anderen, key=lambda p: afstand((plaats[2], plaats[3]), (p[2], p[3])))
    return [p[0] for p in gesorteerd[:n]]


def plaats_link(naam: str) -> str:
    return f'<a href="/plaatsen/{slug(naam)}">{naam}</a>'


@cache
def klimaat() -> dict:
    """Seizoensweer per plaats, gemaakt met tools/klimaat.py."""
    return json.loads((ROOT / "tools" / "klimaat.json").read_text(encoding="utf-8"))


def nl(v: float) -> str:
    return f"{v:.1f}".replace(".", ",").removesuffix(",0")


def rang(naam: str, waarde) -> int:
    """Plek van naam als alle plaatsen op waarde(plaats) aflopend staan (1 = hoogst)."""
    eigen = waarde(klimaat()["plaatsen"][naam])
    return 1 + sum(waarde(k) > eigen for k in klimaat()["plaatsen"].values())


def plek(naam: str, r: int, n: int, hoog: str, laag: str) -> str:
    """Zin over de plek in de ranglijst; leeg voor de middenmoot (die krijgt één gezamenlijke zin)."""
    if r <= n // 4:
        return f"Daarmee hoort {naam} bij {hoog} van onze {n} plaatsen."
    if r > n - n // 4:
        return f"Daarmee hoort {naam} bij {laag} van onze {n} plaatsen."
    return ""


def klimaat_zinnen(naam: str, nat: str, vorst: str, zin_nat: str, zin_vorst: str, n: int) -> str:
    """Twee feiten met elk hun plek; staat de plaats op beide in het midden, dan zeggen we dat één keer."""
    feit_nat = f"Van september tot en met mei telt {naam} gemiddeld {nat} natte zaterdagen."
    feit_vorst = f"In de winter vriest het er gemiddeld {vorst} nachten."
    midden = f"zit {naam} in de middenmoot van onze {n} plaatsen."
    if not zin_nat and not zin_vorst:
        return f"{feit_nat} {feit_vorst} Op beide punten {midden}"
    return " ".join(z for z in (feit_nat, zin_nat or f"Daarmee {midden}", feit_vorst, zin_vorst or f"Daarmee {midden}") if z)


def klimaat_sectie(naam: str, prov: str) -> str:
    data = klimaat()
    k = data["plaatsen"][naam]
    meta = data["meta"]
    n = len(data["plaatsen"])
    rijen = [
        ("natte_zaterdagen", f"Zaterdagen met {meta['natte_zaterdag_mm']} mm regen of meer"),
        ("vorstnachten", "Nachten met vorst"),
        ("stormdagen", f"Dagen met windstoten vanaf {meta['storm_kmh']} km/u"),
    ]
    body = "\n".join(
        f'          <tr><th scope="row">{label}</th>'
        + "".join(f"<td>{nl(k[s][key])}</td>" for s in ("herfst", "winter", "voorjaar"))
        + "</tr>"
        for key, label in rijen
    )
    nat = sum(k[s]["natte_zaterdagen"] for s in k)
    r_nat = rang(naam, lambda x: sum(x[s]["natte_zaterdagen"] for s in x))
    r_vorst = rang(naam, lambda x: x["winter"]["vorstnachten"])
    zin_nat = plek(naam, r_nat, n, "het natste kwart", "het droogste kwart")
    zin_vorst = plek(naam, r_vorst, n, "het kwart met de meeste vorst", "het kwart met de minste vorst")
    return (
        '    <section class="places places--klimaat" aria-labelledby="klimaat-title">\n'
        f'      <h2 id="klimaat-title">Voetbalweer in {naam}</h2>\n'
        # "Utrecht ligt in Utrecht." zegt niets: de provincie alleen noemen als die anders heet.
        f"      <p>{'' if naam == prov else f'{naam} ligt in {prov}. '}Zo zag het weer er rond {naam} uit in de voetbalseizoenen "
        f"{meta['seizoenen']}, gemiddeld per seizoen.</p>\n"
        '      <table class="klimaat-tabel">\n'
        '        <thead><tr><th scope="col">Gemiddeld per seizoen</th>'
        '<th scope="col">Herfst</th><th scope="col">Winter</th><th scope="col">Voorjaar</th></tr></thead>\n'
        f"        <tbody>\n{body}\n        </tbody>\n"
        "      </table>\n"
        f"      <p>{klimaat_zinnen(naam, nl(nat), nl(k['winter']['vorstnachten']), zin_nat, zin_vorst, n)}</p>\n"
        f'      <p class="bron">Bron: {meta["bron"]}. Herfst is september tot en met november, winter december '
        "tot en met februari, voorjaar maart tot en met mei.</p>\n"
        "    </section>\n"
    )


TEMPLATE = (ROOT / "index.html").read_text(encoding="utf-8")
NO_SCRIPT_CSP = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; '
    "script-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'none';\">"
)


def swap(src: str, name: str, new: str) -> str:
    """Vervang het blok <!--seo:name-->...<!--/seo:name--> (markers blijven)."""
    pat = re.compile(rf"(<!--seo:{name}-->).*?(\s*<!--/seo:{name}-->)", re.S)
    out, n = pat.subn(lambda m: f"{m.group(1)}\n{new}{m.group(2)}", src)
    if n != 1:
        raise ValueError(f"seo-blok '{name}' niet gevonden in index.html")
    return out


def head_meta(title: str, desc: str, path: str, og_title: str | None = None) -> str:
    url = f"{BASE_URL}{path}"
    e = html.escape
    return (
        f"  <title>{e(title)}</title>\n"
        f'  <meta name="description" content="{e(desc)}">\n'
        f'  <link rel="canonical" href="{url}">\n'
        f'  <meta property="og:title" content="{e(og_title or title)}">\n'
        f'  <meta property="og:description" content="{e(desc)}">\n'
        f'  <meta property="og:url" content="{url}">'
    )


def place_page(naam: str, prov: str) -> str:
    entry = next(p for p in PLAATSEN if p[0] == naam)
    s = slug(naam)
    intro = INTROS[PLAATSEN.index(entry) % len(INTROS)].format(p=naam)
    out = swap(TEMPLATE, "head", head_meta(
        f"Wedstrijd afgelast in {naam}? Check de kans | IsHetAlAfgelast.nl",
        f"Wordt je voetbalwedstrijd in {naam} ({prov}) afgelast? Check binnen "
        "10 seconden de kans, op basis van het weerbericht en de week ervoor.",
        f"/plaatsen/{quote(s)}",
        f"Wordt je potje in {naam} afgelast?",
    ))
    out = swap(out, "hero", (
        f'        <h1 id="title">Gaat je potje in {naam} door?</h1>\n'
        f'        <p class="lede">Wij halen het weer rond je sportpark in {naam} op '
        "en rekenen uit hoe groot de kans op afgelasting is.</p>"
    ))
    out = swap(out, "intro", (
        '      <header class="reken-head">\n'
        f'        <p class="overline">Het rekenwerk voor {naam}</p>\n'
        f'        <h2 id="reken-title">Afgelast in {naam}? Wij weten het eerder dan de veldkeurder</h2>\n'
        '        <div class="reken-lede">\n'
        f"          <p>{intro}</p>\n"
        '          <p>De scheids, laten we hem <button type="button" class="henk-link">Henk</button> noemen, '
        "laat pas op het veld een bal vallen. Wij doen dat eerder, met het weerbericht. Eerlijk is eerlijk: "
        "Henk heeft nog geen echte wedstrijd gefloten. Ons model oefent op <strong>2.100 nagespeelde potjes</strong>, "
        "met echt weer en bedachte afgelastingen. Een natte vinger met een rekenmachine dus. "
        f"Je club in {naam} en de veldkeurder beslissen.</p>\n"
        "        </div>\n"
        "      </header>"
    ))
    coord = {p[0]: (p[2], p[3]) for p in PLAATSEN}
    buren = "\n".join(
        f'        <li><a href="/plaatsen/{slug(n)}">{n}</a> '
        f'<span class="km">{round(afstand(coord[naam], coord[n]))} km</span></li>'
        for n in dichtstbijzijnde(entry, 6)
    )
    out = swap(out, "places", (
        klimaat_sectie(naam, prov)
        + '    <section class="places" aria-labelledby="places-title">\n'
        f'      <h2 id="places-title">In de buurt van {naam}</h2>\n'
        '      <ul class="place-list">\n'
        f"{buren}\n"
        '        <li><a class="more" href="/plaatsen/">Alle plaatsen</a></li>\n'
        "      </ul>\n"
        "    </section>"
    ))
    city = 'placeholder="Plaats of dorp"'
    if city not in out:
        raise ValueError("plaats-input niet gevonden in index.html")
    # Vaste coördinaten: de check hoeft de plaats niet op te zoeken.
    return out.replace(city, f'value="{html.escape(naam)}" data-lat="{entry[2]}" data-lon="{entry[3]}" {city}', 1)


# Parkpagina's staan niet in de repo: tools/build_site.py schrijft ze in _site/park/.
# Alleen namen van een sportpark (soort 0) of club (soort 1); "Velden aan de ..." is geen naam.
# Een naam of club die hierop past is geen voetbalpark of voetbalclub. Na een nieuwe
# parken.json de namenlijst weer doorlezen: aan de naam alleen is niet alles te zien.
GEEN_VOETBAL = re.compile(
    # al eerder uitgesloten soorten
    r"stadion|basic-fit|camping|\bschool\b|schoolstraat|college|lyceum|speeltuin|bungalow|vakantie|\bazc\b|kazerne|"
    r"adventure|dorpshuis|fanshop|\bveld [a-z0-9]$|^\d+:|trapveld|trainings-veld|"
    # zalen en hallen
    r"(?:gym|sport|spel)zaal|hal\b|halfweg dome|squash|volley2beach|plaza sportz|friendship sports|"
    # zwembaden
    r"zwembad|\w+bad\b|aqua altena|"
    # sportscholen en klimmen
    r"health|fitclub|fitness|yoga|easy active|beweegr|fightclub|lesly|david lloyd|\blaco\b|klimbos|"
    # racketsport: clubnamen beginnen met de afkorting ("Voetbalvereniging LTC" is wel voetbal)
    r"racket|padel|tennis|^t\.[cv]\.|^tp[cv]\b|^tp valburg|^l\.?t\.?[cv]\b|^v\.?l\.?t\.?[bc]\b|^dltc\b|^g\.l\.t\.c|"
    r"^m\.s\.t\.v|^ttv\b|^utv\b|^wltv\b|^htc\b|^rc de\b|"
    # andere sporten en verenigingen
    r"hockey|g\.m\.h\.c|korfbal|^c\.?k\.?v\.?\s|^k\.v\.|^kvc oranje|^ovvo$|american football|honkbal|^hcaw$|red sox|"
    r"rugby|karate|tang soo|boxing|aikido|jeu de boules|kynologen|denksport|willem tell|scouting|ijsvereniging|"
    r"hardloop|kameleon,|"
    # profstadions, KNVB-terrein en losse gebouwen
    r"arena$|euroborg|grolsch veste|adelaarshorst|\bknvb\b|c-zand|\bmfc\b|herenmarkt|"
    # te algemeen om een park te noemen
    r"^(?:gemeentelijk )?sport(?:park|velden|complex|accommodatie)$|^sportlaan west$|^tolhuislaan$|^dijckerhofweg$|"
    r"^sportief$|^are you ready$", re.I)
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september",
           "oktober", "november", "december"]
RICHTING = ["noord-zuid", "noordoost-zuidwest", "oost-west", "noordwest-zuidoost"]


def park_slug(naam: str, plaats: str) -> str:
    kaal = unicodedata.normalize("NFKD", f"{naam} {plaats}").encode("ascii", "ignore").decode()
    return slug(kaal)


@cache
def parken() -> dict[str, dict]:
    """Sportparken met een bruikbare naam uit lab/parken.json, op slug.

    Is de naam die van een zaal, bad of andere sport, dan krijgt het park de naam van de
    voetbalclub ernaast; zonder club, of als die club al bij een ander park hoort, vervalt het.
    """
    data = json.loads((ROOT / "lab" / "parken.json").read_text(encoding="utf-8"))
    rijen = []
    for naam, plaats, soort, clubs, velden in data["parken"]:
        naam = " ".join(naam.split())
        if soort > 1 or not naam or not plaats or not velden:
            continue
        clubs = [c for c in clubs if not GEEN_VOETBAL.search(c) and not c.startswith("Sportpark")]
        rijen.append((naam, plaats, clubs, velden))
    eigen = [r for r in rijen if not GEEN_VOETBAL.search(r[0])]
    bezet = {n for naam, _, clubs, _ in eigen for n in (naam, *clubs)}
    vervangen = []
    for naam, plaats, clubs, velden in rijen:
        if GEEN_VOETBAL.search(naam):
            club = next((c for c in clubs if c not in bezet), None)
            if club:
                bezet.add(club)
                vervangen.append((club, plaats, clubs, velden))
    uit: dict[str, dict] = {}
    for naam, plaats, clubs, velden in eigen + vervangen:
        s = park_slug(naam, plaats)
        if s in uit:  # zelfde naam in dezelfde plaats: geen tweede pagina
            continue
        uit[s] = {
            "naam": naam, "plaats": plaats, "clubs": clubs, "velden": velden,
            "lat": round(sum(v[0] for v in velden) / len(velden), 4),
            "lon": round(sum(v[1] for v in velden) / len(velden), 4),
            "opgehaald": data["opgehaald"],
        }
    return uit


def datum(iso: str) -> str:
    jaar, maand, dag = (int(x) for x in iso.split("-"))
    return f"{dag} {MAANDEN[maand - 1]} {jaar}"


def opsomming(delen: list[str]) -> str:
    return delen[0] if len(delen) == 1 else f"{', '.join(delen[:-1])} en {delen[-1]}"


def park_feiten(park: dict) -> str:
    velden = park["velden"]
    n = len(velden)
    grond = [v[5] for v in velden]
    soorten = [f"{grond.count(k)} {label}" for k, label in ((1, "gras"), (2, "kunstgras"), (0, "zonder bekende ondergrond")) if grond.count(k)]
    richtingen = [RICHTING[round(v[2] / 45) % 4] for v in velden]
    telling = [f"{richtingen.count(r)} {r}" for r in RICHTING if r in richtingen]
    lengtes = sorted({v[3] for v in velden})
    lengte = f"{lengtes[0]} meter" if len(lengtes) == 1 else f"{lengtes[0]} tot {lengtes[-1]} meter"
    rijen = [
        ("Voetbalvelden", str(n)),
        ("Ondergrond", opsomming(soorten)),
        ("Ligging", opsomming(telling)),
        ("Lengte", lengte),
    ]
    return "\n".join(f'          <tr><th scope="row">{a}</th><td>{b}</td></tr>' for a, b in rijen)


def park_page(s: str) -> str:
    park = parken()[s]
    e = html.escape
    naam, plaats, lat, lon = park["naam"], park["plaats"], park["lat"], park["lon"]
    n = len(park["velden"])
    velden = "1 voetbalveld" if n == 1 else f"{n} voetbalvelden"
    out = swap(TEMPLATE, "head", head_meta(
        f"Gaat het door op {naam}? ({plaats}) | IsHetAlAfgelast.nl",
        f"Wedstrijd op {naam} in {plaats} ({velden})? Check de kans op afgelasting met het weerbericht voor dit park.",
        f"/park/{s}",
        f"Gaat het door op {naam}?",
    ))
    out = swap(out, "hero", (
        f'        <h1 id="title">Gaat het door op {e(naam)}?</h1>\n'
        f'        <p class="lede">Wij halen het weer op voor dit park in {e(plaats)} en rekenen uit hoe groot '
        "de kans op afgelasting is.</p>"
    ))
    out = swap(out, "intro", (
        '      <header class="reken-head">\n'
        f'        <p class="overline">Het rekenwerk voor {e(plaats)}</p>\n'
        f'        <h2 id="reken-title">{e(naam)}: eerder dan de veldkeurder</h2>\n'
        '        <div class="reken-lede">\n'
        f"          <p>Je speelt in {e(plaats)}, op een park met {velden}. Kies je speeldag en aftrap, "
        "dan rekenen we met het weerbericht voor deze plek.</p>\n"
        '          <p>Scheids <button type="button" class="henk-link">Henk</button> heeft nog geen echte wedstrijd gefloten. '
        "Ons model oefent op <strong>2.100 nagespeelde potjes</strong>. Een natte vinger met een rekenmachine dus. "
        "Je club en de veldkeurder beslissen.</p>\n"
        "        </div>\n"
        "      </header>"
    ))
    clubs = ""
    if park["clubs"]:
        clubs = f"      <p>Voetbalclubs binnen 400 meter van de velden: {e(opsomming(park['clubs']))}.</p>\n"
    buren = sorted((k for k in parken() if k != s),
                   key=lambda k: (afstand((lat, lon), (parken()[k]["lat"], parken()[k]["lon"])), k))[:5]
    links = "\n".join(
        f'        <li><a href="/park/{k}">{e(parken()[k]["naam"])}</a> '
        f'<span class="km">{nl(afstand((lat, lon), (parken()[k]["lat"], parken()[k]["lon"])))} km</span></li>'
        for k in buren
    )
    out = swap(out, "places", (
        '    <section class="places places--klimaat" aria-labelledby="park-title">\n'
        f'      <h2 id="park-title">{e(naam)} op de kaart</h2>\n'
        '      <table class="klimaat-tabel">\n'
        f"        <tbody>\n{park_feiten(park)}\n        </tbody>\n"
        "      </table>\n"
        f"{clubs}"
        f'      <p><a href="https://www.openstreetmap.org/#map=17/{lat}/{lon}" target="_blank" rel="noopener">Bekijk het park op OpenStreetMap</a></p>\n'
        '      <p class="bron">Parkgegevens: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">'
        f"© OpenStreetMap-bijdragers</a> (ODbL), opgehaald {datum(park['opgehaald'])}. Plaatsnaam: BAG (Kadaster). Klopt er iets niet? Pas het aan op OpenStreetMap.</p>\n"
        "    </section>\n"
        '    <section class="places" aria-labelledby="places-title">\n'
        '      <h2 id="places-title">Parken in de buurt</h2>\n'
        '      <ul class="place-list">\n'
        f"{links}\n"
        '        <li><a class="more" href="/plaatsen/">Alle plaatsen</a></li>\n'
        "      </ul>\n"
        "    </section>"
    ))
    city = 'placeholder="Plaats of dorp"'
    if city not in out:
        raise ValueError("plaats-input niet gevonden in index.html")
    return out.replace(city, f'value="{e(naam)}" data-lat="{lat}" data-lon="{lon}" data-park {city}', 1)


def write_parken(site: Path) -> int:
    (site / "park").mkdir()
    for s in parken():
        (site / "park" / f"{s}.html").write_text(park_page(s), encoding="utf-8")
    return len(parken())


def doc_page(title: str, desc: str, path: str, body: str, *, noindex: bool = False) -> str:
    robots = '  <meta name="robots" content="noindex">\n' if noindex else ""
    canon = "" if noindex else f'  <link rel="canonical" href="{BASE_URL}{path}">\n'
    sponsor_link = '      <a href="/sponsor">Adverteren</a>\n' if SPONSOR_LIVE else ""
    return f"""<!DOCTYPE html>
<html lang="nl">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(title)} | IsHetAlAfgelast.nl</title>
  <meta name="description" content="{html.escape(desc)}">
{robots}{canon}  <meta property="og:image" content="{BASE_URL}/img/og.jpg">
  <meta name="theme-color" content="#2c1b11">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="Afgelast?">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  {NO_SCRIPT_CSP}
  <meta name="referrer" content="no-referrer">
  <link rel="icon" href="/img/icon-48.png" type="image/png">
  <link rel="apple-touch-icon" href="/img/apple-touch-icon.png">
  <link rel="preload" href="/fonts/lilita-one.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/mobiel.css">
</head>
<body>
  <section class="scene doc">
    <div class="stage" aria-hidden="true">
      <picture>
        <source media="(orientation: portrait)" srcset="/img/scenes/kantine-m.webp" width="768" height="1376">
        <img src="/img/scenes/kantine-d.webp" alt="" width="1376" height="768">
      </picture>
    </div>
    <header class="topbar">
      <a class="brand" href="/" aria-label="IsHetAlAfgelast.nl, naar de homepage">
        <img src="/img/logo.webp" srcset="/img/logo-240.webp 240w, /img/logo.webp 480w" sizes="clamp(118px, 13vw, 190px)" alt="" width="480" height="248">
      </a>
      <nav class="topnav" aria-label="Hoofdmenu">
        <a href="/">Check je wedstrijd</a>
      </nav>
    </header>
    <main class="scroll">
{body}
    </main>
  </section>
  <footer class="site-footer">
    <img src="/img/logo.webp" srcset="/img/logo-240.webp 240w, /img/logo.webp 480w" sizes="132px" alt="IsHetAlAfgelast.nl" width="480" height="248" loading="lazy">
    <p>Voor iedereen die in het weekend in de kelderklasse speelt.</p>
    <nav aria-label="Footer">
      <a href="/plaatsen/">Plaatsen</a>
      <a href="/stickers">Stickers</a>
{sponsor_link}      <a href="/privacy">Privacy</a>
    </nav>
    <nav class="follow" aria-label="Volg ons">
      <a href="https://www.instagram.com/ishetalafgelast.nl/" target="_blank" rel="noopener me">Instagram</a>
      <a href="https://www.tiktok.com/@ishetalafgelast" target="_blank" rel="noopener me">TikTok</a>
      <a href="https://www.youtube.com/@ishetalafgelast" target="_blank" rel="noopener me">YouTube</a>
    </nav>
    <p class="credit">Weerdata: <a href="https://open-meteo.com/" rel="noopener">Open-Meteo</a> (CC BY 4.0)</p>
  </footer>
</body>
</html>
"""


def plaatsen_index() -> str:
    per_prov: dict[str, list[str]] = {}
    for naam, prov, _, _ in PLAATSEN:
        per_prov.setdefault(prov, []).append(naam)
    secties = "\n".join(
        f"      <h2>{prov}</h2>\n      <ul class=\"doc-links\">\n"
        + "\n".join(f"        <li>{plaats_link(n)}</li>" for n in sorted(namen))
        + "\n      </ul>"
        for prov, namen in sorted(per_prov.items())
    )
    body = f"""      <h1>Check per plaats</h1>
      <p>Kies je plaats en check direct of je wedstrijd doorgaat. Staat jouw dorp er
      niet tussen? De <a href="/">check op de homepage</a> werkt voor elke plek in Nederland.</p>
{secties}"""
    return doc_page(
        "Wedstrijd afgelast? Check per plaats",
        "Check de kans op afgelasting van je amateurvoetbalwedstrijd per plaats, van Alkmaar tot Zwolle.",
        "/plaatsen/",
        body,
    )


STICKERS_LIJST = [
    ("01-afgelast", "Afgelast."), ("02-twijfel", "Twijfel."), ("03-spelen", "Spelen."),
    ("04-bed-in", "Bed in."), ("05-veld-is-prima", "Het veld is prima."), ("06-bevroren", "Bevroren."),
    ("07-ik-heb-gekeurd", "Ik heb gekeurd."), ("08-kevin", "Kevin. Ik zie je."), ("09-even-checken", "Even checken."),
    ("10-derde-helft", "Derde helft."), ("11-geschorst", "Geschorst."), ("12-zie-je-wel", "Zie je wel."),
]


def stickers_body() -> str:
    kaarten = "\n".join(
        f'        <li><a href="/img/stickers/{n}.png" download><img src="/img/stickers/{n}.webp" '
        f'alt="Henk-sticker: {html.escape(t)}" width="512" height="512" loading="lazy">'
        f"<span>{html.escape(t)}</span></a></li>"
        for n, t in STICKERS_LIJST
    )
    return f"""      <h1>Henk-stickers voor je teamapp</h1>
      <p>Scheidsrechter Henk heeft een mening over elk weekend. Stuur hem naar je appgroep
      als het veld toch weer te nat is, of als Kevin zich weer afmeldt.</p>
      <p>Tik op een sticker om hem te bewaren en deel hem daarna als plaatje in WhatsApp,
      Teams of je clubapp. Gratis, zonder account.</p>
      <ul class="stickers">
{kaarten}
      </ul>
      <p>Wil je weten of je potje echt doorgaat? <a href="/">Check je wedstrijd</a>.</p>"""


SPONSOR = """      <h1>Adverteren en sponsoring</h1>
      <p>Wie hier komt, speelt zelf. Spelers, trainers, terreinmeesters en ouders checken
      hun wedstrijd op het moment dat het ertoe doet: de avond ervoor en op de ochtend
      zelf, als het regent.</p>
      <h2>Wat kan er</h2>
      <dl>
        <dt>Regionale sponsor</dt>
        <dd>Jouw naam op de plaatsenpagina van jouw regio, in de stijl van de site.
        Denk aan een sportwinkel, de lokale bakker of een brouwerij met een kantinehart.</dd>
        <dt>Uitslag-partner</dt>
        <dd>Eén vermelding onder de uitslag, nooit tijdens het invullen. Geen pop-ups,
        geen banners die de check in de weg zitten.</dd>
        <dt>Data voor clubs en media</dt>
        <dd>Afgelastingskansen voor een hele competitie, per speelronde. Op aanvraag.</dd>
      </dl>
      <h2>Contact</h2>
      <p>Mail naar <a href="mailto:sponsor@ishetalafgelast.nl">sponsor@ishetalafgelast.nl</a>
      met je regio en wat je zoekt. We beginnen pas als er echt bezoekers zijn,
      en we zeggen eerlijk hoeveel.</p>"""

PRIVACY = """      <h1>Privacy</h1>
      <p>Kort: we willen niets van je weten, en dat lukt aardig.</p>
      <h2>Wie is verantwoordelijk</h2>
      <p>IsHetAlAfgelast.nl is een hobbyproject van één maker, zonder bedrijf, adverteerders
      of eigen server erachter. Die maker is verantwoordelijk voor deze site en deze tekst.</p>
      <h2>Wat er gebeurt als je checkt</h2>
      <p>De berekening gebeurt in je eigen browser. Dit gaat rechtstreeks naar
      <a href="https://open-meteo.com/en/terms" rel="noopener">Open-Meteo</a>:</p>
      <ul>
        <li>Tijdens het typen van een plaats: wat je tot dan toe hebt getypt, voor de
        suggesties.</li>
        <li>Bij de check: de coördinaten van de plaats en de speeldatum (met de week
        ervoor), voor het weerbericht.</li>
        <li>Na de uitslag: dezelfde coördinaten en datum nog een keer, voor de 51
        weerberekeningen achter de veldkeurders.</li>
        <li>Heb je een wedstrijd onthouden, dan haalt de homepage bij het openen soms
        alvast het weerbericht voor die wedstrijd op.</li>
      </ul>
      <p>Open-Meteo ontvangt daarbij ook je IP-adres. Teamnamen, elftal en veldtype blijven in
      je browser en gaan niet naar Open-Meteo.</p>
      <p>Plaats, coördinaten, datum, aftraptijd, veldtype, elftal en ingevulde teamnamen staan wel
      in de resultaatlink en in de teamlink. Een link die je deelt bevat ook de kans en het tijdstip van je
      check, zodat de ontvanger ziet of het weerbericht sindsdien is veranderd. Bij delen, bezoeken of opnieuw laden ontvangt de hostingdienst deze
      URL; ontvangers en het gekozen deelplatform kunnen de link ook lezen. Technische
      logs kunnen URL's bevatten. Vul bij de teamnamen geen namen van personen of andere privégegevens in.</p>
      <h2>Namen bij "Wie vlagt er?" en het briefje</h2>
      <p>De namen die je daar typt, blijven in je browser. De klussen worden op je eigen
      toestel verdeeld. Kopieer je de teamlink, dan staan de namen in het deel van de
      link achter het hekje (#). Browsers sturen dat deel niet mee naar een server, dus
      ook niet naar ons. Wie de link opent, kan de namen wel lezen en krijgt ze op zijn
      eigen toestel te zien; de site haalt ze daarna meteen uit de adresbalk. Gebruik
      voornamen, en zet de link alleen in je eigen groep.</p>
      <p>Tik je op een WhatsApp-knop, dan gaat de tekst die je ziet naar WhatsApp. Dat
      geldt ook voor het briefje, het klussenrooster en je opstelling, met de namen die
      erin staan. De opstellingslink werkt net als de teamlink: de namen staan achter het
      hekje en gaan niet naar ons.</p>
      <h2>Wat je browser bewaart</h2>
      <p>Zodat de site ook zonder verbinding opent, bewaart je browser de pagina's,
      scripts, lettertypes en afbeeldingen van deze site (een service worker). Daar
      zitten geen ingevulde gegevens of uitslagen in. Je browsergeschiedenis bevat, zoals bij elke
      site, de links die je hebt bezocht.</p>
      <p>Staat "Onthoud mijn wedstrijd op dit toestel" aan (dat is standaard zo), dan
      bewaart je browser na een check de plaats, het veldtype, de teamnamen, het elftal, de
      aftraptijd en de speeldag in de lokale opslag van dit toestel. Zo staat je wedstrijd de volgende
      keer klaar. Vinkje uit of "Vergeet" wist het meteen.</p>
      <p>In dezelfde lokale opslag staan verder:</p>
      <ul>
        <li>Jij tegen Henk: je tips, de kans die Henk gaf, de afloop die je zelf aantikt,
        en welke wedstrijden je al bekeken hebt (datum en afgeronde coördinaten).</li>
        <li>De namen voor "Wie vlagt er?".</li>
        <li>Je opstelling op het tactiekbord (namen en bank), je spelerspas en het sportpark
        dat je kiest voor het toss-advies.</li>
        <li>Welke plekjes van het zoekplaatje je hebt gevonden.</li>
        <li>Dat je de veldkeuring al een keer hebt gezien, zodat hij daarna korter duurt.</li>
      </ul>
      <p>Dit alles blijft op je toestel en gaat nergens heen. Je wist het via de
      site-instellingen van je browser ("sitegegevens wissen").</p>
      <p>Een agenda-herinnering maakt je browser zelf als bestand; die gaat alleen naar
      je eigen agenda.</p>
      <h2 id="app">Op je beginscherm en in de app</h2>
      <p>Zet je de site op je beginscherm, dan blijft alles hierboven gelden: het is dezelfde
      site. Je browser onthoudt alleen of je het kaartje "Henk op je beginscherm" hebt
      weggetikt, zodat het drie weken wegblijft.</p>
      <p>De app Afgelast? bevat dezelfde bestanden als de site en rekent op dezelfde manier op
      je toestel. Wat anders is:</p>
      <ul>
        <li>In de app tellen we geen bezoeken: er zit geen meetscript in.</li>
        <li>Seintjes plant je telefoon zelf, als lokale melding. Je keuze (zaterdag of zondag)
        staat alleen op je toestel. Er is geen account en geen pushdienst, en er gaat niets
        naar ons. De herinnering voor één wedstrijd werkt net zo, in plaats van een
        agendabestand.</li>
        <li>Voor de melding van een algemene afgelasting leest de app één bestand van deze
        site. De hostingdienst ziet dan je IP-adres, zoals bij elk bezoek.</li>
        <li>Delen en kopiëren gaan via het deelmenu en het klembord van je telefoon.</li>
        <li>Verwijder je de app, dan verdwijnt alles wat hij bewaarde mee.</li>
      </ul>
      <h2>Bezoekers tellen</h2>
      <p>We tellen bezoeken met Cloudflare Web Analytics. Dat werkt zonder cookies,
      bewaart niets op je toestel en volgt je niet over sites heen. Het meetscript
      stuurt Cloudflare de bezochte pagina zonder het deel na het vraagteken (dus
      zonder plaats of teamnamen), de site waar je vandaan kwam, je browsertype en
      laadtijden. Wij zien alleen totalen, geen individuele bezoekers.</p>
      <h2>Wat we niet doen</h2>
      <ul>
        <li>Geen cookies, geen accounts, geen trackers die je volgen.</li>
        <li>Geen advertentienetwerken.</li>
        <li>Lettertypes en afbeeldingen komen van onze eigen server.</li>
      </ul>
      <h2>Hosting</h2>
      <p>De site draait op Cloudflare; tijdens de overstap ook nog op GitHub Pages.
      Beide kunnen voor beveiliging technische gegevens zoals je IP-adres loggen; zie de
      <a href="https://www.cloudflare.com/privacypolicy/" rel="noopener">privacyverklaring van Cloudflare</a>
      en de
      <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener">privacyverklaring van GitHub</a>.</p>
      <h2>Bewaartermijn en je rechten</h2>
      <p>Wij bewaren zelf niets over jou: er is geen database en er zijn geen logs van
      ons. Er valt bij ons dus niets in te zien, te verbeteren of te wissen. Open-Meteo,
      Cloudflare en GitHub bepalen hoe lang hun eigen serverlogs bewaard blijven; lees daarvoor hun
      verklaringen hierboven. Je hebt op grond van de AVG het recht op inzage,
      correctie en verwijdering bij hen, en je kunt een klacht indienen bij de
      <a href="https://www.autoriteitpersoonsgegevens.nl/" rel="noopener">Autoriteit Persoonsgegevens</a>.</p>
      <h2>Vragen</h2>
      <p>Hier komt een mailadres zodra mail op dit domein werkt. Tot die tijd noemen we
      liever geen adres dan een adres dat niet aankomt.</p>"""

NOT_FOUND = """      <h1>Buitenspel.</h1>
      <p>Deze pagina bestaat niet, of hij is afgelast. De vlag gaat omhoog, maar de
      check werkt gewoon.</p>
      <p>Deze link is niet komen opdagen. We spelen met tien man verder.</p>
      <ul class="doc-links">
        <li><a href="/">Check je wedstrijd</a></li>
        <li><a href="/plaatsen/">Alle plaatsen</a></li>
      </ul>"""


def sitemap() -> str:
    urls = [f"{BASE_URL}/", f"{BASE_URL}/plaatsen/", f"{BASE_URL}/stickers", f"{BASE_URL}/privacy"]
    if SPONSOR_LIVE:
        urls.insert(2, f"{BASE_URL}/sponsor")
    urls += [f"{BASE_URL}/plaatsen/{quote(slug(n))}" for n, _, _, _ in PLAATSEN]
    paginas = [(u, LASTMOD) for u in urls] + [(f"{BASE_URL}/park/{s}", PARK_LASTMOD) for s in parken()]
    body = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{d}</lastmod><changefreq>weekly</changefreq>"
        f"<priority>{'1.0' if i == 0 else '0.7'}</priority></url>"
        for i, (u, d) in enumerate(paginas)
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{body}
</urlset>
"""


def main() -> None:
    out = ROOT / "plaatsen"
    out.mkdir(exist_ok=True)
    for naam, prov, _, _ in PLAATSEN:
        (out / f"{slug(naam)}.html").write_text(place_page(naam, prov), encoding="utf-8")
    (out / "index.html").write_text(plaatsen_index(), encoding="utf-8")
    sponsor = ROOT / "sponsor.html"
    if SPONSOR_LIVE:
        sponsor.write_text(doc_page(
            "Adverteren en sponsoring",
            "Adverteren op IsHetAlAfgelast.nl: bereik amateurvoetballers in het weekend, regionaal en zonder pop-ups.",
            "/sponsor", SPONSOR), encoding="utf-8")
    elif sponsor.exists():
        sponsor.unlink()
    (ROOT / "privacy.html").write_text(doc_page(
        "Privacy", "Geen cookies, geen trackers. Zo gaat IsHetAlAfgelast.nl met je gegevens om.",
        "/privacy", PRIVACY), encoding="utf-8")
    (ROOT / "stickers.html").write_text(doc_page(
        "Henk-stickers", "Gratis stickers van scheidsrechter Henk voor je appgroep: afgelast, twijfel, spelen.",
        "/stickers", stickers_body()), encoding="utf-8")
    (ROOT / "404.html").write_text(doc_page(
        "Pagina niet gevonden", "Deze pagina bestaat niet.", "/404", NOT_FOUND, noindex=True), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    log.info("%d plaatspagina's + index, privacy, stickers, 404, sitemap (sponsor: %s)", len(PLAATSEN), SPONSOR_LIVE)


if __name__ == "__main__":
    main()
