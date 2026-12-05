"""Dual-mode (Batch + Standby MCP) Apify Actor for SaaS & AI Vendor Statuspages."""

from __future__ import annotations

import asyncio
import os
from typing import Annotated, Any

import httpx
from apify import Actor
from fastapi import FastAPI, Header, HTTPException

from src.billing import charge_event
from src.mcp_router import handle_mcp_request
from src.statuspage import (
    build_summary_endpoints,
    parse_html_status_fallback,
    parse_status_summary,
    resolve_vendor_targets,
)

app = FastAPI(title="Vendor Statuspage Monitor MCP")


async def fetch_single_vendor(
    client: httpx.AsyncClient,
    vendor: str,
    base_url: str,
    *,
    include_components: bool = False,
) -> dict[str, Any]:
    """Query candidate status JSON endpoints for a single vendor."""
    last_error = "No compatible status JSON endpoint found"
    for endpoint in build_summary_endpoints(base_url):
        try:
            resp = await client.get(endpoint, follow_redirects=True, timeout=15.0)
            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code} from {endpoint}"
                continue
            payload = resp.json()
            if isinstance(payload, dict):
                return parse_status_summary(
                    payload,
                    vendor=vendor,
                    base_url=base_url,
                    include_components=include_components,
                )
        except Exception as exc:
            last_error = str(exc)

    # HTML fallback for custom status apps without JSON summary endpoints (e.g. status.stripe.com)
    try:
        html_resp = await client.get(base_url, follow_redirects=True, timeout=15.0)
        if html_resp.status_code == 200:
            fallback = parse_html_status_fallback(
                html_resp.text,
                vendor=vendor,
                base_url=base_url,
            )
            if fallback is not None:
                return fallback
    except Exception as exc:
        last_error = str(exc)

    return {
        "vendor": vendor,
        "providerFormat": "error",
        "pageName": vendor,
        "statusPageUrl": base_url,
        "indicator": "error",
        "statusDescription": f"Failed to fetch status: {last_error}",
        "isHealthy": False,
        "activeIncidentCount": 0,
        "degradedComponentCount": 0,
        "activeIncidents": [],
        "degradedComponents": [],
        "scheduledMaintenances": [],
        "updatedAt": "",
    }


async def check_vendors(
    vendors: list[str],
    custom_urls: list[str],
    only_degraded: bool,
    include_components: bool,
) -> list[dict[str, Any]]:
    """Fetch and normalize status across all requested vendors concurrently."""
    targets = resolve_vendor_targets(vendors, custom_urls)
    if not targets:
        return []

    async with httpx.AsyncClient(
        headers={"Accept": "application/json", "User-Agent": "ApifyVendorStatusBot/1.0"}
    ) as client:
        records = await asyncio.gather(
            *[
                fetch_single_vendor(
                    client,
                    vendor,
                    base_url,
                    include_components=include_components,
                )
                for vendor, base_url in targets
            ]
        )

    if only_degraded:
        return [
            rec
            for rec in records
            if not rec["isHealthy"] and rec["providerFormat"] != "error"
        ]
    return list(records)


@app.get("/")
async def readiness_check(
    x_apify_container_server_readiness_probe: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Respond to Apify Standby container readiness probes and health checks."""
    return {
        "status": "ready",
        "actor": "vendor-statuspage-mcp",
        "readinessProbe": bool(x_apify_container_server_readiness_probe),
    }


@app.post("/status")
async def rest_status(
    payload: dict[str, Any],
    x_actor_request_id: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """REST endpoint for direct vendor status queries in Standby mode."""
    vendors = payload.get("vendors") or ["openai", "anthropic", "stripe"]
    custom_urls = payload.get("customStatusUrls") or []
    only_degraded = bool(payload.get("onlyDegradedOrActive", False))
    include_components = bool(payload.get("includeComponents", False))

    try:
        records = await check_vendors(vendors, custom_urls, only_degraded, include_components)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if x_actor_request_id:
        for _ in records:
            ok = await charge_event(
                Actor,
                "vendor-status-checked",
                count=1,
                request_id=x_actor_request_id,
            )
            if not ok:
                raise HTTPException(status_code=402, detail="Pay-per-event limit reached.")

    return {"count": len(records), "results": records}


@app.post("/mcp")
async def mcp_endpoint(
    rpc_body: dict[str, Any],
    x_actor_request_id: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """JSON-RPC 2.0 MCP endpoint for AI agent integrations in Standby mode."""
    charged_count = 0

    async def _checked_fn(
        vendors: list[str],
        custom_urls: list[str],
        only_degraded: bool,
        include_components: bool,
    ) -> list[dict[str, Any]]:
        nonlocal charged_count
        records = await check_vendors(vendors, custom_urls, only_degraded, include_components)
        if x_actor_request_id:
            for _ in records:
                ok = await charge_event(
                    Actor,
                    "vendor-status-checked",
                    count=1,
                    request_id=x_actor_request_id,
                )
                if not ok:
                    raise HTTPException(status_code=402, detail="Pay-per-event limit reached.")
                charged_count += 1
        return records

    return await handle_mcp_request(rpc_body, check_status_fn=_checked_fn)


async def run_batch_mode() -> None:
    """Standard scheduled/manual batch Actor execution."""
    actor_input = await Actor.get_input() or {}
    vendors = actor_input.get("vendors")
    if vendors is None:
        vendors = ["openai", "anthropic", "stripe", "github", "cloudflare", "vercel"]
    custom_urls = actor_input.get("customStatusUrls") or []
    only_degraded = bool(actor_input.get("onlyDegradedOrActive", False))
    include_components = bool(actor_input.get("includeComponents", False))

    records = await check_vendors(vendors, custom_urls, only_degraded, include_components)
    for rec in records:
        await Actor.push_data(rec)
        can_continue = await charge_event(Actor, "vendor-status-checked", count=1)
        if not can_continue:
            Actor.log.info("Pay-per-event charge limit reached; stopping cleanly.")
            break


async def main() -> None:
    async with Actor:
        if os.environ.get("APIFY_META_ORIGIN") == "STANDBY":
            import uvicorn

            port = int(
                getattr(Actor.config, "standby_port", None)
                or getattr(Actor.config, "container_port", None)
                or os.environ.get("ACTOR_STANDBY_PORT", "4321")
            )
            Actor.log.info(f"Starting Standby MCP server on port {port}...")
            config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
            server = uvicorn.Server(config)
            await server.serve()
        else:
            await run_batch_mode()


if __name__ == "__main__":
    asyncio.run(main())
