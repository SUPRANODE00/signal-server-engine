import asyncio
import hashlib
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("LEDGER_PATH", os.path.join(_tmp, "ledger.jsonl"))
os.environ.setdefault("LEDGER_DB_PATH", os.path.join(_tmp, "ledger.db"))

from api import mirror_pipeline as mp  # noqa: E402
import api.daemon_server as daemon  # noqa: E402

REGISTRY_PATH = os.path.join(
    os.path.dirname(__file__), "..", "registry",
    "service-contact-points.json")


class GeometryTests(unittest.TestCase):
    def test_oscillation_endpoints_and_midpoint(self):
        period = 3600.0
        self.assertAlmostEqual(mp.diagonal_angle_deg(0, period), 45.0)
        self.assertAlmostEqual(
            mp.diagonal_angle_deg(period / 4, period), 90.0)  # zenith-upward
        self.assertAlmostEqual(
            mp.diagonal_angle_deg(period / 2, period), 45.0)
        self.assertAlmostEqual(
            mp.diagonal_angle_deg(3 * period / 4, period), 0.0)  # ateh-malkuth
        self.assertAlmostEqual(mp.diagonal_angle_deg(period, period), 45.0)

    def test_oscillation_bounds_over_full_period(self):
        for i in range(721):
            theta = mp.diagonal_angle_deg(i * 5.0, 3600.0)
            self.assertGreaterEqual(theta, 0.0)
            self.assertLessEqual(theta, 90.0)

    def test_access_window_poles_and_complement(self):
        zenith = mp.access_window(900.0, 3600.0)
        self.assertEqual(zenith["pole"], "ZENITH_UPWARD")
        self.assertAlmostEqual(zenith["access_fraction"], 1.0)
        self.assertAlmostEqual(zenith["absolute_zenith_angle_deg"], 0.0)
        earth = mp.access_window(2700.0, 3600.0)
        self.assertEqual(earth["pole"], "ATEH_MALKUTH")
        self.assertAlmostEqual(earth["access_fraction"], 0.0)
        self.assertAlmostEqual(earth["absolute_zenith_angle_deg"], 90.0)
        diag = mp.access_window(0.0, 3600.0)
        self.assertEqual(diag["pole"], "DIAGONAL")
        self.assertAlmostEqual(
            diag["theta_diagonal_deg"]
            + diag["absolute_zenith_angle_deg"], 90.0)
        self.assertTrue(diag["simulation"])
        self.assertFalse(diag["external_actions_enabled"])

    def test_invalid_geometry_inputs_rejected(self):
        with self.assertRaises(ValueError):
            mp.diagonal_angle_deg(float("inf"))
        with self.assertRaises(ValueError):
            mp.diagonal_angle_deg(0.0, period_seconds=0)
        with self.assertRaises(ValueError):
            mp.diagonal_coordinates(-1.0, 45.0)
        with self.assertRaises(ValueError):
            mp.diagonal_coordinates(1.0, 91.0)

    def test_diagonal_coordinates_zenith_and_earth_plane(self):
        top = mp.diagonal_coordinates(mp.ZENITH_AXIS_HEIGHT_M, 90.0)
        self.assertAlmostEqual(top["enu_m"]["up"], 1.778)
        self.assertAlmostEqual(top["enu_m"]["east"], 0.0)
        self.assertAlmostEqual(top["enu_m"]["north"], 0.0)
        ground = mp.diagonal_coordinates(2.0, 0.0, azimuth_deg=90.0)
        self.assertAlmostEqual(ground["enu_m"]["up"], 0.0)
        self.assertAlmostEqual(ground["enu_m"]["east"], 2.0)
        diag = mp.diagonal_coordinates(2.0, 45.0)
        self.assertAlmostEqual(
            diag["enu_m"]["up"], 2.0 * math.sin(math.radians(45)))
        self.assertTrue(diag["simulation"])

    def test_zenith_axis_height(self):
        axis = mp.zenith_axis()
        self.assertEqual(axis["height_m"], 1.778)
        self.assertEqual(axis["zenith_point_enu_m"]["up"], 1.778)


