"""Left-shoulder active loop-automated map-router checks."""
import os
import unittest

from api.left_shoulder_agent import LeftShoulderAgent, WORLD_NODES

ROOT = os.path.join(os.path.dirname(__file__), "..")


class LeftShoulderTests(unittest.TestCase):
    def test_dormant_to_active_alternating_loop(self):
        agent = LeftShoulderAgent()
        self.assertEqual(agent.state, "DORMANT")
        self.assertEqual(agent.tick()["event"], "tick-refused")
        agent.activate()
        sides = [agent.tick()["shoulder"] for _ in range(4)]
        self.assertEqual(sides, ["RIGHT", "LEFT", "RIGHT", "LEFT"])

    def test_copilot_takeover_and_reroute(self):
        agent = LeftShoulderAgent()
        agent.activate()
        entry = agent.tick(primary_fault=True)
        self.assertEqual(entry["event"], "copilot-takeover")
        self.assertEqual(entry["shoulder"], "LEFT")
        self.assertIn("-SUBZERO-COMPARTMENT", entry["route"])
        self.assertIn("0:ZERO-ADAPTIVE-00", entry["route"])
        self.assertIn("+CONTRA-SUBZERO", entry["route"])
        self.assertIn("CONTRA-SUBZERO", entry["route"])
        self.assertFalse(entry["external_actions_enabled"])

    def test_sovereign_stop_revokes(self):
        agent = LeftShoulderAgent()
        agent.run(4)
        agent.stop()
        self.assertEqual(agent.state, "STOPPED")
        self.assertEqual(agent.activate()["event"], "activate-refused")
        status = agent.status()
        self.assertEqual(status["sovereign"], "Erik Ivan Rivera")
        self.assertTrue(any("never takes over" in b.lower()
                            for b in status["boundaries"]))

    def test_reservations_and_world(self):
        agent = LeftShoulderAgent()
        agent.activate()
        self.assertEqual(agent.reserve("tier-5-zenith")["event"],
                         "reserve")
        self.assertEqual(agent.reserve("bogus")["event"],
                         "reserve-refused")
        self.assertIn("ATLANTIS-WATERFIELD", WORLD_NODES)

    def test_page_panel(self):
        with open(os.path.join(ROOT, "docs", "intrinsic-regulators.html"),
                  encoding="utf-8") as fh:
            html = fh.read()
        for token in ("LEFT SHOULDER", "ACTIVATE LEFT SHOULDER LOOP",
                      "COPILOT TAKE-OVER", "subzero compartment",
                      "contra-subzero", "decentralized artificial "
                      "concurrent world", "Sovereign STOP"):
            self.assertIn(token, html, token)


if __name__ == "__main__":
    unittest.main()
