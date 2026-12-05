"""Pure-Python Statuspage.io / Instatus registry, URL builder, and JSON normalizer."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

PRESET_VENDORS: dict[str, str] = {
    "openai": "https://status.openai.com",
    "anthropic": "https://status.anthropic.com",
    "stripe": "https://status.stripe.com",
    "github": "https://www.githubstatus.com",
    "cloudflare": "https://www.cloudflarestatus.com",
    "vercel": "https://www.vercel-status.com",
    "apify": "https://status.apify.com",
    "supabase": "https://status.supabase.com",
    "linear": "https://linearstatus.com",
    "notion": "https://status.notion.so",
    "datadog": "https://status.datadoghq.com",
    "twilio": "https://status.twilio.com",
}


def resolve_vendor_targets(
    vendors: list[str] | None = None,
    custom_urls: list[str] | None = None,
) -> list[tuple[str, str]]:
    """Resolve preset vendor keys and custom URLs into deduplicated (label, base_url) pairs."""
    targets: list[tuple[str, str]] = []
    seen_urls: set[str] = set()

    for raw_key in vendors or []:
        key = str(raw_key).strip().lower()
        if not key:
            continue
        if key in PRESET_VENDORS:
            base_url = PRESET_VENDORS[key].rstrip("/")
            if base_url not in seen_urls:
                seen_urls.add(base_url)
                targets.append((key, base_url))
        elif key.startswith("http://") or key.startswith("https://"):
            parsed = urlparse(key)
            base_url = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
            if base_url not in seen_urls:
                seen_urls.add(base_url)
                targets.append((parsed.netloc, base_url))

    for raw_url in custom_urls or []:
        cleaned = str(raw_url).strip()
        if not cleaned:
            continue
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"Invalid custom status URL: {raw_url}")
        base_url = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        if base_url not in seen_urls:
            seen_urls.add(base_url)
            targets.append((parsed.netloc, base_url))

    return targets


def build_summary_endpoints(base_url: str) -> list[str]:
    """Return ordered candidate JSON status API endpoints for a base status URL."""
    clean = base_url.rstrip("/")
    return [
        f"{clean}/api/v2/summary.json",
        f"{clean}/summary.json",
    ]


def _normalize_atlassian_statuspage(
    payload: dict[str, Any],
    *,
    vendor: str,
    base_url: str,
    include_components: bool,
) -> dict[str, Any]:
    page = payload.get("page") or {}
    status = payload.get("status") or {}
    raw_components = payload.get("components") or []
    raw_incidents = payload.get("incidents") or []
    raw_maint = payload.get("scheduled_maintenances") or []

    degraded_components = [
        {
            "name": str(comp.get("name") or "").strip(),
            "status": str(comp.get("status") or "").strip(),
            "updatedAt": str(comp.get("updated_at") or "").strip(),
        }
        for comp in raw_components
        if isinstance(comp, dict) and str(comp.get("status") or "operational") != "operational"
    ]

    all_components = [
        {
            "name": str(comp.get("name") or "").strip(),
            "status": str(comp.get("status") or "").strip(),
            "updatedAt": str(comp.get("updated_at") or "").strip(),
        }
        for comp in raw_components
        if isinstance(comp, dict)
    ]

    active_incidents = [
        {
            "id": str(inc.get("id") or "").strip(),
            "name": str(inc.get("name") or "").strip(),
            "status": str(inc.get("status") or "").strip(),
            "impact": str(inc.get("impact") or "").strip(),
            "shortlink": str(inc.get("shortlink") or "").strip(),
            "updatedAt": str(inc.get("updated_at") or "").strip(),
        }
        for inc in raw_incidents
        if isinstance(inc, dict)
    ]

    scheduled_maintenances = [
        {
            "id": str(m.get("id") or "").strip(),
            "name": str(m.get("name") or "").strip(),
            "status": str(m.get("status") or "").strip(),
            "scheduledFor": str(m.get("scheduled_for") or "").strip(),
            "scheduledUntil": str(m.get("scheduled_until") or "").strip(),
        }
        for m in raw_maint
        if isinstance(m, dict)
    ]

    indicator = str(status.get("indicator") or "unknown").strip()
    is_healthy = indicator == "none" and not active_incidents and not degraded_components

    record: dict[str, Any] = {
        "vendor": vendor,
        "providerFormat": "atlassian_statuspage",
        "pageName": str(page.get("name") or vendor).strip(),
        "statusPageUrl": str(page.get("url") or base_url).strip(),
        "indicator": indicator,
        "statusDescription": str(status.get("description") or "").strip(),
        "isHealthy": is_healthy,
        "activeIncidentCount": len(active_incidents),
        "degradedComponentCount": len(degraded_components),
        "activeIncidents": active_incidents,
        "degradedComponents": degraded_components,
        "scheduledMaintenances": scheduled_maintenances,
        "updatedAt": str(page.get("updated_at") or "").strip(),
    }
    if include_components:
        record["components"] = all_components
    return record


def _normalize_instatus(
    payload: dict[str, Any],
    *,
    vendor: str,
    base_url: str,
) -> dict[str, Any]:
    page = payload.get("page") or {}
    raw_incidents = payload.get("activeIncidents") or []
    raw_maint = payload.get("activeMaintenances") or []
    page_status = str(page.get("status") or "UNKNOWN").strip()
    is_healthy = page_status.upper() == "UP" and not raw_incidents

    indicator_map = {
        "UP": "none",
        "HASISSUES": "minor",
        "UNDERMAINTENANCE": "maintenance",
    }
    indicator = indicator_map.get(page_status.upper(), page_status.lower())

    active_incidents = [
        {
            "id": str(inc.get("id") or "").strip(),
            "name": str(inc.get("name") or "").strip(),
            "status": str(inc.get("status") or "").strip(),
            "impact": str(inc.get("impact") or "").strip(),
            "shortlink": str(inc.get("url") or "").strip(),
            "updatedAt": str(inc.get("updatedAt") or "").strip(),
        }
        for inc in raw_incidents
        if isinstance(inc, dict)
    ]

    return {
        "vendor": vendor,
        "providerFormat": "instatus",
        "pageName": str(page.get("name") or vendor).strip(),
        "statusPageUrl": str(page.get("url") or base_url).strip(),
        "indicator": indicator,
        "statusDescription": page_status,
        "isHealthy": is_healthy,
        "activeIncidentCount": len(active_incidents),
        "degradedComponentCount": 0,
        "activeIncidents": active_incidents,
        "degradedComponents": [],
        "scheduledMaintenances": raw_maint if isinstance(raw_maint, list) else [],
        "updatedAt": "",
    }


def parse_html_status_fallback(
    html_text: str,
    *,
    vendor: str,
    base_url: str,
) -> dict[str, Any] | None:
    """Fallback HTML status parser for custom status pages without JSON endpoints (e.g. Stripe)."""
    lowered = html_text.lower()
    if "all systems operational" in lowered or "all services operational" in lowered:
        indicator, desc, healthy = "none", "All Systems Operational", True
    elif "major outage" in lowered or "major system outage" in lowered:
        indicator, desc, healthy = "major", "Major System Outage", False
    elif "partial outage" in lowered or "partial system outage" in lowered:
        indicator, desc, healthy = "minor", "Partial System Outage", False
    elif "degraded" in lowered:
        indicator, desc, healthy = "minor", "Degraded Performance", False
    elif "maintenance" in lowered:
        indicator, desc, healthy = "maintenance", "Under Maintenance", False
    else:
        return None

    return {
        "vendor": vendor,
        "providerFormat": "html_fallback",
        "pageName": vendor,
        "statusPageUrl": base_url,
        "indicator": indicator,
        "statusDescription": desc,
        "isHealthy": healthy,
        "activeIncidentCount": 0 if healthy else 1,
        "degradedComponentCount": 0,
        "activeIncidents": [],
        "degradedComponents": [],
        "scheduledMaintenances": [],
        "updatedAt": "",
    }


def parse_status_summary(
    payload: dict[str, Any],
    *,
    vendor: str,
    base_url: str,
    include_components: bool = False,
) -> dict[str, Any]:
    """Normalize Atlassian Statuspage v2 or Instatus summary JSON into one schema."""
    if "status" in payload and isinstance(payload.get("status"), dict):
        return _normalize_atlassian_statuspage(
            payload,
            vendor=vendor,
            base_url=base_url,
            include_components=include_components,
        )
    if "page" in payload and (
        "activeIncidents" in payload or "activeMaintenances" in payload
    ):
        return _normalize_instatus(payload, vendor=vendor, base_url=base_url)

    raise ValueError(f"Unrecognized status JSON format from {base_url}")