class ReflectiveTunnelTests(unittest.TestCase):
    def _record(self, **overrides):
        rec = {
            "event_id": "CALL-000001",
            "node_id": "ZENITH-01",
            "rotation": "CW_ORIGIN",
            "session_id": "SESSION-TEST",
            "state": "IDLE",
            "simulation": True,
            "carrier_registered": False,
            "session_established": False,
            "media_verified": False,
            "connection_verified": False,
            "previous_hash": "0" * 64,
            "event_hash": "a" * 64,
            "sha256_chain": "a" * 64,
            "external_actions_enabled": False,
        }
        rec.update(overrides)
        return rec

    def test_reflect_node_swaps_origin_reciprocal(self):
        origin = mp.reflect_node("ZENITH-01")
        self.assertEqual(origin["mirror_node_id"], "SOLAR-02")
        self.assertEqual(origin["mirror_rotation"], "CCW_RECIPROCAL")
        recip = mp.reflect_node("SOLAR-02")
        self.assertEqual(recip["mirror_node_id"], "ZENITH-01")
        self.assertEqual(recip["mirror_rotation"], "CW_ORIGIN")
        with self.assertRaises(ValueError):
            mp.reflect_node("NOPE-99")

    def test_reflection_preserves_hash_linkage(self):
        mirrored = mp.reflect_event(self._record())
        self.assertEqual(mirrored["node_id"], "SOLAR-02")
        self.assertEqual(mirrored["previous_hash"], "a" * 64)
        self.assertEqual(mirrored["mirrored_from_event_hash"], "a" * 64)
        payload = {k: v for k, v in mirrored.items()
                   if k not in ("mirror_hash", "event_hash")}
        expected = hashlib.sha256(
            (json.dumps(payload, sort_keys=True) + "a" * 64).encode()
        ).hexdigest()
        self.assertEqual(mirrored["mirror_hash"], expected)
        self.assertEqual(mirrored["event_hash"], expected)
        # Reflecting back extends the same chain from the mirror hash.
        back = mp.reflect_event({**mirrored, "event_id": "CALL-000002"})
        self.assertEqual(back["node_id"], "ZENITH-01")
        self.assertEqual(back["previous_hash"], mirrored["mirror_hash"])

    def test_unverified_active_claim_rejected_in_reflection(self):
        mirrored = mp.reflect_event(self._record(
            state="ACTIVE", connection_verified=True))
        self.assertFalse(mirrored["connection_verified"])
        self.assertEqual(mirrored["claim_status"],
                         "UNVERIFIED_CLAIM_REJECTED")
        self.assertTrue(mirrored["simulation"])
        self.assertFalse(mirrored["external_actions_enabled"])

    def test_fully_proven_record_reflects_verified(self):
        mirrored = mp.reflect_event(self._record(
            state="ACTIVE", simulation=False, carrier_registered=True,
            session_established=True, media_verified=True,
            connection_verified=True))
        self.assertTrue(mirrored["connection_verified"])
        self.assertEqual(mirrored["claim_status"], "VERIFIED_REFLECTION")
        # The mirror model itself stays labelled simulated.
        self.assertTrue(mirrored["simulation"])

    def test_reflection_requires_hash_and_known_node(self):
        with self.assertRaises(ValueError):
            mp.reflect_event(self._record(event_hash=None,
                                          sha256_chain=None))
        with self.assertRaises(ValueError):
            mp.reflect_event(self._record(node_id="GHOST-00"))


class CompartmentTests(unittest.TestCase):
    def test_default_config_valid(self):
        result = mp.validate_pipeline_config(mp.default_pipeline_config())
        self.assertTrue(result["valid"])
        self.assertEqual(result["violations"], [])

    def test_validator_rejects_violations(self):
        bad_configs = [
            {"external_actions_enabled": True},
            {"consent_first": False},
            {"credentials_host_env_only": False},
            {"credentials_in_chat_or_git": True},
            {"simulated_labelled": False},
            {"simulation_presented_as_live": True},
            {"browser_can_declare_active": True},
            {"fabricated_telemetry": True},
            {"lawful_advocacy_only": False},
            {"stop_revokes_autonomy": False},
            {"agency_endpoints_attached": True},
            {"provider_partnership_claimed": True},
        ]
        for cfg in bad_configs:
            result = mp.validate_pipeline_config(cfg)
            self.assertFalse(result["valid"], cfg)
            self.assertTrue(result["violations"], cfg)

    def test_rules_cover_required_boundaries(self):
        ids = {r["id"] for r in mp.CODE_OF_LAW_RULES}
        self.assertTrue({
            "consent-first", "external-actions-disabled",
            "credentials-host-env-only", "simulated-labelled",
            "browser-cannot-declare-active", "lawful-advocacy-only",
            "stop-revokes-autonomy",
        } <= ids)


