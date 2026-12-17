"""Gallery / 404 / governance page checks (stdlib only)."""
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
DOCS = os.path.join(ROOT, "docs")
GALLERY_DIR = os.path.join(DOCS, "assets", "gallery")
IMAGES = [
    "sigil-spiral.jpg", "black-star.jpg", "crescent-sigil.jpg",
    "serpent.jpg", "contract.jpg", "jachin-boaz.jpg",
    "jachin-boaz-pillars.jpg", "houston-satanic-council-seal.jpg",
    "houston-gothic-arch.jpg",
]


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


class GalleryGovernanceTests(unittest.TestCase):
    def test_pages_and_images_exist(self):
        for page in ("gallery.html", "404.html", "governance.html"):
            self.assertTrue(os.path.isfile(os.path.join(DOCS, page)), page)
        for img in IMAGES:
            self.assertTrue(os.path.isfile(os.path.join(GALLERY_DIR, img)), img)

    def test_gallery_references_existing_images_with_alt(self):
        html = read(DOCS, "gallery.html")
        refs = re.findall(r'src="assets/gallery/([^"]+)"', html)
        self.assertEqual(sorted(refs), sorted(IMAGES))
        for ref in refs:
            self.assertTrue(os.path.isfile(os.path.join(GALLERY_DIR, ref)), ref)
        alts = re.findall(r'<img[^>]+alt="([^"]+)"', html)
        self.assertEqual(len(alts), len(IMAGES))
        self.assertTrue(all(len(a) > 20 for a in alts))
        for token in ("aria-live", "prefers-reduced-motion", "ArrowLeft",
                      "ArrowRight", "4000"):
            self.assertIn(token, html)

    def test_images_have_no_exif(self):
        for img in IMAGES:
            with open(os.path.join(GALLERY_DIR, img), "rb") as fh:
                data = fh.read()
            self.assertTrue(data.startswith(b"\xff\xd8"), img)  # JPEG SOI
            self.assertNotIn(b"Exif\x00\x00", data, img)

    def test_404_links_all_pages(self):
        html = read(DOCS, "404.html")
        for page in ("index.html", "tower.html", "gallery.html",
                     "governance.html"):
            self.assertIn(page, html)

    def test_nav_links_from_index_and_tower(self):
        for page in ("index.html", "tower.html"):
            html = read(DOCS, page)
            self.assertIn('href="gallery.html"', html, page)
            self.assertIn('href="governance.html"', html, page)

    def test_governance_content_and_boundaries(self):
        html = read(DOCS, "governance.html")
        for token in (
            "D3M13N", "CAPSULECRAFT™", "Erik Ivan Rivera",
            "houstonsataniccouncil.com", "airlink.houstonsataniccouncil.com",
            "NOT ATTACHED", "written agency agreement",
            "external_actions_enabled=false",
            "NIST SP 800-53", "29 U.S.C.", "794d",
            "18 U.S.C.", "3184", "Executive Order 13526", "793", "798",
            "22 CFR", "15 CFR", "Vinculum", "Potential Citizen",
            "Not legal advice", "no classified material",
        ):
            self.assertIn(token, html, token)
        # Claimed mark only: never present the mark as registered.
        self.assertNotIn("CAPSULECRAFT®", html)

    def test_no_dob_or_credentials_published(self):
        # No full birth date (MM/DD/YYYY or YYYY-MM-DD birth pattern) and
        # no credential-looking assignments in the new pages / README.
        dob = re.compile(r"\b\d{2}/\d{2}/(?:19|20)\d{2}\b")
        cred = re.compile(
            r"(?i)(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S+")
        for name in ("gallery.html", "404.html", "governance.html"):
            html = read(DOCS, name)
            self.assertIsNone(dob.search(html), name)
            self.assertIsNone(cred.search(html), name)
        readme = read(ROOT, "README.md")
        self.assertIsNone(dob.search(readme), "README.md")


if __name__ == "__main__":
    unittest.main()
