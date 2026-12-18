"""Intrinsic-regulators essential mapping checks (stdlib only)."""
import io
import os
import unittest
import wave

from api.intrinsic_regulators import (
    BAPHOMET_COMPLEX, BODY_NODE_LOCK_F, OSS_ACRONYMS, OSS_COMMANDS,
    OSS_JOBS, OSS_RESERVATION_TIERS, OSS_TASKS, REGISTRY,
    auto_synchronize, binary_conversion, byte_tones, discovery,
    ev_to_joules, f_to_c, joules_to_calories, node_lock, oss_command,
    period_ns, photon_ev, radius_sweep, timer_recognition, wav_bytes,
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

    def test_oss_essentials_integrated(self):
        self.assertEqual(len(OSS_TASKS), 7)
        self.assertEqual(len(OSS_JOBS), 4)
        self.assertEqual(len(OSS_COMMANDS), 6)
        self.assertEqual(len(OSS_RESERVATION_TIERS), 5)
        for key in ("OSS", "B2B", "RF", "OTA", "CPU", "EGRESS",
                    "INGRESS", "CRUX"):
            self.assertIn(key, OSS_ACRONYMS)
        self.assertTrue(any("subzero-backplane" in s
                            for s in BAPHOMET_COMPLEX))
        status = oss_command("oss status")
        self.assertTrue(status["simulated"])
        self.assertFalse(status["external_actions_enabled"])
        emit = oss_command("oss emit zenith")
        self.assertFalse(emit["rf_emitted"])
        self.assertEqual(oss_command("oss reserve 5")["reserved"],
                         "tier-5-zenith")
        self.assertIn("error", oss_command("oss rm -rf /"))
        html = read(DOCS, "intrinsic-regulators.html")
        for token in ("Operable Synthesis Server", "oss emit zenith",
                      "oss radar antipode", "oss spine align b2b",
                      "oss atlantis surface", "subzero-backplane",
                      "Trinity-declination", "inverted cruX",
                      "Horns of a Rebel", "union-of-opposites",
                      "antipodal-radar", "egress/ingress",
                      "never executes untrusted input"):
            self.assertIn(token, html, token)

    def test_zero_adaptive_backbone(self):
        from api.potential_backbone import (ZeroAdaptiveComplex,
                                            fold_pair, prefix,
                                            signed_address)
        self.assertEqual(prefix(-9), "-9")
        self.assertEqual(prefix(9), "+9")
        self.assertEqual(prefix(0), "0")
        self.assertEqual(signed_address("SUBZERO", -9), "-9:SUBZERO")
        zero = ZeroAdaptiveComplex()
        route = zero.route(-9, 9)
        self.assertIn("0:ZERO-ADAPTIVE-00", route["detail"])
        self.assertEqual(zero.crossings, 1)
        self.assertTrue(fold_pair(-7, 7)["balanced"])
        self.assertFalse(zero.backbone()["external_actions_enabled"])
        zero.stop()
        self.assertIn("STOPPED", zero.route(-1, 1)["detail"])
        html = read(DOCS, "intrinsic-regulators.html")
        for token in ("ZERO-ADAPTIVE-00", "ROUTE THROUGH ZERO",
                      "negative circuitry", "positive circuitry"):
            self.assertIn(token, html, token)

    def test_complex_variable_domains(self):
        from api.complex_variables import (describe, sap_union,
                                           total_potential)
        self.assertEqual(describe("GITHUB")["z"], "+9+5i")
        self.assertEqual(describe("SAP")["state"], "SIMULATED")
        self.assertIn("no FINRA registration",
                      describe("FINRA")["evidence"])
        self.assertIn("NOT submitted", describe("FCC")["profile"])
        total = total_potential()
        self.assertEqual(total["z_total"], "+22+36i")
        self.assertFalse(total["external_actions_enabled"])
        self.assertEqual(sap_union(5, -5)["band"], "EQUILIBRIUM")
        html = read(DOCS, "intrinsic-regulators.html")
        for token in ("COMPLEX-VARIABLE", "SUPRANODE00", "FINRA",
                      "SAP UNION AT 1.778"):
            self.assertIn(token, html, token)

    def test_service_accounts_and_reserve(self):
        from api.service_accounts import registry, reserve_adjustment
        reg = registry()
        self.assertFalse(reg["filed"])
        self.assertEqual(reg["accounts"]["SAP_ARIBA"]["status"],
                         "READY_TO_FILE")
        self.assertEqual(reg["accounts"]["FINRA"]["status"],
                         "BLOCKED_ELIGIBILITY")
        self.assertEqual(reg["accounts"]["SAP_FIORI"]["status"],
                         "BLOCKED_ENTITLEMENT")
        good = reserve_adjustment(57.5, 1.0)
        self.assertEqual((good["tier"], good["reserve_percent"]),
                         ("GOOD", 25))
        broken = reserve_adjustment(85.1, 0.2)
        self.assertEqual(broken["assurance"], "SUSPENDED")
        self.assertGreater(broken["reserve_percent"], 10)
        html = read(DOCS, "intrinsic-regulators.html")
        for token in ("STATE-SIDE SERVICE ACCOUNTS", "READY_TO_FILE",
                      "INITIATE RESERVE ADJUSTMENT"):
            self.assertIn(token, html, token)

    def test_dns_recognition_alignment(self):
        from api.dns_recognition import parse_dig, recognition
        r = recognition()
        self.assertTrue(r["recognition_enabled"])
        self.assertFalse(r["ftp_recognized"])
        self.assertFalse(r["dns_changed"])
        self.assertEqual(len(r["records"]), 7)
        states = {a["record"]: a["state"]
                  for a in r["alignment_attachments"]}
        self.assertEqual(states["ftp.xeper.info"], "NOT_RESOLVED")
        parsed = parse_dig(
            "xeper.info. 3600 IN A 208.94.116.32\n"
            "xeper.info. 3600 IN MX 0 mx-fwd-1.nearlyfreespeech.net.")
        self.assertEqual([p["type"] for p in parsed], ["A", "MX"])
        html = read(DOCS, "intrinsic-regulators.html")
        for token in ("DNS RECOGNITION", "XEPER.INFO", "NOT_RESOLVED"):
            self.assertIn(token, html, token)

    def test_nav_and_sitemap(self):
        self.assertIn('href="intrinsic-regulators.html"',
                      read(DOCS, "index.html"))
        self.assertIn("intrinsic-regulators.html", read(DOCS, "sitemap.xml"))


if __name__ == "__main__":
    unittest.main()
