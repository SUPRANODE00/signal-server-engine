import base64
import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.dialect_compiler import (  # noqa: E402
    TIER_ORDER, AdaptiveCore, ContainerBufferCapsule, compile_phrase,
    interpret,
)


class DialectCompilerTests(unittest.TestCase):
    def test_lexicon_mapping(self):
        toks = interpret("black tower zenith mirror")
        self.assertEqual([t["dialect"] for t in toks],
                         ["BLACK_FIELD", "BLACK_TOWER", "ZENITH_AXIS",
                          "MIRROR_TIER"])
        self.assertTrue(all(t["known"] for t in toks))

    def test_unknown_word_is_literal_never_dropped(self):
        toks = interpret("tower zqxwobble gate")
        self.assertEqual(len(toks), 3)
        self.assertEqual(toks[1]["dialect"], "LITERAL(zqxwobble)")
        self.assertFalse(toks[1]["known"])

    def test_tier_order_and_trace_linkage(self):
        out = compile_phrase("infernal gate shadow realm")
        stack = out["mirror_stack"]
        self.assertEqual([t["format"] for t in stack], TIER_ORDER)
        self.assertEqual(stack[0]["prev_trace_sha256"], "0" * 64)
        for prev, cur in zip(stack, stack[1:]):
            self.assertEqual(cur["prev_trace_sha256"], prev["trace_sha256"])
        self.assertEqual(out["origin_alignment_hash"],
                         stack[-1]["trace_sha256"])
        # Recompute one trace independently.
        tier = stack[1]
        expect = hashlib.sha256(
            (tier["prev_trace_sha256"] + "|dialect|"
             + tier["content"]).encode()).hexdigest()
        self.assertEqual(tier["trace_sha256"], expect)

    def test_uri_url_per_mirror(self):
        out = compile_phrase("tomspace station capsule")
        for tier in out["mirror_stack"]:
            self.assertTrue(tier["uri"].startswith(
                f"urn:capsulecraft:mirror:{tier['format']}:"))
            self.assertIn(tier["trace_sha256"][:16], tier["uri"])
            self.assertEqual(
                tier["url"],
                "https://supranode00.github.io/signal-server-engine/"
                f"tower.html#mirror-{tier['format']}")
            self.assertFalse(tier["connection_verified"])
            self.assertFalse(tier["external_actions_enabled"])

    def test_binary_and_unicode_correctness(self):
        out = compile_phrase("D3M13N 𖤐 tower")
        tiers = {t["format"]: t["content"] for t in out["mirror_stack"]}
        source = tiers["source_script"]
        binary = tiers["binary"]
        self.assertEqual(bytes.fromhex(binary["hex"]).decode(), source)
        self.assertEqual(base64.b64decode(binary["base64"]).decode(), source)
        self.assertEqual(binary["bit_count"], binary["byte_count"] * 8)
        self.assertIn("U+16910", tiers["unicode"]["codepoints"])  # 𖤐
        self.assertEqual(tiers["unicode"]["codepoints"][0], "U+0044")  # D

    def test_carrier_frame_simulated(self):
        out = compile_phrase("signal carrier trace continuity")
        carrier = out["mirror_stack"][-1]["content"]
        self.assertEqual(carrier["mode"], "SIMULATED")
        self.assertFalse(carrier["connection_verified"])
        self.assertFalse(carrier["external_actions_enabled"])
        self.assertFalse(out["external_actions_enabled"])

    def test_capsule_corrupt_and_auto_restore(self):
        capsule = ContainerBufferCapsule(compile_phrase("mirror tunnel origin"))
        self.assertTrue(capsule.verify())
        capsule.corrupt(tier_index=2)
        self.assertFalse(capsule.verify())
        result = capsule.auto_restore()
        self.assertTrue(result["restored"])
        self.assertTrue(result["verified"])
        self.assertEqual(result["origin_hash"], capsule.origin_hash)
        # Second restore is a no-op.
        self.assertFalse(capsule.auto_restore()["restored"])

    def test_core_short_restart_reroute(self):
        core = AdaptiveCore("black tower zenith carrier")
        first_channel = core.channel
        event = core.inject_short()
        self.assertEqual(core.state, "OPERATIONAL")
        self.assertEqual(core.restart_count, 1)
        self.assertNotEqual(core.channel, first_channel)
        self.assertTrue(event["restored"])
        self.assertFalse(event["connection_verified"])
        core.inject_short()
        self.assertEqual(core.restart_count, 2)
        events = [e["event"] for e in core.trace_log]
        self.assertEqual(events.count("SHORT_DETECTED"), 2)
        self.assertEqual(events.count("AUTO_RESTART"), 2)

    def test_deterministic(self):
        a = compile_phrase("celestial nocturnal eternal amphibian fly")
        b = compile_phrase("celestial nocturnal eternal amphibian fly")
        self.assertEqual(json.dumps(a, sort_keys=True),
                         json.dumps(b, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
