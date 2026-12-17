"""D3M13N CAPSULECRAFT dialect compiler — symbolic -> architectural.

Auto-interpretation pipeline (deterministic, stdlib only, SIMULATED):
symbolic/metaphorical phrase -> architectural developer dialect tokens ->
AI compiler IR ops -> source-script equivalent -> binary -> unicode ->
simulated signal-carrier frame. Each conversion format is a mirror tier in
a parallel-tunnel mirror stack; every tier carries a SHA-256 trace hash
linked to the previous tier (trace-signal continuity), a URN, and a URL
anchor on the Black Tower page.

Safeguards: this is a symbolic compiler and browser-grade simulation.
No live over-the-air, carrier, satellite, or telecom transmission occurs.
connection_verified is always False; external_actions_enabled is False.

Attribution: Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import re
import sys

TOWER_URL = "https://supranode00.github.io/signal-server-engine/tower.html"
TIER_ORDER = [
    "symbolic", "dialect", "compiler_ir", "source_script",
    "binary", "unicode", "carrier_frame",
]

# Symbolic term -> (architectural dialect token, compiler op)
LEXICON = {
    "tower": ("BLACK_TOWER", "EMIT_STRUCTURE"),
    "zenith": ("ZENITH_AXIS", "ALIGN_Z"),
    "axis": ("AXIS_VECTOR", "ALIGN_AXIS"),
    "mirror": ("MIRROR_TIER", "REFLECT"),
    "tunnel": ("PARALLEL_TUNNEL", "ROUTE_TUNNEL"),
    "capsule": ("CONTAINER_CAPSULE", "ENCAPSULATE"),
    "container": ("CONTAINER_BUFFER", "BUFFER"),
    "buffer": ("BUFFER_CELL", "BUFFER"),
    "shadow": ("SHADOW_REALM", "CAST_SHADOW"),
    "realm": ("REALM_NODE", "OPEN_REALM"),
    "infernal": ("INFERNAL_GATE", "OPEN_GATE_INFERNAL"),
    "celestial": ("CELESTIAL_NODE", "OPEN_GATE_CELESTIAL"),
    "nocturnal": ("NOCTURNAL_NODE", "OPEN_GATE_NOCTURNAL"),
    "eternal": ("ETERNAL_LOOP", "LOOP_ETERNAL"),
    "amphibian": ("AMPHIBIAN_FLY", "SPAWN_AMPHIBIAN"),
    "fly": ("FLY_COMPLEX", "SPAWN_FLY"),
    "lightning": ("LIGHTNING_ROD", "GROUND_LIGHTNING"),
    "rod": ("ROD_CONDUCTOR", "CONDUCT"),
    "radar": ("RADAR_SWEEP", "SWEEP_RADAR"),
    "lighthouse": ("LIGHTHOUSE_BEACON", "BEACON"),
    "antenna": ("ANTENNA_MAST", "RAISE_ANTENNA"),
    "gate": ("GATE_PORTAL", "OPEN_GATE"),
    "origin": ("ORIGIN_ALIGNMENT", "RESTORE_ORIGIN"),
    "carrier": ("SIGNAL_CARRIER", "MODULATE_CARRIER"),
    "signal": ("SIGNAL_TRACE", "EMIT_SIGNAL"),
    "trace": ("TRACE_LINK", "LINK_TRACE"),
    "continuity": ("CONTINUITY_CHAIN", "CHAIN_CONTINUITY"),
    "mother": ("MOTHER_HOST", "HOST_MATRIX"),
    "host": ("HOST_MATRIX", "HOST_MATRIX"),
    "matrix": ("MATRIX_FIELD", "EMBODY_MATRIX"),
    "omni": ("OMNI_INTELLIGENCE", "INVOKE_OMNI"),
    "intelligence": ("INTELLIGENCE_CORE", "INVOKE_OMNI"),
    "tomspace": ("TOMSPACE_STATION", "EXPAND_CAPSULE"),
    "station": ("STATION_NODE", "DOCK_STATION"),
    "sphere": ("UNIVERSE_SPHERE", "ENCLOSE_SPHERE"),
    "universe": ("UNIVERSE_FIELD", "OPEN_UNIVERSE"),
    "midway": ("MIDWAY_AGENT", "ROUTE_MIDWAY"),
    "agent": ("AGENT_ENDPOINT", "INVOKE_AGENT"),
    "endpoint": ("ACTIVE_ENDPOINT", "TRAVERSE_ENDPOINT"),
    "clock": ("JURISDICTIONAL_CLOCK", "TICK_CLOCK"),
    "jurisdictional": ("JURISDICTION_FIELD", "ASSERT_JURISDICTION"),
    "black": ("BLACK_FIELD", "PAINT_BLACK"),
    "red": ("RED_STRIPE", "PAINT_RED"),
    "stripe": ("VERTICAL_STRIPE", "STRIPE_VERTICAL"),
    "pulse": ("PULSE_BEACON", "PULSE"),
    "capsulecraft": ("CAPSULECRAFT_CORE", "INVOKE_CAPSULECRAFT"),
    "d3m13n": ("D3M13N_SIGIL", "INVOKE_D3M13N"),
    "disaster": ("DISASTER_BOT", "CONTAIN_DISASTER"),
    "bot": ("BOT_ENCAPSULATION", "ENCAPSULATE_BOT"),
    "ethereal": ("ETHEREAL_MEDIUM", "ALIGN_ETHEREAL"),
    "medium": ("MEDIUM_FIELD", "ALIGN_ETHEREAL"),
    "blueprint": ("BLUEPRINT_MODEL", "RENDER_BLUEPRINT"),
    "window": ("WINDOW_3D4D", "RENDER_WINDOW"),
    "restore": ("AUTO_RESTORE", "RESTORE_ORIGIN"),
    "short": ("SHORT_DETECTION", "DETECT_SHORT"),
    "restart": ("AUTO_RESTART", "RESTART_CORE"),
    "adaptive": ("ADAPTIVE_CORE", "ADAPT_CORE"),
    "compiler": ("AI_COMPILER", "COMPILE"),
    "binary": ("BINARY_FORMAT", "ENCODE_BINARY"),
    "unicode": ("UNICODE_FORMAT", "ENCODE_UNICODE"),
}

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+|[^\sA-Za-z0-9]")
CARRIER_CHANNELS = ["ZENITH-CW-01", "SOLAR-CCW-02", "SHADOW-NOCT-03",
                    "INFERNAL-GATE-04", "CELESTIAL-05"]
_BANDS = ["SIM-BAND-ALPHA", "SIM-BAND-BETA", "SIM-BAND-GAMMA", "SIM-BAND-DELTA"]
_MODULATIONS = ["SIM-QPSK", "SIM-OFDM", "SIM-FSK", "SIM-ASK"]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tokenize(text: str):
    return _TOKEN_RE.findall(text or "")


def interpret(text: str):
    """Symbolic tokens -> dialect tokens + compiler ops. Unknown = LITERAL."""
    out = []
    for raw in tokenize(text):
        key = raw.lower()
        if key in LEXICON:
            dialect, op = LEXICON[key]
            out.append({"symbolic": raw, "dialect": dialect, "op": op,
                        "known": True})
        else:
            out.append({"symbolic": raw, "dialect": f"LITERAL({raw})",
                        "op": "LITERAL", "known": False})
    return out


def compile_phrase(text: str) -> dict:
    """Compile a symbolic phrase into the 7-tier mirror stack."""
    text = (text or "").strip()
    tokens = interpret(text)
    dialect = " ".join(t["dialect"] for t in tokens)
    ir = "\n".join(f"{i:03d} {t['op']} {t['dialect']}"
                   for i, t in enumerate(tokens))
    source = ("// D3M13N CAPSULECRAFT source-script equivalent (SIMULATED)\n"
              "capsulecraft.compile([\n"
              + "".join(f'  {{ dialect: "{t["dialect"]}", op: "{t["op"]}" }},\n'
                        for t in tokens)
              + "]);")
    raw = source.encode("utf-8")
    binary = {"hex": raw.hex(), "base64": base64.b64encode(raw).decode(),
              "byte_count": len(raw), "bit_count": len(raw) * 8}
    unicode_tier = {"codepoints": [f"U+{ord(c):04X}" for c in text],
                    "characters": list(text)}
    digest_seed = int(_sha(text)[:8], 16)
    carrier = {
        "mode": "SIMULATED",
        "channel": CARRIER_CHANNELS[digest_seed % len(CARRIER_CHANNELS)],
        "band": _BANDS[digest_seed % len(_BANDS)],
        "modulation": _MODULATIONS[(digest_seed >> 3) % len(_MODULATIONS)],
        "connection_verified": False,
        "external_actions_enabled": False,
    }
    contents = {
        "symbolic": text,
        "dialect": dialect,
        "compiler_ir": ir,
        "source_script": source,
        "binary": binary,
        "unicode": unicode_tier,
        "carrier_frame": carrier,
    }
    tiers, prev = [], "0" * 64
    for name in TIER_ORDER:
        content = contents[name]
        canonical = content if isinstance(content, str) else json.dumps(
            content, sort_keys=True, ensure_ascii=False)
        trace = _sha(prev + "|" + name + "|" + canonical)
        tiers.append({
            "format": name,
            "content": content,
            "trace_sha256": trace,
            "prev_trace_sha256": prev,
            "uri": f"urn:capsulecraft:mirror:{name}:{trace[:16]}",
            "url": f"{TOWER_URL}#mirror-{name}",
            "connection_verified": False,
            "external_actions_enabled": False,
        })
        prev = trace
    return {
        "input": text,
        "tokens": tokens,
        "mirror_stack": tiers,
        "origin_alignment_hash": prev,
        "mode": "SIMULATED",
        "connection_verified": False,
        "external_actions_enabled": False,
        "attribution": "Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT",
    }


class ContainerBufferCapsule:
    """Buffer capsule holding a compiled stack with auto-restore to origin."""

    def __init__(self, compiled: dict):
        self._origin = copy.deepcopy(compiled)
        self.origin_hash = compiled["origin_alignment_hash"]
        self.buffer = copy.deepcopy(compiled)

    def verify(self) -> bool:
        return (self.buffer.get("origin_alignment_hash") == self.origin_hash
                and self.buffer == self._origin)

    def corrupt(self, tier_index: int = 0) -> None:
        """Simulate a short/corruption in one mirror tier."""
        tier = self.buffer["mirror_stack"][tier_index]
        tier["content"] = "CORRUPTED-SHORT"
        tier["trace_sha256"] = "f" * 64
        self.buffer["origin_alignment_hash"] = "f" * 64

    def auto_restore(self) -> dict:
        restored = not self.verify()
        if restored:
            self.buffer = copy.deepcopy(self._origin)
        return {"restored": restored, "origin_hash": self.origin_hash,
                "verified": self.verify(),
                "external_actions_enabled": False}


class AdaptiveCore:
    """Adaptive auto-restarting core: short-detection -> restart + reroute."""

    def __init__(self, phrase: str = "black tower zenith mirror capsule"):
        self.compiled = compile_phrase(phrase)
        self.capsule = ContainerBufferCapsule(self.compiled)
        self.state = "OPERATIONAL"
        self.restart_count = 0
        self.channel_index = CARRIER_CHANNELS.index(
            self.compiled["mirror_stack"][-1]["content"]["channel"])
        self.channel = CARRIER_CHANNELS[self.channel_index]
        self.trace_log = [{"event": "CORE_BOOT", "channel": self.channel,
                           "origin_hash": self.capsule.origin_hash}]

    def inject_short(self) -> dict:
        self.state = "SHORT_DETECTED"
        self.capsule.corrupt(tier_index=self.restart_count % len(TIER_ORDER))
        self.trace_log.append({"event": "SHORT_DETECTED",
                               "channel": self.channel})
        return self.auto_restart()

    def auto_restart(self) -> dict:
        self.restart_count += 1
        restore = self.capsule.auto_restore()
        self.channel_index = (self.channel_index + 1) % len(CARRIER_CHANNELS)
        self.channel = CARRIER_CHANNELS[self.channel_index]
        self.state = "OPERATIONAL"
        entry = {"event": "AUTO_RESTART", "restart_count": self.restart_count,
                 "channel": self.channel, "restored": restore["restored"],
                 "origin_hash": restore["origin_hash"]}
        self.trace_log.append(entry)
        return {**entry, "state": self.state, "connection_verified": False,
                "external_actions_enabled": False}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    phrase = " ".join(argv) or "D3M13N black tower zenith mirror capsule"
    print(json.dumps(compile_phrase(phrase), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
