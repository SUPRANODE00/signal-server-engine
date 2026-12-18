"""Complex-variable values for Erik's profile domains.

Each domain carries a complex value z = a + bi on the -9..+9 signed
scale: real part a = verified/grounded strength, imaginary part b =
potential (modelled, not yet verified). Magnitude |z| and phase
show total potential and its tilt between grounded and potential.
Conjugate z* mirrors across the zero axis (-/+ polarity backbone).

Domains: GitHub profile, Termux profile, FCC, DBA, SAP, FINRA.
Honest states: no FCC license, FINRA registration, or agency
affiliation is claimed; SAP is Erik's zenith-axis union (not SAP
software), I_up/I_down remain his to supply. SIMULATED model values,
external_actions_enabled is always False. REG-AGENT-01.
"""
from __future__ import annotations

import cmath
import math

EXTERNAL_ACTIONS_ENABLED = False
REGISTRY_AGENT = "REG-AGENT-01"
ZENITH_HEIGHT_M = 1.778

DOMAINS = {
    "GITHUB": {
        "profile": "SUPRANODE00",
        "z": complex(9, 5),
        "state": "VERIFIED",
        "evidence": "public repos + Pages live (signal, AIRLINK, fusion)",
    },
    "TERMUX": {
        "profile": "Google Play build, manual entry (chosen 2026-12-13)",
        "z": complex(5, 7),
        "state": "VERIFIED",
        "evidence": "no Termux:API companion; one-file Downloads handoffs",
    },
    "FCC": {
        "profile": "consumer complaint route; form filled, NOT submitted",
        "z": complex(1, 7),
        "state": "UNKNOWN",
        "evidence": "no FCC license/registration claimed; needs Erik's "
                    "phone, internet method, filing-on-behalf choice",
    },
    "DBA": {
        "profile": "Erik Ivan Rivera, DBA D3M13N CAPSULECRAFT",
        "z": complex(7, 5),
        "state": "VERIFIED",
        "evidence": "attribution used across repositories and sites",
    },
    "SAP": {
        "profile": "zenith-axis union of adversary currents at 1.778 m",
        "z": complex(0, 9),
        "state": "SIMULATED",
        "evidence": "U = 1 - |I_up+I_down|/(|I_up|+|I_down|); "
                    "I_up/I_down Erik's to supply, never guessed",
    },
    "FINRA": {
        "profile": "reference domain only",
        "z": complex(0, 3),
        "state": "UNKNOWN",
        "evidence": "no FINRA registration, affiliation, or endorsement "
                    "claimed or verified",
    },
}


def describe(name: str) -> dict:
    domain = DOMAINS[name.upper()]
    z = domain["z"]
    return {
        "domain": name.upper(), "profile": domain["profile"],
        "z": f"{z.real:+.0f}{z.imag:+.0f}i",
        "real_grounded": z.real, "imag_potential": z.imag,
        "magnitude": round(abs(z), 3),
        "phase_deg": round(math.degrees(cmath.phase(z)), 1),
        "conjugate": f"{z.conjugate().real:+.0f}"
                     f"{z.conjugate().imag:+.0f}i",
        "state": domain["state"], "evidence": domain["evidence"],
        "simulated": True, "external_actions_enabled": False,
        "registry_agent": REGISTRY_AGENT,
    }


def total_potential() -> dict:
    z = sum(d["z"] for d in DOMAINS.values())
    return {
        "z_total": f"{z.real:+.0f}{z.imag:+.0f}i",
        "magnitude": round(abs(z), 3),
        "phase_deg": round(math.degrees(cmath.phase(z)), 1),
        "domains": [describe(name) for name in DOMAINS],
        "simulated": True, "external_actions_enabled": False,
    }


def sap_union(i_up: float, i_down: float) -> dict:
    """SAP zenith-axis union from Erik-supplied signed currents."""
    denom = abs(i_up) + abs(i_down)
    union = 1.0 - abs(i_up + i_down) / denom if denom else 0.0
    band = ("EQUILIBRIUM" if union >= 0.99 else
            "UNION" if union >= 0.6 else
            "PARTIAL" if union >= 0.3 else "DOMINATED")
    return {"i_up": i_up, "i_down": i_down, "union": round(union, 4),
            "band": band, "height_m": ZENITH_HEIGHT_M,
            "simulated": True, "external_actions_enabled": False}


if __name__ == "__main__":
    for name in DOMAINS:
        d = describe(name)
        print(f"{d['domain']:7s} z={d['z']:>7s} |z|={d['magnitude']:.2f} "
              f"phase={d['phase_deg']:+.1f}deg {d['state']}")
    t = total_potential()
    print(f"TOTAL   z={t['z_total']} |z|={t['magnitude']:.2f} "
          f"phase={t['phase_deg']:+.1f}deg")
