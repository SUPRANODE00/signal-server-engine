"""Enabling service contact points registry loader/validator.

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

SSE-001 supplement: the authorized carrier/PBX/host services that
empower accomplishing the activation objectives, as a machine-readable
registry (registry/service-contact-points.json).

Read-only by design: loading/validating the registry makes no external
calls, contacts no provider, and creates no account.
``external_actions_enabled`` is false for the registry and every entry.

Validation rejects:
- missing/unknown schema fields, categories, or statuses;
- any entry claiming CONTACTED / PROVISIONED / ACTIVE without an
  explicit non-empty ``evidence`` field (nothing has been contacted,
  signed up for, or purchased in this build);
- credential-like values anywhere in an entry (secrets belong in the
  provider portal / host environment only, never in this repository);
- non-HTTPS official URLs (null is allowed and means "not verified").
"""
import json
import os
import re

CATEGORIES = {
    "carrier_sip_trunk",
    "pbx",
    "cloud_daemon_host",
    "webrtc_media",
    "documentation_support",
}

STATUSES = {
    "NOT_CONTACTED",
    "NOT_PROVISIONED",
    "EXISTING_ACCOUNT_PAYMENT_PENDING",
    # Claim statuses: valid enum values, but validation requires an
    # evidence field before any entry may use them.
    "CONTACTED",
    "PROVISIONED",
    "ACTIVE",
}

_CLAIM_STATUSES = {"CONTACTED", "PROVISIONED", "ACTIVE"}

REQUIRED_ENTRY_FIELDS = (
    "id", "category", "provider", "enables", "official_url",
    "pricing_snapshot_usd", "contact_route", "required_inputs_from_erik",
    "env_vars_it_fills", "status", "external_actions_enabled", "notes",
)

# Credential-like assignment (a secret name, separator, and value).
# Placeholder REPLACE_ME and env-var *names* (ARI_PASSWORD listed as a
# name to fill) are not values and do not match this pattern.
_CREDENTIAL_RE = re.compile(
    r"(?i)\b(password|passwd|api[_-]?key|secret|token|credential)s?\s*[:=]\s*"
    r"(?!REPLACE_ME\b|None\b|null\b)\S+"
)


def default_registry_path() -> str:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(repo_root, "registry", "service-contact-points.json")


def _credential_like(value) -> bool:
    if isinstance(value, str):
        return bool(_CREDENTIAL_RE.search(value))
    if isinstance(value, dict):
        return any(_credential_like(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_credential_like(v) for v in value)
    return False


def validate_registry(data) -> list:
    """Return a list of validation errors (empty means valid)."""
    errors = []
    if not isinstance(data, dict):
        return ["registry root must be an object"]
    if data.get("external_actions_enabled") is not False:
        errors.append("registry external_actions_enabled must be false")
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        return errors + ["registry entries must be a non-empty list"]
    seen_ids = set()
    for entry in entries:
        if not isinstance(entry, dict):
            errors.append("entry must be an object")
            continue
        entry_id = entry.get("id", "<missing id>")
        for field_name in REQUIRED_ENTRY_FIELDS:
            if field_name not in entry:
                errors.append(f"{entry_id}: missing field {field_name}")
        if entry_id in seen_ids:
            errors.append(f"{entry_id}: duplicate id")
        seen_ids.add(entry_id)
        if entry.get("category") not in CATEGORIES:
            errors.append(f"{entry_id}: unknown category {entry.get('category')!r}")
        status = entry.get("status")
        if status not in STATUSES:
            errors.append(f"{entry_id}: unknown status {status!r}")
        elif status in _CLAIM_STATUSES and not str(
            entry.get("evidence") or ""
        ).strip():
            errors.append(
                f"{entry_id}: status {status} claims contact/provisioning "
                "without an evidence field"
            )
        if entry.get("external_actions_enabled") is not False:
            errors.append(f"{entry_id}: external_actions_enabled must be false")
        url = entry.get("official_url")
        if url is not None and not (
            isinstance(url, str) and url.startswith("https://")
        ):
            errors.append(f"{entry_id}: official_url must be https or null")
        pricing = entry.get("pricing_snapshot_usd")
        if pricing is not None:
            if not isinstance(pricing, dict) or not pricing.get("as_of"):
                errors.append(
                    f"{entry_id}: pricing_snapshot_usd needs an as_of date")
        if _credential_like(entry):
            errors.append(
                f"{entry_id}: credential-like value present; secrets belong "
                "in the provider portal / host env only"
            )
    return errors


def load_registry(path=None) -> dict:
    """Load and validate the registry; raise ValueError if invalid."""
    with open(path or default_registry_path(), encoding="utf-8") as fh:
        data = json.load(fh)
    errors = validate_registry(data)
    if errors:
        raise ValueError("invalid service contact points registry: "
                         + "; ".join(errors))
    return data


def summary_counts(data) -> dict:
    by_category, by_status = {}, {}
    for entry in data.get("entries", []):
        by_category[entry["category"]] = by_category.get(entry["category"], 0) + 1
        by_status[entry["status"]] = by_status.get(entry["status"], 0) + 1
    return {
        "total": len(data.get("entries", [])),
        "by_category": by_category,
        "by_status": by_status,
    }


def cheapest_path_estimate(data) -> dict:
    """First-month estimate range from the registry's snapshot components.

    Estimate only (verify at signup, taxes/fees extra). Prepaid deposits
    are cash outlay/credit, not consumed cost, and are excluded.
    """
    path = data.get("cheapest_viable_path") or {}
    c = path.get("components_usd") or {}
    low = round(
        c.get("carrier_fixed_first_month_low", 0)
        + c.get("test_minutes_allowance", 0)
        + c.get("daemon_host_monthly_low", 0)
        + c.get("asterisk_self_hosted", 0),
        2,
    )
    high = round(
        c.get("carrier_fixed_first_month_high", 0)
        + c.get("test_minutes_allowance", 0)
        + c.get("daemon_host_monthly_high", 0)
        + c.get("asterisk_self_hosted", 0),
        2,
    )
    return {
        "description": path.get("description", ""),
        "components_usd": c,
        "component_notes": path.get("component_notes", {}),
        "estimated_first_month_low_usd": low,
        "estimated_first_month_high_usd": high,
        "label": "ESTIMATE from 2026-12-19 snapshots; verify at signup, "
                 "taxes/fees extra; prepaid deposits excluded.",
    }
