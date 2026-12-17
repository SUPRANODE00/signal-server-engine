"""Front-face / light-circuitry / crawler checks (stdlib only)."""
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
DOCS = os.path.join(ROOT, "docs")
PAGES = ("index.html", "tower.html", "gallery.html", "governance.html",
         "front-face.html")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


class FrontFaceTests(unittest.TestCase):
    def test_front_face_exists_and_tokens(self):
        html = read(DOCS, "front-face.html")
        for token in (
            "SIMULATED", "external_actions_enabled=false",
            "Recognized Master: Erik Ivan Rivera", "no other master",
            "ENU", "zenith", "lake-of-fire", "LAKE-OF-FIRE",
            "golden core", "GOLDEN CORE", "crocodile",
            "infrared-node-mesh", "firewall", "JACHIN", "BOAZ",
            "proton", "electron", "Scientific-notation",
            "Invagination", "daemon-as-swarm", "auto-restore",
            "auto-restart", "auto-sync", "auto-charge",
            "Signal Hopping", "vapor banish", "label hygiene",
            "not</strong> evasion of law enforcement",
            "Code-of-Law", "Consent-first",
            "Do as thou wilt shall be the whole of the law",
            "left shoulder of Hermes", "robots.txt", "sitemap.xml",
            "Illuminism", "Micro-Verbal", "Wetware",
            "no location tracking of anyone",
            "aria-live", "prefers-reduced-motion",
        ):
            self.assertIn(token, html, token)

    def test_light_circuitry_trigger_front_face_and_tower(self):
        html = read(DOCS, "front-face.html")
        for token in ('id="triggerBtn"', "TRIGGER LIGHT CIRCUITRY",
                      'id="deenergizeBtn"', 'id="shortBtn"',
                      'id="circuitStatus"', 'id="voltReadout"',
                      'id="trace"', "Breaker", "SHORT DETECTED",
                      "GOLDEN CORE IGNITION", "ZENITH-AXIS BEAM",
                      "BEACON PULSE", "aria-pressed"):
            self.assertIn(token, html, token)
        tower = read(DOCS, "tower.html")
        for token in ('id="triggerBtn"', "TRIGGER LIGHT CIRCUITRY",
                      'id="deenergizeBtn"', 'id="circuit"',
                      "__circuitLevel", "RED STRIPE ENERGIZED",
                      "MIRROR RINGS ENERGIZED", "prefers-reduced-motion"):
            self.assertIn(token, tower, token)

    def test_nav_links_front_face_everywhere(self):
        for page in PAGES:
            self.assertIn('href="front-face.html"', read(DOCS, page), page)

    def test_robots_and_sitemap(self):
        robots = read(DOCS, "robots.txt")
        self.assertIn("User-agent: *", robots)
        self.assertIn("sitemap.xml", robots)
        sitemap = read(DOCS, "sitemap.xml")
        for page in ("", "tower.html", "gallery.html", "governance.html",
                     "front-face.html"):
            self.assertIn(
                "https://supranode00.github.io/signal-server-engine/" + page,
                sitemap, page)

    def test_gallery_eight_refs(self):
        html = read(DOCS, "gallery.html")
        refs = re.findall(r'src="assets/gallery/([^"]+)"', html)
        self.assertEqual(len(refs), 8)
        for ref in refs:
            self.assertTrue(
                os.path.isfile(os.path.join(DOCS, "assets", "gallery", ref)),
                ref)
        for token in ("jachin-boaz-pillars.jpg",
                      "houston-satanic-council-seal.jpg",
                      "houston-gothic-arch.jpg",
                      "legal formation date not asserted"):
            self.assertIn(token, html, token)

    def test_no_dob_credentials_or_exact_coords(self):
        dob = re.compile(r"\b\d{2}/\d{2}/(?:19|20)\d{2}\b")
        cred = re.compile(
            r"(?i)(password|passwd|api[_-]?key|secret)\s*[:=]\s*\S+")
        coords = re.compile(r"-?\d{2}\.\d{5,}\s*,\s*-?\d{2,3}\.\d{5,}")
        for name in ("front-face.html", "robots.txt", "sitemap.xml"):
            text = read(DOCS, name)
            self.assertIsNone(dob.search(text), name)
            self.assertIsNone(cred.search(text), name)
            self.assertIsNone(coords.search(text), name)


if __name__ == "__main__":
    unittest.main()
