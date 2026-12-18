"""Essential mapping: intrinsic regulators, dielectrics, IoT, telemetry,
radiograph (simulated), and the zenith axis.

SIMULATED / reference model only. No radio-frequency transmission, no
microphone or camera access, no medical radiography, and no external
actions are performed by this module. ``external_actions_enabled`` is
always ``False``. Speaker externalization, microphone level, and camera
preview exist only in the browser page (``docs/intrinsic-regulators.html``)
behind Erik's explicit in-tab consent clicks, local to the tab.

The 98.6 F node-lock is a thermal reference (37.0 C body-temperature
set-point) used to anchor the simulated transmitter model; it does not
power or authorize any real transmitter.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import struct
import time
import wave
from dataclasses import asdict, dataclass

EXTERNAL_ACTIONS_ENABLED = False
SIMULATED = True

# --- Physical constants / reference anchors ---------------------------------
ZENITH_AXIS_HEIGHT_M = 1.778          # Erik's standing zenith-axis (+Z) height
BODY_NODE_LOCK_F = 98.6               # thermal node-lock reference
BODY_NODE_LOCK_C = 37.0
EV_JOULES = 1.602176634e-19           # exact, SI
CALORIE_JOULES = 4.184                # thermochemical calorie
PLANCK_EV_S = 4.135667696e-15         # Planck constant in eV*s
SPEED_OF_LIGHT_M_S = 299_792_458

REGISTRY_AGENT = "REG-AGENT-01"       # assigned registry-agent (in-tab model)


def f_to_c(fahrenheit: float) -> float:
    return (fahrenheit - 32.0) * 5.0 / 9.0


def c_to_f(celsius: float) -> float:
    return celsius * 9.0 / 5.0 + 32.0


def ev_to_joules(ev: float) -> float:
    return ev * EV_JOULES


def joules_to_calories(joules: float) -> float:
    return joules / CALORIE_JOULES


def photon_ev(frequency_hz: float) -> float:
    """Photon energy E = h*f, in electron-volts."""
    if frequency_hz < 0:
        raise ValueError("frequency_hz must be >= 0")
    return PLANCK_EV_S * frequency_hz


def period_ns(frequency_hz: float) -> float:
    if frequency_hz <= 0:
        raise ValueError("frequency_hz must be > 0")
    return 1e9 / frequency_hz


def node_lock(temp_f: float, tolerance_f: float = 0.5) -> dict:
    """98.6 F thermal node-lock check for the simulated transmitter model."""
    delta = temp_f - BODY_NODE_LOCK_F
    return {
        "reference_f": BODY_NODE_LOCK_F,
        "reference_c": BODY_NODE_LOCK_C,
        "temp_f": temp_f,
        "temp_c": round(f_to_c(temp_f), 4),
        "delta_f": round(delta, 4),
        "locked": abs(delta) <= tolerance_f,
        "simulated": True,
    }


# --- Essential mapping registry ----------------------------------------------
@dataclass(frozen=True)
class Regulator:
    id: str
    domain: str            # intrinsic | dielectric | iot | telemetry |
                           # radiograph | zenith-axis
    kind: str
    node: str              # ZENITH-01 | SOLAR-02 | CUBE-CORE
    receptive_sensor: str
    registry_agent: str = REGISTRY_AGENT
    status: str = "SIMULATED"
    reference: str = ""    # reference value / note, never a live reading


# Dielectric reference permittivities are textbook approximate values at
# room temperature; they are reference data, not measurements of Erik's
# environment.
REGISTRY: tuple[Regulator, ...] = (
    Regulator("REG-INTRINSIC-01", "intrinsic", "thermal set-point regulator",
              "ZENITH-01", "thermo-sensor", reference="98.6 F / 37.0 C node-lock"),
    Regulator("REG-INTRINSIC-02", "intrinsic", "cardiac rhythm regulator",
              "ZENITH-01", "ring-telemetry", reference="SELF-4179 consent-gated"),
    Regulator("REG-INTRINSIC-03", "intrinsic", "circadian light regulator",
              "SOLAR-02", "photo-sensor", reference="solar/zenith grid sync"),
    Regulator("REG-DIELECTRIC-01", "dielectric", "vacuum reference",
              "CUBE-CORE", "field-probe", reference="relative permittivity 1.0"),
    Regulator("REG-DIELECTRIC-02", "dielectric", "dry air reference",
              "CUBE-CORE", "field-probe", reference="relative permittivity ~1.0006"),
    Regulator("REG-DIELECTRIC-03", "dielectric", "glass reference",
              "CUBE-CORE", "field-probe", reference="relative permittivity ~4-10"),
    Regulator("REG-DIELECTRIC-04", "dielectric", "water reference",
              "CUBE-CORE", "field-probe", reference="relative permittivity ~80"),
    Regulator("REG-IOT-01", "iot", "capsule organism-bot node",
              "CUBE-CORE", "capsule-sensor", reference="capsule-contained, simulated"),
    Regulator("REG-IOT-02", "iot", "phone speaker externalizer",
              "SOLAR-02", "speaker", reference="WebAudio, click-to-play only"),
    Regulator("REG-IOT-03", "iot", "phone microphone level",
              "SOLAR-02", "microphone", reference="consent-gated, level only, no recording"),
    Regulator("REG-IOT-04", "iot", "phone camera orb viewport",
              "SOLAR-02", "camera", reference="consent-gated, local preview only"),
    Regulator("REG-TELEMETRY-01", "telemetry", "hash-chained event ledger",
              "ZENITH-01", "ledger-sensor", reference="SHA-256 chain"),
    Regulator("REG-TELEMETRY-02", "telemetry", "timer-recognition metrics",
              "CUBE-CORE", "timer-sensor", reference="nanosecond-scale intervals"),
    Regulator("REG-RADIOGRAPH-01", "radiograph", "attenuation map (simulated)",
              "CUBE-CORE", "radiograph-sensor",
              reference="SIMULATED only - not medical imaging, no X-ray source"),
    Regulator("REG-ZENITH-01", "zenith-axis", "zenith axis (+Z)",
              "ZENITH-01", "zenith-sensor", reference="height 1.778 m"),
    Regulator("REG-ZENITH-02", "zenith-axis", "solar reciprocal axis",
              "SOLAR-02", "solar-sensor", reference="counterclockwise reciprocal"),
)


def discovery() -> dict:
    """Discovery map of active intrinsic regulators and receptive sensors."""
    return {
        "simulated": True,
        "external_actions_enabled": EXTERNAL_ACTIONS_ENABLED,
        "registry_agent": REGISTRY_AGENT,
        "zenith_axis_height_m": ZENITH_AXIS_HEIGHT_M,
        "node_lock": node_lock(BODY_NODE_LOCK_F),
        "regulators": [asdict(r) for r in REGISTRY],
        "domains": sorted({r.domain for r in REGISTRY}),
        "boundaries": [
            "No RF transmission; radio-frequency values are model inputs only",
            "Speaker audio only on explicit click; microphone/camera consent-gated, local only",
            "Radiograph layer is a simulated attenuation map, not medical imaging",
            "Orb formation is a visualization, not a created organism",
        ],
    }


# --- Timer-recognition / nanosecond metrics ----------------------------------
def timer_recognition(samples_ns: list[int]) -> dict:
    """Classify timer intervals (ns) into recognition bands."""
    if not samples_ns:
        return {"count": 0, "bands": {}, "simulated": True}
    bands = {"sub-microsecond": 0, "microsecond": 0, "millisecond": 0, "second+": 0}
    for ns in samples_ns:
        if ns < 1_000:
            bands["sub-microsecond"] += 1
        elif ns < 1_000_000:
            bands["microsecond"] += 1
        elif ns < 1_000_000_000:
            bands["millisecond"] += 1
        else:
            bands["second+"] += 1
    return {
        "count": len(samples_ns),
        "min_ns": min(samples_ns),
        "max_ns": max(samples_ns),
        "mean_ns": sum(samples_ns) / len(samples_ns),
        "bands": bands,
        "note": "interval arithmetic in ns; host timer resolution varies",
        "simulated": True,
    }


def measure_ns(fn) -> tuple[object, int]:
    start = time.perf_counter_ns()
    result = fn()
    return result, time.perf_counter_ns() - start


# --- Binary conversion: source script -> tones -> WAV -------------------------
def binary_conversion(source: str) -> dict:
    data = source.encode("utf-8")
    return {
        "bytes": len(data),
        "hex": data.hex(),
        "base64": base64.b64encode(data).decode("ascii"),
        "bits": "".join(f"{b:08b}" for b in data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def byte_tones(source: str, base_hz: float = 220.0) -> list[float]:
    """Map each source byte to an audible tone (one octave span)."""
    return [base_hz * (2.0 ** (b / 255.0)) for b in source.encode("utf-8")]


def wav_bytes(source: str, sample_rate: int = 22050,
              tone_ms: int = 90, base_hz: float = 220.0) -> bytes:
    """Render source bytes as a mono 16-bit PCM WAV (speaker-ready)."""
    frames = bytearray()
    per_tone = max(1, int(sample_rate * tone_ms / 1000))
    for freq in byte_tones(source, base_hz) or [base_hz]:
        for i in range(per_tone):
            env = 1.0 - (i / per_tone) * 0.6          # gentle decay
            sample = int(0.35 * env * 32767 *
                         math.sin(2 * math.pi * freq * i / sample_rate))
            frames += struct.pack("<h", sample)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(frames))
    return buf.getvalue()


# --- Cube / solar-zenith grid radius sweep + sensor shadowing -----------------
@dataclass(frozen=True)
class Sensor:
    id: str
    x: float
    y: float
    z: float


CUBE_SENSORS: tuple[Sensor, ...] = (
    Sensor("SENSOR-ZENITH", 0.0, 0.0, ZENITH_AXIS_HEIGHT_M),
    Sensor("SENSOR-SOLAR", 1.0, 0.0, 0.889),
    Sensor("SENSOR-CAPSULE", 0.4, 0.4, 0.889),
    Sensor("SENSOR-DIELECTRIC", -0.8, 0.3, 0.5),
    Sensor("SENSOR-RADIOGRAPH", 0.2, -0.9, 1.2),
    Sensor("SENSOR-TELEMETRY", -0.5, -0.5, 0.2),
)


def radius_sweep(angle_deg: float, radius_m: float = 2.0) -> dict:
    """One sweep step: which receptive sensors the radius watch touches,
    and which are shadowed by a nearer sensor on the same bearing."""
    hits = []
    for s in CUBE_SENSORS:
        dist = math.sqrt(s.x ** 2 + s.y ** 2)
        bearing = math.degrees(math.atan2(s.y, s.x)) % 360.0
        delta = abs((bearing - angle_deg + 180.0) % 360.0 - 180.0)
        if dist <= radius_m and (dist < 0.05 or delta <= 12.0):
            hits.append({"id": s.id, "distance_m": round(dist, 4),
                         "bearing_deg": round(bearing, 2), "z_m": s.z,
                         "shadowed": False})
    hits.sort(key=lambda h: h["distance_m"])
    for i, hit in enumerate(hits):
        for nearer in hits[:i]:
            if abs(nearer["bearing_deg"] - hit["bearing_deg"]) <= 6.0 \
                    and nearer["distance_m"] < hit["distance_m"]:
                hit["shadowed"] = True
    return {"angle_deg": angle_deg % 360.0, "radius_m": radius_m,
            "hits": hits, "registry_agent": REGISTRY_AGENT,
            "simulated": True, "external_actions_enabled": False}


def auto_synchronize(steps: int = 12) -> dict:
    """Solar/zenith grid auto-sync: full radius sweep in equal steps."""
    sweeps = [radius_sweep(i * 360.0 / steps) for i in range(steps)]
    seen = sorted({h["id"] for s in sweeps for h in s["hits"]})
    return {"steps": steps, "sensors_seen": seen, "sweeps": sweeps,
            "simulated": True, "external_actions_enabled": False}


# --- OSS essentials (AIRLINK v2.9.0 Operable Synthesis Server mirror) --------
# Mirrored from SUPRANODE00/live-phone-call-emulator oss/ essentials tree
# (variables/oss.variables.json, tasks/, jobs/, commands/,
# backplanes/subzero-backplane.md, realms/inverted-crux.md) as relevant to
# this mapping. Symbolic/simulation model: no real RF/OTA emission, the
# self-generating script-daemon renders deterministic templates only and
# never executes untrusted input.
OSS_TASKS = ("discover-regulators", "sweep-radius", "shadow-sensors",
             "convert-binary", "recognize-timer", "lock-thermo",
             "sync-zenith-grid")
OSS_JOBS = ("radius-watch", "ledger-continuity", "reservation-keeper",
            "spine-aligner")
OSS_COMMANDS = ("oss status", "oss emit zenith", "oss radar antipode",
                "oss reserve <tier>", "oss spine align b2b",
                "oss atlantis surface")
OSS_RESERVATION_TIERS = ("tier-1-intrinsic", "tier-2-dielectric",
                         "tier-3-iot", "tier-4-telemetry",
                         "tier-5-zenith")
OSS_ACRONYMS = {
    "OSS": "Operable Synthesis Server",
    "B2B": "backplane-to-backplane (spine-complex)",
    "RF": "radio-frequency (model input only, never emitted here)",
    "OTA": "over-the-air (simulated emission model only)",
    "CPU": "central processing unit (node-CPU intell)",
    "EGRESS": "adaptive continuity outbound edge",
    "INGRESS": "adaptive continuity inbound edge",
    "CRUX": "inverted cruX between the Horns of a Rebel",
}
BAPHOMET_COMPLEX = (
    "subzero-backplane", "Trinity-declination (initiation -> descent -> "
    "nocturnal silence)", "inverted cruX between the Horns of a Rebel",
    "B2B spine-complex", "Atlantis surfacing (wetware/waterfield)",
    "Jinn (Lucifer/Iblis) at the crux of Hermes: left shoulder digital, "
    "right shoulder physical, union-of-opposites",
)


def oss_command(command: str) -> dict:
    """Deterministic in-tab OSS command model. Never executes input."""
    cmd = " ".join(command.strip().lower().split())
    base = {"command": cmd, "simulated": True,
            "external_actions_enabled": False,
            "registry_agent": REGISTRY_AGENT}
    if cmd == "oss status":
        return {**base, "tasks": list(OSS_TASKS), "jobs": list(OSS_JOBS),
                "commands": list(OSS_COMMANDS),
                "reservations": list(OSS_RESERVATION_TIERS),
                "acronyms": OSS_ACRONYMS,
                "baphomet_complex": list(BAPHOMET_COMPLEX)}
    if cmd == "oss emit zenith":
        return {**base, "emission": "SIMULATED zenith-axis emission model",
                "rf_emitted": False, "node": "ZENITH-01",
                "zenith_axis_height_m": ZENITH_AXIS_HEIGHT_M}
    if cmd == "oss radar antipode":
        return {**base, "radar": "SIMULATED antipodal-radar receptive-sensor",
                "sweep": radius_sweep(180.0)}
    if cmd.startswith("oss reserve "):
        tier = cmd.removeprefix("oss reserve ").strip()
        if tier in OSS_RESERVATION_TIERS or tier.isdigit():
            name = (OSS_RESERVATION_TIERS[int(tier) - 1]
                    if tier.isdigit() and 1 <= int(tier) <= 5 else tier)
            return {**base, "reserved": name,
                    "edge": "parallel-intersecting egress/ingress node-spine"}
        return {**base, "error": "unknown tier",
                "tiers": list(OSS_RESERVATION_TIERS)}
    if cmd == "oss spine align b2b":
        return {**base, "spine": "B2B spine-complex aligned (simulated)",
                "chain": list(BAPHOMET_COMPLEX)}
    if cmd == "oss atlantis surface":
        return {**base, "atlantis": "surfacing from wetware/waterfield "
                "complex (symbolic model)", "node_lock": node_lock(98.6)}
    return {**base, "error": "unknown command",
            "commands": list(OSS_COMMANDS)}


if __name__ == "__main__":
    print(json.dumps(discovery(), indent=2))
