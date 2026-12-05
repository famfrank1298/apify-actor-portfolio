"""Lightweight JSON-RPC 2.0 MCP router for Vendor Statuspage Monitor."""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from src.statuspage import PRESET_VENDORS

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC = [
    {
        "name": "list_supported_vendors",
        "description": "List built-in AI and SaaS vendor keys supported out of the box.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "check_vendor_status",
        "description": (
            "Check live operational status, degraded components, and active incidents "
            "for one or more preset vendors or custom Statuspage/Instatus URLs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "vendors": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Preset vendor keys (e.g. ['openai', 'anthropic', 'stripe']).",
                },
                "customStatusUrls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Custom Statuspage.io or Instatus URLs.",
                },
                "onlyDegradedOrActive": {
                    "type": "boolean",
                    "default": False,
                },
                "includeComponents": {
                    "type": "boolean",
                    "default": False,
                },
            },
        },
    },
]


StatusCheckerFn = Callable[
    [list[str], list[str], bool, bool],
    Awaitable[list[dict[str, Any]]],
]


async def handle_mcp_request(
    rpc_body: dict[str, Any],
    *,
    check_status_fn: StatusCheckerFn,
) -> dict[str, Any]:
    """Handle JSON-RPC 2.0 MCP methods: initialize, tools/list, and tools/call."""
    req_id = rpc_body.get("id")
    method = rpc_body.get("method")
    params = rpc_body.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "vendor-statuspage-mcp",
                    "version": "1.0.0",
                },
            },
        }

    if method == "notifications/initialized":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS_SPEC},
        }

    if method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments") or {}

        if tool_name == "list_supported_vendors":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(PRESET_VENDORS, indent=2),
                        }
                    ],
                },
            }

        if tool_name == "check_vendor_status":
            vendors = args.get("vendors") or ["openai", "anthropic", "stripe"]
            custom_urls = args.get("customStatusUrls") or []
            only_degraded = bool(args.get("onlyDegradedOrActive", False))
            include_components = bool(args.get("includeComponents", False))

            records = await check_status_fn(
                vendors,
                custom_urls,
                only_degraded,
                include_components,
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(records, indent=2),
                        }
                    ],
                },
            }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Unknown tool: {tool_name}",
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {
            "code": -32601,
            "message": f"Method not found: {method}",
        },
    }
