"""Pure-Python query builder and recompete filter for USAspending API v2."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

USASPENDING_SEARCH_URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"

AWARD_FIELDS = [
    "Award ID",
    "Recipient Name",
    "Award Amount",
    "Start Date",
    "End Date",
    "Awarding Agency",
    "Awarding Sub Agency",
    "NAICS Code",
    "PSC Code",
    "Description",
    "generated_internal_id",
]


def build_spending_payload(
    *,
    today: date,
    naics_codes: list[str] | None = None,
    keywords: list[str] | None = None,
    award_type_codes: list[str] | None = None,
    min_days_to_expiration: int = 30,
    max_days_to_expiration: int = 365,
    min_award_amount: float = 100000.0,
    page: int = 1,
    limit: int = 100,
) -> dict[str, Any]:
    """Build a valid POST payload for USAspending spending_by_award search."""
    if min_days_to_expiration > max_days_to_expiration:
        raise ValueError("minDaysToExpiration cannot exceed maxDaysToExpiration.")

    window_end = today + timedelta(days=max_days_to_expiration)
    # Query active contracts started in the last 5 years overlapping the expiration window.
    historical_start = (today - timedelta(days=365 * 5)).isoformat()

    filters: dict[str, Any] = {
        "time_period": [
            {
                "start_date": historical_start,
                "end_date": window_end.isoformat(),
            }
        ],
        "award_type_codes": award_type_codes or ["A", "B", "C", "D"],
    }

    cleaned_naics = [str(code).strip() for code in (naics_codes or []) if str(code).strip()]
    if cleaned_naics:
        filters["naics_codes"] = cleaned_naics

    cleaned_keywords = [str(kw).strip() for kw in (keywords or []) if str(kw).strip()]
    if cleaned_keywords:
        filters["keywords"] = cleaned_keywords

    if min_award_amount > 0:
        filters["award_amounts"] = [{"lower_bound": float(min_award_amount)}]

    return {
        "fields": AWARD_FIELDS,
        "filters": filters,
        "sort": "Award Amount",
        "order": "desc",
        "page": page,
        "limit": limit,
        "subawards": False,
    }


def classify_recompete_window(days_until_expiration: int) -> str:
    """Bucket an expiring award into BD pipeline urgency bands."""
    if days_until_expiration <= 90:
        return "0-90d"
    if days_until_expiration <= 180:
        return "91-180d"
    if days_until_expiration <= 365:
        return "181-365d"
    return "365d+"


def _parse_iso_date(raw: Any) -> date | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


def filter_and_normalize_awards(
    rows: list[dict[str, Any]],
    *,
    today: date,
    min_days_to_expiration: int,
    max_days_to_expiration: int,
    min_award_amount: float,
) -> list[dict[str, Any]]:
    """Filter raw USAspending rows to true recompetes and normalize fields."""
    results: list[dict[str, Any]] = []
    for row in rows:
        end_dt = _parse_iso_date(row.get("End Date"))
        if end_dt is None:
            continue

        days_left = (end_dt - today).days
        if days_left < min_days_to_expiration or days_left > max_days_to_expiration:
            continue

        raw_amount = row.get("Award Amount")
        try:
            amount = float(raw_amount) if raw_amount is not None else 0.0
        except (TypeError, ValueError):
            amount = 0.0

        if amount < min_award_amount:
            continue

        internal_id = str(row.get("generated_internal_id") or "").strip()
        award_url = (
            f"https://www.usaspending.gov/award/{internal_id}"
            if internal_id
            else ""
        )

        naics_val = row.get("NAICS Code") or row.get("NAICS") or ""
        psc_val = row.get("PSC Code") or row.get("PSC") or ""

        results.append(
            {
                "awardId": str(row.get("Award ID") or "").strip(),
                "incumbentVendor": str(row.get("Recipient Name") or "").strip(),
                "awardAmount": round(amount, 2),
                "awardingAgency": str(row.get("Awarding Agency") or "").strip(),
                "awardingSubAgency": str(row.get("Awarding Sub Agency") or "").strip(),
                "naicsCode": str(naics_val).strip(),
                "pscCode": str(psc_val).strip(),
                "startDate": str(row.get("Start Date") or "").strip()[:10],
                "endDate": end_dt.isoformat(),
                "daysUntilExpiration": days_left,
                "recompeteWindow": classify_recompete_window(days_left),
                "description": str(row.get("Description") or "").strip(),
                "awardUrl": award_url,
                "internalId": internal_id,
            }
        )

    results.sort(key=lambda item: (item["daysUntilExpiration"], -item["awardAmount"]))
    return results
