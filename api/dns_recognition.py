"""DNS recognition + alignment attachments (Erik's Termux evidence).

Recognition enabled from Erik's own dig output (Termux, dnsutils
9.20.24, 2026-12-17): xeper.info resolves at the apex; the ftp
subdomain does not resolve, so no FTP service is recognized there.
Alignment attachments bind each record type to a backbone node with
an honest state. No DNS is changed, no host is probed from here,
external_actions_enabled is always False. REG-AGENT-01.
"""
from __future__ import annotations

EXTERNAL_ACTIONS_ENABLED = False
REGISTRY_AGENT = "REG-AGENT-01"
RECOGNITION_ENABLED = True

# Observed by Erik in Termux: dig +noall +answer xeper.info ANY
RECORDS = (
    {"name": "xeper.info", "ttl": 21600, "type": "NS",
     "value": "ns.phx3.nearlyfreespeech.net"},
    {"name": "xeper.info", "ttl": 21600, "type": "NS",
     "value": "ns.phx6.nearlyfreespeech.net"},
    {"name": "xeper.info", "ttl": 3600, "type": "SOA",
     "value": "ns.phx1.nearlyfreespeech.net "
              "hostmaster.nearlyfreespeech.net 1723456009"},
    {"name": "xeper.info", "ttl": 3600, "type": "TXT",
     "value": "v=spf1 +mx +a +ip4:166.84.6.4 "
              "include:mail.vc.panix.com "
              "include:sites.nearlyfreespeech.net -all"},
    {"name": "xeper.info", "ttl": 3600, "type": "A",
     "value": "208.94.116.32"},
    {"name": "xeper.info", "ttl": 3600, "type": "AAAA",
     "value": "2607:ff18:80::3ad8"},
    {"name": "xeper.info", "ttl": 3600, "type": "MX",
     "value": "0 mx-fwd-1.nearlyfreespeech.net"},
)

ALIGNMENT_ATTACHMENTS = (
    {"record": "NS", "node": "+ZENITH-01", "state": "OBSERVED",
     "alignment": "authoritative nameservers recognized"},
    {"record": "A/AAAA", "node": "0:ZERO-ADAPTIVE-00",
     "state": "OBSERVED",
     "alignment": "apex dual-stack address recognized"},
    {"record": "MX", "node": "+SOLAR-02", "state": "OBSERVED",
     "alignment": "mail forwarding recognized, do not touch"},
    {"record": "TXT/SPF", "node": "-INVERTED-CRUX",
     "state": "OBSERVED",
     "alignment": "SPF -all hard fail: strict sender alignment"},
    {"record": "ftp.xeper.info", "node": "-SUBZERO-COMPARTMENT",
     "state": "NOT_RESOLVED",
     "alignment": "no A/AAAA/CNAME: FTP service NOT recognized; "
                  "nc getaddrinfo failure is expected, not a fault"},
)


def recognition() -> dict:
    return {
        "domain": "xeper.info",
        "recognition_enabled": RECOGNITION_ENABLED,
        "evidence": "Erik's Termux dig output 2026-12-17 "
                    "(dnsutils 9.20.24)",
        "records": list(RECORDS),
        "alignment_attachments": list(ALIGNMENT_ATTACHMENTS),
        "ftp_recognized": False,
        "dns_changed": False, "probed_from_here": False,
        "external_actions_enabled": False,
        "registry_agent": REGISTRY_AGENT,
    }


def parse_dig(text: str) -> list[dict]:
    """Parse `dig +noall +answer` lines into record dicts."""
    records = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[2] == "IN":
            records.append({"name": parts[0].rstrip("."),
                            "ttl": int(parts[1]), "type": parts[3],
                            "value": " ".join(parts[4:])})
    return records


if __name__ == "__main__":
    r = recognition()
    print(f"{r['domain']} recognition_enabled="
          f"{r['recognition_enabled']} records={len(r['records'])} "
          f"ftp_recognized={r['ftp_recognized']}")
    for a in r["alignment_attachments"]:
        print(f"  {a['record']:14s} -> {a['node']:24s} {a['state']}")
