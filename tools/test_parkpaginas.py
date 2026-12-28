import tempfile
import unittest
from pathlib import Path

import gen_pages
from build_site import add_web_pages, build_site

ROOT = Path(__file__).resolve().parents[1]


class ParkPageTest(unittest.TestCase):
    def test_site_gets_short_paths_and_unique_park_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            build_site(ROOT, site)
            add_web_pages(site)
            home = (site / "index.html").read_text(encoding="utf-8")
            for name in ("ig", "yt", "tt"):
                self.assertEqual((site / f"{name}.html").read_text(encoding="utf-8"), home)
            pages = {p.stem: p.read_text(encoding="utf-8") for p in (site / "park").glob("*.html")}
            self.assertEqual(set(pages), set(gen_pages.parken()))
            self.assertEqual(len(set(pages.values())), len(pages))
            sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
            for slug, page in pages.items():
                self.assertIn("Gaat het door op", page)
                self.assertIn('class="henk-link"', page)  # app.js rekent op deze knop
                self.assertIn("© OpenStreetMap-bijdragers</a> (ODbL)", page)
                self.assertIn(f'rel="canonical" href="https://www.ishetalafgelast.nl/park/{slug}"', page)
                self.assertIn(f"/park/{slug}</loc>", sitemap)
            self.assertFalse((site / "proef").exists())

    def test_street_names_and_other_sports_get_no_page(self):
        parken = gen_pages.parken().values()
        names = {p["naam"] for p in parken}
        self.assertFalse([n for n in names if n.startswith("Velden aan")])
        fout = ("Basic-Fit", "Buitenbad", "gymzaal", "Sportzaal", "Squashbanen", "Volley2Beach", "HealthCity",
                "David Lloyd, Rotterdam Blijdorp", "Openluchtbad Zaamslag", "Neptunusbad", "Ons Statenbad",
                "T.C. Tilburg", "TPC Bunde", "TPC Gilze", "T.V. Epe", "L.T.V. Munsel", "C.K.V. Oranje Wit",
                "G.M.H.C.", "Klimbos Apeldoorn", "KNVB Sportcentrum", "Johan Cruijff ArenA", "Sportpark")
        self.assertEqual(names & set(fout), set())
        clubs = [c for p in parken for c in p["clubs"]]
        self.assertFalse([c for c in clubs if "Boules" in c or "Tennis" in c or "Aikido" in c])
        self.assertIn("VV Gilze", names)  # tennisnaam vervangen door de voetbalclub
        self.assertIn("VV Oldenzaal", names)  # "zaal" in een plaatsnaam is geen sportzaal

    def test_places_near_the_border_are_dutch(self):
        parken = gen_pages.parken().values()
        self.assertFalse({p["plaats"] for p in parken} & {"Veldwezelt", "Millen", "Suderwick", "Tüddern"})
        plaats = {p["naam"]: p["plaats"] for p in parken}
        self.assertEqual(plaats["DZSV"], "Dinxperlo")

    def test_date_is_written_out(self):
        self.assertEqual(gen_pages.datum("2026-11-18"), "18 november 2026")


if __name__ == "__main__":
    unittest.main()
