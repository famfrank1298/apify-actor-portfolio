"""Unit tests for Vendor Statuspage Monitor and MCP JSON-RPC router."""

from __future__ import annotations

import asyncio
import json
import unittest

from src.mcp_router import handle_mcp_request
from src.statuspage import (
    build_summary_endpoints,
    parse_html_status_fallback,
    parse_status_summary,
    resolve_vendor_targets,
)

SAMPLE_ATLASSIAN_JSON = {
    "page": {
        "name": "OpenAI",
        "url": "https://status.openai.com",
        "updated_at": "2026-12-05T18:00:00.000Z",
    },
    "status": {
        "indicator": "minor",
        "description": "Partial System Outage",
    },
    "components": [
        {"name": "API", "status": "partial_outage", "updated_at": "2026-12-05T18:00:00Z"},
        {"name": "Playground", "status": "operational", "updated_at": "2026-12-05T17:00:00Z"},
    ],
    "incidents": [
        {
            "id": "inc-1",
            "name": "Elevated API errors",
            "status": "investigating",
            "impact": "minor",
            "shortlink": "https://stspg.io/xyz",
            "updated_at": "2026-12-05T18:00:00Z",
        }
    ],
    "scheduled_maintenances": [],
}

SAMPLE_INSTATUS_JSON = {
    "page": {
        "name": "Acme Cloud",
        "url": "https://status.acme.dev",
        "status": "UP",
    },
    "activeIncidents": [],
    "activeMaintenances": [],
}


class TestVendorStatuspage(unittest.TestCase):
    def test_resolve_vendor_targets(self) -> None:
        targets = resolve_vendor_targets(
            vendors=["openai", "OpenAI", "github"],
            custom_urls=["https://status.example.com/some/path"],
        )
        self.assertEqual(
            targets,
            [
                ("openai", "https://status.openai.com"),
                ("github", "https://www.githubstatus.com"),
                ("status.example.com", "https://status.example.com"),
            ],
        )
        with self.assertRaises(ValueError):
            resolve_vendor_targets(custom_urls=["not-a-url"])

    def test_build_summary_endpoints(self) -> None:
        self.assertEqual(
            build_summary_endpoints("https://status.openai.com/"),
            [
                "https://status.openai.com/api/v2/summary.json",
                "https://status.openai.com/summary.json",
            ],
        )

    def test_parse_atlassian_and_instatus(self) -> None:
        atl = parse_status_summary(
            SAMPLE_ATLASSIAN_JSON,
            vendor="openai",
            base_url="https://status.openai.com",
            include_components=True,
        )
        self.assertFalse(atl["isHealthy"])
        self.assertEqual(atl["activeIncidentCount"], 1)
        self.assertEqual(atl["degradedComponentCount"], 1)
        self.assertEqual(len(atl["components"]), 2)

        inst = parse_status_summary(
            SAMPLE_INSTATUS_JSON,
            vendor="status.acme.dev",
            base_url="https://status.acme.dev",
        )
        self.assertTrue(inst["isHealthy"])
        self.assertEqual(inst["providerFormat"], "instatus")
        self.assertEqual(inst["indicator"], "none")

        html_fb = parse_html_status_fallback(
            "<html><body><h1>Stripe Status</h1><p>All systems operational</p></body></html>",
            vendor="stripe",
            base_url="https://status.stripe.com",
        )
        self.assertIsNotNone(html_fb)
        assert html_fb is not None
        self.assertTrue(html_fb["isHealthy"])
        self.assertEqual(html_fb["providerFormat"], "html_fallback")

    def test_mcp_router(self) -> None:
        async def _fake_check(vendors, custom_urls, only_degraded, include_components):
            return [{"vendor": v, "isHealthy": True} for v in vendors]

        async def _run() -> None:
            init_resp = await handle_mcp_request(
                {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                check_status_fn=_fake_check,
            )
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "vendor-statuspage-mcp")

            tools_resp = await handle_mcp_request(
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                check_status_fn=_fake_check,
            )
            tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
            self.assertIn("check_vendor_status", tool_names)

            call_resp = await handle_mcp_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "check_vendor_status",
                        "arguments": {"vendors": ["openai", "anthropic"]},
                    },
                },
                check_status_fn=_fake_check,
            )
            parsed = json.loads(call_resp["result"]["content"][0]["text"])
            self.assertEqual(len(parsed), 2)
            self.assertEqual(parsed[0]["vendor"], "openai")

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
