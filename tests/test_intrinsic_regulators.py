"""Intrinsic-regulators essential mapping checks (stdlib only)."""
import io
import os
import unittest
import wave

from api.intrinsic_regulators import (
    BODY_NODE_LOCK_F, REGISTRY, auto_synchronize, binary_conversion,
    byte_tones, discovery, ev_to_joules, f_to_c, joules_to_calories,
    node_lock, period_ns, photon_ev, radius_sweep, timer_recognition,
    wav_bytes,
)

ROOT = os.path.join(os.path.dirname(__file__), "..")
DOCS = os.path.join(ROOT, "docs")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


class IntrinsicRegulatorTests(unittest.TestCase):
    def test_registry_covers_all_domains(self):
        domains = {r.domain for r in REGISTRY}
        self.assertEqual(domains, {"intrinsic", "dielectric", "iot",
                                   "telemetry", "radiograph", "zenith-axis"})
        for r in REGISTRY:
            self.assertEqual(r.registry_agent, "REG-AGENT-01")
            self.assertEqual(r.status, "SIMULATED")
            self.assertTrue(r.receptive_sensor)

    def test_discovery_boundaries(self):
        d = discovery()
        self.assertTrue(d["simulated"])
        self.assertFalse(d["external_actions_enabled"])
        self.assertEqual(d["zenith_axis_height_m"], 1.778)
        self.assertTrue(any("No RF transmission" in b for b in d["boundaries"]))
        self.assertTrue(any("not medical imaging" in b for b in d["boundaries"]))

    def test_thermo_ev_calorie_node_lock(self):
        self.assertAlmostEqual(f_to_c(98.6), 37.0, places=6)
        self.assertTrue(node_lock(BODY_NODE_LOCK_F)["locked"])
        self.assertFalse(node_lock(90.0)["locked"])
        self.assertAlmostEqual(photon_ev(440), 4.135667696e-15 * 440)
        self.assertAlmostEqual(joules_to_calories(ev_to_joules(1.0)),
                               1.602176634e-19 / 4.184)
        self.assertAlmostEqual(period_ns(440), 1e9 / 440)

    def test_timer_recognition_bands(self):
        out = timer_recognition([500, 5_000, 5_000_000, 2_000_000_000])
        self.assertEqual(out["count"], 4)
        self.assertEqual(out["bands"]["sub-microsecond"], 1)
        self.assertEqual(out["bands"]["millisecond"], 1)

    def test_binary_conversion_and_wav(self):
        conv = binary_conversion("ZENITH-01")
        self.assertEqual(conv["bytes"], 9)
        self.assertEqual(conv["hex"], b"ZENITH-01".hex())
        self.assertEqual(len(byte_tones("ZENITH-01")), 9)
        raw = wav_bytes("ZENITH-01")
        self.assertTrue(raw.startswith(b"RIFF"))
        with wave.open(io.BytesIO(raw)) as wav:
            self.assertEqual(wav.getnchannels(), 1)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertGreater(wav.getnframes(), 0)

    def test_radius_sweep_and_sync(self):
        sweep = radius_sweep(0)
        self.assertTrue(sweep["simulated"])
        self.assertFalse(sweep["external_actions_enabled"])
        ids = [h["id"] for h in sweep["hits"]]
        self.assertIn("SENSOR-SOLAR", ids)
        sync = auto_synchronize(12)
        self.assertIn("SENSOR-ZENITH", sync["sensors_seen"])

    def test_page_tokens_and_consent_gates(self):
        html = read(DOCS, "intrinsic-regulators.html")
        for token in (
            "SIMULATED", "external_actions_enabled=false", "REG-AGENT-01",
            "intrinsic regulators", "dielectrics", "IoT", "telemetry",
            "radiograph", "zenith axis", "98.6", "electron-volt",
            "calorie", "nanosecond", "INITIATE RADIUS SWEEP",
            "AUTO-SYNCHRONIZE", "LAB STREAM RADIUS WATCH", "SHADOWED",
            "EXTERNALIZE THRU SPEAKER", "DOWNLOAD .WAV",
            "CONSENT: START MIC", "CONSENT: START CAMERA",
            "INITIATE ORB FORMATION", "no RF", "not medical imaging",
            "not a created organism", "live-phone-call-emulator",
            "Recognized Master: Erik Ivan Rivera", "aria-live",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, html, token)
        # Devices start only from consent buttons; no auto-start on load.
        self.assertEqual(html.count("getUserMedia"), 2)

    def test_nav_and_sitemap(self):
        self.assertIn('href="intrinsic-regulators.html"',
                      read(DOCS, "index.html"))
        self.assertIn("intrinsic-regulators.html", read(DOCS, "sitemap.xml"))


if __name__ == "__main__":
    unittest.main()
