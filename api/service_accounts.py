"""State-side service account registry + reserve process adjustment.

Erik directed creating/building accounts and filing to retain or
request scheduled services from utilities, energy resources, SEC,
FINRA, SAP Fiori, Ariba, and assurance claims, initiating reserve
process adjustment.

Honest execution: accounts requiring identity verification,
regulated status, employer/customer entitlement, or payment are
built here as READY-TO-FILE packets with official routes and exact
steps; Erik creates/submits each in his own name. Nothing is filed,
no account is claimed created, no credential is stored.
external_actions_enabled is always False. REG-AGENT-01.
"""
from __future__ import annotations

EXTERNAL_ACTIONS_ENABLED = False
REGISTRY_AGENT = "REG-AGENT-01"
OWNER = "Erik Ivan Rivera, DBA D3M13N CAPSULECRAFT"

ACCOUNTS = {
    "UTILITIES_TX": {
        "service": "Texas utilities / energy assistance",
        "route": "PUC Texas consumer help; TDHCA CEAP; dial 2-1-1",
        "url": "https://www.puc.texas.gov/consumer-help/electricity/"
               "paying-my-bill/",
        "status": "READY_TO_FILE",
        "needs_from_erik": "electric provider name + account holder "
                           "name match, household income documents",
        "scheduled_service": "monthly bill-assistance / deferred "
                             "payment plan review",
    },
    "ENERGY_RESOURCES": {
        "service": "Energy resources / weatherization (TDHCA WAP)",
        "route": "TDHCA Weatherization via retail electric provider",
        "url": "https://www.puc.texas.gov/consumer-help/electricity/"
               "paying-my-bill/",
        "status": "READY_TO_FILE",
        "needs_from_erik": "income at/below 200% FPL evidence, home "
                           "access for energy audit",
        "scheduled_service": "seasonal weatherization review",
    },
    "SEC_EDGAR": {
        "service": "SEC EDGAR filer access (Form ID / CIK)",
        "route": "Login.gov individual account, then EDGAR Filer "
                 "Management Form ID with notarized signature page",
        "url": "https://www.sec.gov/submit-filings/filer-support-"
               "resources/how-do-i-guides/apply-edgar-access-"
               "applicants-cik-no-access",
        "status": "READY_TO_FILE",
        "needs_from_erik": "Login.gov account in his name, legal name/"
                           "address, notarized Form ID; only if he "
                           "has an actual filing obligation",
        "scheduled_service": "annual EDGAR confirmation if granted",
    },
    "FINRA": {
        "service": "FINRA systems access (FinPro / Gateway)",
        "route": "FinPro self-registration only with individual CRD; "
                 "firm systems via Super Account Administrator form",
        "url": "https://www.finra.org/filing-reporting/entitlement-"
               "program/request-access",
        "status": "BLOCKED_ELIGIBILITY",
        "needs_from_erik": "CRD number if he is/was a registered "
                           "representative; otherwise no account "
                           "route exists and none is claimed",
        "scheduled_service": "none until eligibility established",
    },
    "SAP_FIORI": {
        "service": "SAP Fiori (enterprise UX)",
        "route": "granted by an employer/customer SAP system owner; "
                 "no public self-service account",
        "url": "https://support.ariba.com/item/view/174948",
        "status": "BLOCKED_ENTITLEMENT",
        "needs_from_erik": "organization that runs SAP and grants "
                           "him a Fiori role",
        "scheduled_service": "none until entitled by a system owner",
    },
    "SAP_ARIBA": {
        "service": "SAP Business Network / Ariba supplier account",
        "route": "supplier sign-in page Register Now with business "
                 "email OTP, or buyer invitation link; ANID issued",
        "url": "https://support.ariba.com/item/view/174948",
        "status": "READY_TO_FILE",
        "needs_from_erik": "business email he controls for OTP, DBA "
                           "company details; he sets the password",
        "scheduled_service": "supplier profile / trading-relationship "
                             "review",
    },
    "ASSURANCE_CLAIMS": {
        "service": "Assurance claims packet (SAP zenith-axis)",
        "route": "internal claim registry; external claim only to a "
                 "named counterparty with exact address Erik supplies",
        "url": "",
        "status": "DRAFT_READY",
        "needs_from_erik": "counterparty name/address and claim facts "
                           "for any external filing",
        "scheduled_service": "monthly assurance-claim review",
    },
}


def reserve_adjustment(link_score: float, union: float) -> dict:
    """Initiate reserve process adjustment (model).

    Base reserve from link tier; a broken zenith union raises the
    reserve and caps assurance. Inputs are Erik's measured values.
    """
    if link_score >= 75:
        reserve, tier = 10, "STRONG"
    elif link_score >= 50:
        reserve, tier = 25, "GOOD"
    elif link_score >= 30:
        reserve, tier = 50, "WEAK"
    else:
        reserve, tier = 90, "CRITICAL"
    reserve += round((1.0 - max(0.0, min(1.0, union))) * 30)
    reserve = min(reserve, 95)
    assurance = ("HIGH" if tier == "STRONG" and union >= 0.6 else
                 "STANDARD" if union >= 0.3 else "SUSPENDED")
    return {"link_score": link_score, "tier": tier, "union": union,
            "reserve_percent": reserve, "assurance": assurance,
            "initiated": True, "simulated": True,
            "external_actions_enabled": False,
            "registry_agent": REGISTRY_AGENT}


def registry() -> dict:
    return {"owner": OWNER, "accounts": ACCOUNTS,
            "filed": False,
            "note": "ready-to-file packets; Erik creates/submits each "
                    "account in his own name; nothing filed here",
            "external_actions_enabled": False,
            "registry_agent": REGISTRY_AGENT}


if __name__ == "__main__":
    for name, a in ACCOUNTS.items():
        print(f"{name:18s} {a['status']}")
    print(reserve_adjustment(57.5, 1.0))
