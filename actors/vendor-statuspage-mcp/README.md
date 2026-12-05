# SaaS & AI Vendor Statuspage Monitor (Batch + MCP Standby)

Monitor live operational health, degraded sub-components, and active incidents across **OpenAI, Anthropic, Stripe, GitHub, Cloudflare, Vercel, Apify, Supabase, Linear, Notion, Datadog, Twilio**, or any custom Atlassian Statuspage / Instatus URL.

Runs seamlessly in **two modes**:
1. **Scheduled Batch Mode:** Poll vendor status every 15 minutes and trigger webhooks/Slack/n8n alerts only when `onlyDegradedOrActive` is `true`.
2. **Standby MCP Server Mode (`POST /mcp` & `POST /status`):** Keep an always-ready HTTP/MCP endpoint for AI agents and automated triage bots.

## Supported Preset Vendors
`openai`, `anthropic`, `stripe`, `github`, `cloudflare`, `vercel`, `apify`, `supabase`, `linear`, `notion`, `datadog`, `twilio` (plus any `customStatusUrls`).

## Sample Output

```json
{
  "vendor": "openai",
  "providerFormat": "atlassian_statuspage",
  "pageName": "OpenAI",
  "statusPageUrl": "https://status.openai.com",
  "indicator": "minor",
  "statusDescription": "Partial System Outage",
  "isHealthy": false,
  "activeIncidentCount": 1,
  "degradedComponentCount": 1,
  "activeIncidents": [
    {
      "id": "inc123",
      "name": "Elevated API error rates",
      "status": "investigating",
      "impact": "minor",
      "shortlink": "https://stspg.io/abc123",
      "updatedAt": "2026-12-05T18:00:00Z"
    }
  ],
  "degradedComponents": [
    { "name": "Chat Completions", "status": "partial_outage", "updatedAt": "2026-12-05T18:00:00Z" }
  ]
}
```

## Pay-Per-Event Pricing
Charged per vendor status check (`vendor-status-checked`) in both batch and Standby MCP requests.
