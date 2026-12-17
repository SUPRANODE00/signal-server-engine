"""PHP bridge encoding vectors.

The IONOS PHP bridge must hash byte-identical payloads to the Python
daemon: json.dumps(payload, sort_keys=True) with default separators
(', ' and ': '), ensure_ascii escaping, and float repr formatting
(0.0 -> "0.0"). ionos_web/ionos_api_bridge.php implements this as
python_json_encode().

PHP is not available in this build environment, so `php -l` and a live
PHP run are UNVERIFIED here. Instead this test simulates the PHP
algorithm step-for-step in Python and asserts it reproduces the exact
strings/hashes Python produces, and statically checks the bridge file
for the required safeguards. Run `php -l ionos_web/ionos_api_bridge.php`
on any PHP 8 host before deploying.
"""
import hashlib
import json
import os
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
BRIDGE = os.path.join(ROOT, "ionos_web", "ionos_api_bridge.php")
CONFIG_EXAMPLE = os.path.join(ROOT, "ionos_web", "bridge_config.example.php")


# --- Step-for-step simulation of the PHP python_json_encode() -----------
def _php_float(value):
    # PHP json_encode (serialize_precision=-1) shortest round-trip, then
    # the bridge normalizes exponent form and appends ".0" if bare.
    encoded = repr(float(value))
    if "e" in encoded or "E" in encoded:
        mantissa, exponent = encoded.replace("E", "e").split("e", 1)
        if mantissa.endswith(".0"):
            mantissa = mantissa[:-2]
        sign = "+"
        if exponent[:1] in ("-", "+"):
            sign, exponent = exponent[0], exponent[1:]
        return mantissa + "e" + sign + exponent.rjust(2, "0")
    if "." not in encoded:
        encoded += ".0"
    return encoded


def _php_string(value):
    out = '"'
    for ch in value:
        cp = ord(ch)
        if ch == '"':
            out += '\\"'
        elif ch == "\\":
            out += "\\\\"
        elif cp == 0x08:
            out += "\\b"
        elif cp == 0x09:
            out += "\\t"
        elif cp == 0x0A:
            out += "\\n"
        elif cp == 0x0C:
            out += "\\f"
        elif cp == 0x0D:
            out += "\\r"
        elif 0x20 <= cp < 0x7F:
            out += ch
        elif cp <= 0xFFFF:
            out += "\\u%04x" % cp
        else:
            cp -= 0x10000
            out += "\\u%04x\\u%04x" % (0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF))
    return out + '"'


def php_python_json_encode(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _php_float(value)
    if isinstance(value, str):
        return _php_string(value)
    if isinstance(value, list):
        return "[" + ", ".join(php_python_json_encode(v) for v in value) + "]"
    parts = [
        _php_string(str(k)) + ": " + php_python_json_encode(value[k])
        for k in sorted(value)
    ]
    return "{" + ", ".join(parts) + "}"


RECORD_1 = {
    "event_id": "CALL-000001", "node_id": "ZENITH-01",
    "rotation": "CW_ORIGIN", "session_id": "SESSION-ABC123",
    "event": "CALL_ACTIVE", "state": "ACTIVE",
    "timestamp_utc": "2026-12-17T10:00:00.000Z",
    "monotonic_sec": 1234.5678, "source": "SIMULATION_ENGINE",
    "duration_seconds": 0.0, "latency_ms": 11.4, "jitter_ms": 1.6,
    "packet_loss_pct": 0.0, "connection_verified": False,
    "external_actions_enabled": False,
}
RECORD_1_JSON = (
    '{"connection_verified": false, "duration_seconds": 0.0, '
    '"event": "CALL_ACTIVE", "event_id": "CALL-000001", '
    '"external_actions_enabled": false, "jitter_ms": 1.6, '
    '"latency_ms": 11.4, "monotonic_sec": 1234.5678, '
    '"node_id": "ZENITH-01", "packet_loss_pct": 0.0, '
    '"rotation": "CW_ORIGIN", "session_id": "SESSION-ABC123", '
    '"source": "SIMULATION_ENGINE", "state": "ACTIVE", '
    '"timestamp_utc": "2026-12-17T10:00:00.000Z"}'
)
RECORD_1_HASH = "740b36bd4553283d3aca8f0e01d0bce769201d8eedf899a75eece1e3178c4811"

RECORD_2 = dict(
    RECORD_1,
    event_id="CALL-000002", node_id="ANDROID-EDGE-01",
    rotation="DEVICE_OBSERVER", event="CALL_RINGING", state="RINGING",
    monotonic_sec=1765965600.1234, source="ANDROID_TELECOM_OBSERVER",
    latency_ms=0.0, jitter_ms=0.0, connection_verified=True,
)
RECORD_2_HASH = "cef37829ab7a5565ed732f00c15c731e00bbdcfb386630edadc18f5fda245f89"


class PhpEncodingVectorTests(unittest.TestCase):
    def test_record_1_exact_string_and_hash(self):
        self.assertEqual(php_python_json_encode(RECORD_1), RECORD_1_JSON)
        self.assertEqual(json.dumps(RECORD_1, sort_keys=True), RECORD_1_JSON)
        digest = hashlib.sha256(
            (php_python_json_encode(RECORD_1) + "0" * 64).encode()
        ).hexdigest()
        self.assertEqual(digest, RECORD_1_HASH)

    def test_record_2_chain_continues(self):
        self.assertEqual(
            php_python_json_encode(RECORD_2),
            json.dumps(RECORD_2, sort_keys=True),
        )
        digest = hashlib.sha256(
            (php_python_json_encode(RECORD_2) + RECORD_1_HASH).encode()
        ).hexdigest()
        self.assertEqual(digest, RECORD_2_HASH)

    def test_float_formatting(self):
        for value in (0.0, 11.4, 1.6, 1234.5678, 1765965600.1234,
                      60000.0, 0.14, 2.5, 100.0):
            self.assertEqual(_php_float(value), json.dumps(value), value)
        self.assertEqual(_php_float(0.0), "0.0")  # never bare "0"

    def test_string_escaping(self):
        sample = {"a": 'x/y "q" \\ \n 𖤐'}
        self.assertEqual(
            php_python_json_encode(sample),
            json.dumps(sample, sort_keys=True),
        )


class BridgeStaticChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(BRIDGE, encoding="utf-8") as f:
            cls.php = f.read()

    def test_required_mechanisms_present(self):
        for marker in (
            "function python_json_encode",
            "hash_equals",
            "GET_LOCK",
            "FOR UPDATE",
            "UNCONFIGURED",
            "private/bridge_config.php",
            "ANDROID_TELECOM_OBSERVER_UNVERIFIED",
            "external_actions_enabled",
            "https://supranode00.github.io",
            "PDO::ATTR_EMULATE_PREPARES => false",
        ):
            self.assertIn(marker, self.php, marker)

    def test_no_wildcard_cors_or_default_token(self):
        self.assertNotIn("Access-Control-Allow-Origin: *", self.php)
        self.assertNotIn("dev-local-token", self.php)

    def test_config_example_placeholders_only(self):
        with open(CONFIG_EXAMPLE, encoding="utf-8") as f:
            example = f.read()
        self.assertIn("REPLACE_ME", example)
        self.assertIn("ABOVE the web root", example)

    def test_env_ignored_and_absent(self):
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as f:
            self.assertIn(".env", f.read().split())
        self.assertFalse(os.path.exists(os.path.join(ROOT, ".env")))


if __name__ == "__main__":
    unittest.main()
