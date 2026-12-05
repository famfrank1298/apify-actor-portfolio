"""Pay-Per-Event billing helper supporting both batch and Standby multi-tenant requests."""

from __future__ import annotations

from typing import Any


async def charge_event(
    actor: Any,
    event_name: str,
    count: int = 1,
    *,
    request_id: str | None = None,
) -> bool:
    """Charge PPE event. Passes request_id in Standby mode when provided."""
    try:
        kwargs: dict[str, Any] = {"event_name": event_name, "count": count}
        if request_id:
            kwargs["request_id"] = request_id
        result = await actor.charge(**kwargs)
        if hasattr(result, "event_charge_limit_reached"):
            return not bool(result.event_charge_limit_reached)
        if isinstance(result, dict):
            if result.get("event_charge_limit_reached") or result.get("eventChargeLimitReached"):
                return False
            if result.get("success") is False:
                return False
        return True
    except Exception as exc:
        actor.log.debug(f"PPE charge skipped/non-fatal for '{event_name}': {exc}")
        return True
