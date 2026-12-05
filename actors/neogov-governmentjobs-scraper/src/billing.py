"""Pay-Per-Event billing helper with safe local fallback."""

from __future__ import annotations

from typing import Any


async def charge_event(actor: Any, event_name: str, count: int = 1) -> bool:
    """Charge a single Pay-Per-Event unit. Returns False if user charge limit reached."""
    try:
        result = await actor.charge(event_name=event_name, count=count)
        if hasattr(result, "event_charge_limit_reached"):
            return not bool(result.event_charge_limit_reached)
        if isinstance(result, dict):
            if result.get("event_charge_limit_reached") or result.get("eventChargeLimitReached"):
                return False
        return True
    except Exception as exc:  # Local runs outside Apify Cloud may not have PPE configured.
        actor.log.debug(f"PPE charge skipped/non-fatal for '{event_name}': {exc}")
        return True
