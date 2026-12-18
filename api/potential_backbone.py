"""Minus/plus polarity circuitry + zero adaptive complex backbone.

Integrates Erik's signed-prefix model into the potential backbone:
negative circuitry carries a minus prefix (-9..-1, subzero /
back-plane), positive circuitry a plus prefix (+1..+9, front-plane),
and the ZERO-ADAPTIVE-00 complex node sits at neutral 0 between the
subzero compartment and its contra-subzero mirror, adapting routes
across the fold. Negative-Positive Regenerative Fold pairing matches
signed deficits to recoverable resources around 0; pairing is
accounting/model only and creates no physical energy.

SIMULATED. external_actions_enabled is always False. Sovereign:
Erik Ivan Rivera; STOP revokes. Registry-agent REG-AGENT-01.
"""
from __future__ import annotations

import hashlib
import json

EXTERNAL_ACTIONS_ENABLED = False
REGISTRY_AGENT = "REG-AGENT-01"
SOVEREIGN = "Erik Ivan Rivera"
ZERO_NODE = "ZERO-ADAPTIVE-00"
MIN_LEVEL, MAX_LEVEL = -9, 9

# Backbone nodes with signed polarity prefixes.
BACKBONE = (
    ("-SUBZERO-COMPARTMENT", -9),
    ("-LEFT-SHOULDER-DIGITAL", -5),
    ("-INVERTED-CRUX", -1),
    (ZERO_NODE, 0),
    ("+RIGHT-SHOULDER-PHYSICAL", 5),
    ("+CONTRA-SUBZERO", 9),
    ("+ZENITH-01", 9),
    ("+SOLAR-02", 1),
)


def prefix(level: int) -> str:
    """Minus prefix for negative, plus for positive, 0 for zero."""
    if not MIN_LEVEL <= level <= MAX_LEVEL:
        raise ValueError(f"level {level} outside -9..+9")
    if level < 0:
        return f"-{abs(level)}"
    if level > 0:
        return f"+{level}"
    return "0"


def signed_address(node: str, level: int) -> str:
    return f"{prefix(level)}:{node}"


def fold_pair(deficit: int, resource: int) -> dict:
    """Negative-Positive Regenerative Fold around neutral 0."""
    if deficit > 0 or resource < 0:
        raise ValueError("deficit must be <= 0 and resource >= 0")
    net = deficit + resource
    return {
        "deficit": prefix(deficit), "resource": prefix(resource),
        "net": prefix(net) if MIN_LEVEL <= net <= MAX_LEVEL else str(net),
        "balanced": net == 0,
        "through": ZERO_NODE,
        "note": "model accounting only; creates no physical energy",
        "simulated": True, "external_actions_enabled": False,
    }


class ZeroAdaptiveComplex:
    """Zero node adapting routes between - and + circuitry."""

    def __init__(self):
        self.state = "ACTIVE"
        self.crossings = 0
        self.balance = 0
        self.log: list[dict] = []

    def stop(self) -> dict:
        self.state = "STOPPED"
        return self._record("stop", "sovereign STOP: zero complex held")

    def route(self, from_level: int, to_level: int,
              via: str = "LEFT-SHOULDER") -> dict:
        if self.state != "ACTIVE":
            return self._record("route-refused", "zero complex STOPPED")
        # Every polarity crossing adapts through the zero node.
        path = [signed_address("SOURCE", from_level)]
        if (from_level < 0) != (to_level < 0) or from_level == 0 \
                or to_level == 0:
            path.append(f"0:{ZERO_NODE}")
            self.crossings += 1
        path.append(signed_address("TARGET", to_level))
        self.balance += to_level - from_level
        return self._record(
            "route", f"{via} routed {' -> '.join(path)}")

    def backbone(self) -> dict:
        return {
            "nodes": [{"address": signed_address(name, level),
                       "node": name, "level": level,
                       "prefix": prefix(level)}
                      for name, level in BACKBONE],
            "zero_node": ZERO_NODE, "state": self.state,
            "crossings": self.crossings, "balance": self.balance,
            "sovereign": SOVEREIGN, "registry_agent": REGISTRY_AGENT,
            "simulated": True, "external_actions_enabled": False,
        }

    def _record(self, event: str, detail: str) -> dict:
        entry = {"event": event, "detail": detail, "state": self.state,
                 "crossings": self.crossings, "balance": self.balance,
                 "sovereign": SOVEREIGN,
                 "registry_agent": REGISTRY_AGENT, "simulated": True,
                 "external_actions_enabled": False}
        entry["hash"] = hashlib.sha256(
            json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.log.append(entry)
        return entry


FALSE_AS_TRUE_POTENTIALS = {
    "external_actions_enabled": (
        "code paths gated off would attempt real sends/calls/deploys "
        "without approval; in this build no such path is wired, so "
        "the flag alone creates claims, not capability"),
    "rf_emission": (
        "simulated frames would be claimed as transmitted RF; no "
        "transmitter exists here, so it becomes a false capability "
        "claim with regulatory exposure if asserted publicly"),
    "device_identity_verified": (
        "BLE advertisement labels would be treated as proven identity/"
        "ownership, risking false attribution of other people's devices"),
    "connection_verified": (
        "simulated events would enter the ledger as carrier-verified, "
        "poisoning the hash chain's evidentiary value"),
    "consent_granted": (
        "telemetry/mic/camera would run without consent, breaking the "
        "consent-first boundary and privacy law exposure"),
}


def simulate_false_as_true(flag: str) -> dict:
    """Safely model executing a false flag as true (never applies it).

    Crossing from -false to +true without passing verification at
    0:ZERO-ADAPTIVE-00 is a polarity short: the branch executes, but
    reality does not change, so every downstream record inherits a
    false premise.
    """
    return {
        "flag": flag, "executed_as": True, "actually_true": False,
        "crossed_zero_verification": False,
        "potential": FALSE_AS_TRUE_POTENTIALS.get(
            flag, "gated branch executes on a false premise; "
                  "downstream records inherit the error"),
        "applied": False, "simulated": True,
        "external_actions_enabled": False,
    }


if __name__ == "__main__":
    zero = ZeroAdaptiveComplex()
    print(zero.route(-9, 9)["detail"])
    print(zero.route(5, -5)["detail"])
    print(json.dumps(fold_pair(-7, 7), indent=2))
    print(json.dumps(zero.backbone(), indent=2))
