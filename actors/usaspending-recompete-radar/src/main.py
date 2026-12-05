"""Apify Actor entrypoint for USASpending Federal Contract Recompete Radar."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import httpx
from apify import Actor

from src.billing import charge_event
from src.recompete import (
    USASPENDING_SEARCH_URL,
    build_spending_payload,
    filter_and_normalize_awards,
)

MAX_API_PAGES = 10


async def _post_usaspending(
    client: httpx.AsyncClient,
    payload: dict[str, Any],
    retries: int = 3,
) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = await client.post(USASPENDING_SEARCH_URL, json=payload, timeout=30.0)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"USASpending API request failed: {last_exc}")


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        naics_codes = actor_input.get("naicsCodes")
        if naics_codes is None:
            naics_codes = ["541512"]
        keywords = actor_input.get("keywords") or []
        award_type_codes = actor_input.get("awardTypeCodes") or ["A", "B", "C", "D"]
        min_days = int(actor_input.get("minDaysToExpiration") if actor_input.get("minDaysToExpiration") is not None else 30)
        max_days = int(actor_input.get("maxDaysToExpiration") or 365)
        min_amount = float(actor_input.get("minAwardAmount") if actor_input.get("minAwardAmount") is not None else 100000.0)
        max_results = int(actor_input.get("maxResults") or 50)

        today = date.today()
        collected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        async with httpx.AsyncClient(
            headers={"Content-Type": "application/json", "Accept": "application/json"}
        ) as client:
            for page in range(1, MAX_API_PAGES + 1):
                payload = build_spending_payload(
                    today=today,
                    naics_codes=naics_codes,
                    keywords=keywords,
                    award_type_codes=award_type_codes,
                    min_days_to_expiration=min_days,
                    max_days_to_expiration=max_days,
                    min_award_amount=min_amount,
                    page=page,
                    limit=100,
                )
                Actor.log.info(f"Querying USAspending page {page}...")
                data = await _post_usaspending(client, payload)
                raw_rows = data.get("results") or []
                if not raw_rows:
                    break

                normalized = filter_and_normalize_awards(
                    raw_rows,
                    today=today,
                    min_days_to_expiration=min_days,
                    max_days_to_expiration=max_days,
                    min_award_amount=min_amount,
                )
                for item in normalized:
                    dedupe_key = item["internalId"] or item["awardId"]
                    if dedupe_key in seen_ids:
                        continue
                    seen_ids.add(dedupe_key)
                    collected.append(item)
                    if len(collected) >= max_results:
                        break

                has_next = bool((data.get("page_metadata") or {}).get("hasNext"))
                if not has_next or len(collected) >= max_results:
                    break
                await asyncio.sleep(0.3)

        collected.sort(key=lambda item: (item["daysUntilExpiration"], -item["awardAmount"]))
        collected = collected[:max_results]
        Actor.log.info(f"Found {len(collected)} expiring contract recompetes.")

        for record in collected:
            await Actor.push_data(record)
            can_continue = await charge_event(Actor, "recompete-record", count=1)
            if not can_continue:
                Actor.log.info("Pay-per-event charge limit reached; stopping cleanly.")
                break


if __name__ == "__main__":
    asyncio.run(main())
