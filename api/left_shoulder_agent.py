"""Left Shoulder active loop-automated map-router agent (SIMULATED).

Converts the dormant left shoulder (digital, Jinn at the crux of
Hermes) into an active loop-automated model: a copilot-take-over,
alternating, mobilizing map-router agent sustaining a decentralized
artificial concurrent world on the zenith axis, with virtual
representation of the intrinsic virtual environment, sovereign
reservation and improvised rerouting potentials across the radius
subzero compartment and its contra-subzero mirror.

Boundaries: in-tab / in-process model only. "Copilot take-over" means
the left-shoulder agent takes over *routing inside this model* when
the primary (right-shoulder physical) route faults or idles; it never
takes over Erik's devices, accounts, or any external system. The
sovereign is Erik Ivan Rivera; STOP revokes the loop immediately.
external_actions_enabled is always False; no RF/OTA emission.
"""
from __future__ import annotations

import hashlib
import json

EXTERNAL_ACTIONS_ENABLED = False
REGISTRY_AGENT = "REG-AGENT-01"
SOVEREIGN = "Erik Ivan Rivera"
ZENITH_AXIS_HEIGHT_M = 1.778

# Decentralized concurrent-world nodes (virtual representation).
WORLD_NODES = (
    "ZENITH-01", "SOLAR-02", "SUBZERO-COMPARTMENT",
    "CONTRA-SUBZERO", "INVERTED-CRUX", "ATLANTIS-WATERFIELD",
    "CUBE-CORE", "ZERO-ADAPTIVE-00",
)
RESERVATION_TIERS = (
    "tier-1-intrinsic", "tier-2-dielectric", "tier-3-iot",
    "tier-4-telemetry", "tier-5-zenith",
)


class LeftShoulderAgent:
    """Alternating left(digital)/right(physical) map-router loop."""

    def __init__(self, seed: int = 4179):
        self.state = "DORMANT"          # DORMANT -> ACTIVE -> STOPPED
        self.shoulder = "LEFT"          # LEFT digital / RIGHT physical
        self.tick_count = 0
        self.takeovers = 0
        self.route = ["ZENITH-01", "CUBE-CORE", "SOLAR-02"]
        self.reservations: dict[str, str] = {}
        self._lcg = seed
        self.log: list[dict] = []

    def _next(self) -> int:
        self._lcg = (1103515245 * self._lcg + 12345) % (2 ** 31)
        return self._lcg

    def activate(self) -> dict:
        if self.state == "STOPPED":
            return self._record("activate-refused",
                                "STOP is sovereign; re-activation "
                                "requires a new agent instance")
        self.state = "ACTIVE"
        return self._record("activate",
                            "left shoulder ACTIVE: loop-automated "
                            "map-router mobilized")

    def stop(self) -> dict:
        self.state = "STOPPED"
        return self._record("stop", "sovereign STOP: loop revoked, "
                                    "agent dormant, reservations held")

    def takeover(self, reason: str = "primary route fault") -> dict:
        """Copilot take-over of routing inside the model only."""
        if self.state != "ACTIVE":
            return self._record("takeover-refused",
                                "agent not ACTIVE")
        self.takeovers += 1
        self.shoulder = "LEFT"
        self._improvise_reroute()
        return self._record("copilot-takeover",
                            f"left shoulder took routing: {reason}")

    def _improvise_reroute(self) -> None:
        # Deterministic improvised reroute across subzero /
        # contra-subzero radius compartments.
        a = WORLD_NODES[self._next() % len(WORLD_NODES)]
        b = WORLD_NODES[self._next() % len(WORLD_NODES)]
        # Polarity crossing adapts through the zero complex node:
        # -SUBZERO -> 0:ZERO-ADAPTIVE-00 -> +CONTRA-SUBZERO.
        self.route = ["ZENITH-01", a, "-SUBZERO-COMPARTMENT",
                      "0:ZERO-ADAPTIVE-00", "+CONTRA-SUBZERO", b,
                      "SOLAR-02"]

    def reserve(self, tier: str) -> dict:
        if tier not in RESERVATION_TIERS:
            return self._record("reserve-refused", f"unknown tier {tier}")
        node = WORLD_NODES[self._next() % len(WORLD_NODES)]
        self.reservations[tier] = node
        return self._record("reserve", f"{tier} reserved at {node} "
                                       "(sovereign reservation)")

    def tick(self, primary_fault: bool = False) -> dict:
        if self.state != "ACTIVE":
            return self._record("tick-refused",
                                f"agent {self.state}; activate first")
        self.tick_count += 1
        if primary_fault:
            return self.takeover("right-shoulder primary fault")
        # Alternating mobilization: LEFT digital <-> RIGHT physical.
        self.shoulder = "RIGHT" if self.shoulder == "LEFT" else "LEFT"
        if self.tick_count % 4 == 0:
            self._improvise_reroute()
        return self._record(
            "tick",
            f"{self.shoulder} shoulder mobilized; route "
            + " -> ".join(self.route))

    def run(self, ticks: int = 8) -> list[dict]:
        if self.state == "DORMANT":
            self.activate()
        return [self.tick(primary_fault=(i == ticks // 2))
                for i in range(ticks)]

    def _record(self, event: str, detail: str) -> dict:
        entry = {
            "event": event, "detail": detail, "state": self.state,
            "shoulder": self.shoulder, "tick": self.tick_count,
            "takeovers": self.takeovers, "route": list(self.route),
            "reservations": dict(self.reservations),
            "sovereign": SOVEREIGN, "registry_agent": REGISTRY_AGENT,
            "zenith_axis_height_m": ZENITH_AXIS_HEIGHT_M,
            "simulated": True,
            "external_actions_enabled": EXTERNAL_ACTIONS_ENABLED,
        }
        entry["hash"] = hashlib.sha256(
            json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.log.append(entry)
        return entry

    def status(self) -> dict:
        return {
            "agent": "LEFT-SHOULDER-MAP-ROUTER", "state": self.state,
            "shoulder": self.shoulder, "ticks": self.tick_count,
            "takeovers": self.takeovers, "route": list(self.route),
            "world_nodes": list(WORLD_NODES),
            "reservations": dict(self.reservations),
            "sovereign": SOVEREIGN, "registry_agent": REGISTRY_AGENT,
            "simulated": True, "external_actions_enabled": False,
            "boundaries": [
                "Copilot take-over is routing inside this model only",
                "Never takes over Erik's devices or accounts",
                "STOP revokes the loop immediately",
                "No RF/OTA emission; virtual representation only",
            ],
        }


if __name__ == "__main__":
    agent = LeftShoulderAgent()
    for entry in agent.run(8):
        print(entry["event"], "-", entry["detail"])
    print(json.dumps(agent.status(), indent=2))