class ConversionStageTests(unittest.TestCase):
    def test_stages_ordered_and_fail_closed(self):
        ids = [s["id"] for s in mp.CONVERSION_STAGES]
        self.assertEqual(ids, [
            "sip-signaling", "pbx-session-state", "rtp-media-statistics",
            "webrtc-browser-media", "telemetry-json", "signed-ledger",
            "front-facing-display",
        ])
        for stage in mp.CONVERSION_STAGES:
            self.assertIn(stage["honest_state"],
                          ("SIMULATED", "UNAVAILABLE"))
            self.assertTrue(stage["input_format"])
            self.assertTrue(stage["output_format"])
            self.assertTrue(stage["conversion_method"])
            self.assertTrue(stage["fail_closed_rule"])

    def test_measurement_conversion_never_fabricates(self):
        empty = mp.convert_measurement_stage(None)
        self.assertIsNone(empty["latency_ms"])
        self.assertIsNone(empty["jitter_ms"])
        self.assertIsNone(empty["packet_loss_pct"])
        self.assertFalse(empty["media_verified"])
        self.assertEqual(empty["telemetry_source"], "UNAVAILABLE")
        self.assertFalse(empty["connection_verified"])
        invalid = mp.convert_measurement_stage(
            {"latency_ms": -5, "jitter_ms": "x", "packet_loss_pct": 250})
        self.assertIsNone(invalid["latency_ms"])
        self.assertIsNone(invalid["jitter_ms"])
        self.assertIsNone(invalid["packet_loss_pct"])
        measured = mp.convert_measurement_stage(
            {"latency_ms": 14.8, "jitter_ms": 2.07,
             "packet_loss_pct": 0.0})
        self.assertEqual(measured["jitter_ms"], 2.07)
        self.assertEqual(measured["packet_loss_pct"], 0.0)  # measured 0 kept
        self.assertTrue(measured["media_verified"])
        # Even measured media alone never verifies a connection here.
        self.assertFalse(measured["connection_verified"])


class MirrorStatusTests(unittest.TestCase):
    def test_status_honest_flags_and_planes(self):
        status = mp.mirror_status(t_seconds=900.0)
        self.assertTrue(status["simulation"])
        self.assertFalse(status["connection_verified"])
        self.assertFalse(status["external_actions_enabled"])
        self.assertEqual(status["agency_endpoints"], "NOT_ATTACHED")
        self.assertEqual(status["provider_endpoints"], "NOT_ATTACHED")
        self.assertTrue(status["planes"]["FRONT_FACING"])
        self.assertTrue(status["planes"]["BACKPLANE"])
        for entries in status["planes"].values():
            for entry in entries:
                self.assertFalse(entry["external_actions_enabled"])
                if entry["id"] == "ionos-php-bridge":
                    self.assertEqual(
                        entry["status"],
                        "EXISTING_ACCOUNT_PAYMENT_PENDING")
                else:
                    self.assertIn(entry["status"],
                                  ("NOT_ATTACHED", "NOT_PROVISIONED"))
        self.assertEqual(status["oscillating_access"]["pole"],
                         "ZENITH_UPWARD")
        self.assertEqual(status["sap_medium"]["honest_state"],
                         "SYMBOLIC_ONLY")
        self.assertFalse(status["sap_medium"]["connection_verified"])
        self.assertTrue(
            status["code_of_law_compartment"]
            ["default_config_validation"]["valid"])

    def test_plane_registry_ids_exist_in_registry(self):
        with open(REGISTRY_PATH, encoding="utf-8") as f:
            registry_ids = {e["id"] for e in json.load(f)["entries"]}
        for entry in mp.PLANE_ENTRIES:
            if entry["registry_id"] is not None:
                self.assertIn(entry["registry_id"], registry_ids)

    def test_endpoint_direct_coroutine(self):
        result = asyncio.run(daemon.mirror_pipeline_status(
            t=2700.0, period=3600.0))
        self.assertTrue(result["simulation"])
        self.assertFalse(result["connection_verified"])
        self.assertFalse(result["external_actions_enabled"])
        self.assertEqual(result["oscillating_access"]["pole"],
                         "ATEH_MALKUTH")
        self.assertEqual(len(result["conversion_stages"]), 7)


if __name__ == "__main__":
    unittest.main()
