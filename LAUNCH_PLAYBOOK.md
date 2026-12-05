# Apify Starter Portfolio Launch Playbook

This guide takes your 3 self-contained Actors from local code to live, monetized **Pay-Per-Event (PPE)** listings on the Apify Store—without requiring live sales calls or a heavy dev setup.

---

## 1. Two Ways to Deploy to Apify Cloud

### Option A: Zero-CLI Deployment via GitHub (Easiest)
1. Push `/Users/frankmensah/.gemini/antigravity/scratch/apify-actor-portfolio` to a private or public GitHub repository.
2. Sign in to [Apify Console](https://console.apify.com) (check whether you qualify for Apify's Creator Plan perk for prepaid test credits).
3. For each Actor, go to **Actors → Create new → Source → Git repository**:
   - **Actor 1:** Repository directory = `actors/neogov-governmentjobs-scraper`
   - **Actor 2:** Repository directory = `actors/usaspending-recompete-radar`
   - **Actor 3:** Repository directory = `actors/vendor-statuspage-mcp`
4. Click **Build** — Apify automatically reads `.actor/actor.json` and builds the `Dockerfile`.

### Option B: Deploy via Apify CLI
If you install Node.js and the Apify CLI (`npm install -g apify-cli && apify login`):
```bash
cd actors/neogov-governmentjobs-scraper && apify push
cd ../usaspending-recompete-radar && apify push
cd ../vendor-statuspage-mcp && apify push
```

---

## 2. Exact Pay-Per-Event (PPE) Configuration in Apify Console

In each Actor's **Publication / Monetization** tab on Apify Console, select **Pay per event** and register the **exact event name** used in the Python code:

| Actor | Event Name in Code | Primary Event | Suggested Base Price (USD) | Suggested Bronze / Silver / Gold Tier Discounts |
|---|---|---|---|---|
| `neogov-governmentjobs-scraper` | `job-extracted` | Yes | **\$0.004** / job (\$4 per 1,000 jobs) | \$0.0035 / \$0.0030 / \$0.0025 |
| `usaspending-recompete-radar` | `recompete-record` | Yes | **\$0.005** / contract (\$5 per 1,000 records) | \$0.0045 / \$0.0038 / \$0.0030 |
| `vendor-statuspage-mcp` | `vendor-status-checked` | Yes | **\$0.003** / vendor check (\$3 per 1,000 checks) | \$0.0025 / \$0.0020 / \$0.0015 |

> **Important Actor Quality Score rule:** Bundle platform compute/proxy costs into your event price rather than billing platform usage separately. All 3 Actors here use lightweight HTTP JSON/HTML requests (no headless Chromium, no residential proxies), keeping your underlying platform cost tiny and preserving your **80% creator payout** margin.

---

## 3. Actor #3 Standby / MCP Setup (`vendor-statuspage-mcp`)

1. In Apify Console → `vendor-statuspage-mcp` → **Settings**, verify **Standby mode** is enabled (`.actor/actor.json` already sets `"usesStandbyMode": true`).
2. Once built, Apify assigns a Standby URL (`https://<actor-id>.apify.actor`).
3. Users and AI agents can invoke:
   - `GET /` → readiness healthcheck
   - `POST /status` → JSON status check (`{"vendors": ["openai", "anthropic", "stripe"]}`)
   - `POST /mcp` → JSON-RPC 2.0 MCP server (`initialize`, `tools/list`, `tools/call`)
   - Or connect via Apify's hosted MCP gateway: `https://mcp.apify.com/?tools=fetch-actor-details,<your-username>/vendor-statuspage-mcp`

---

## 4. First-Run Verification Checklist (Before Publishing Publicly)

Run each Actor once in Apify Console with **zero changes to the default inputs** ("Run with defaults" must succeed cleanly for Actor Quality Score):
1. **`neogov-governmentjobs-scraper`:** Confirm `kingcounty` returns up to 25 jobs with populated `title`, `salaryDisplay`, `location`, `validThrough`, and `url`. (If a specific agency portal ever changes HTML pagination selectors, inspect its live HTML and let Antigravity adjust `src/parser.py`.)
2. **`usaspending-recompete-radar`:** Confirm default NAICS `541512` returns expiring contracts with `daysUntilExpiration` between `30` and `365` and valid `awardUrl` links.
3. **`vendor-statuspage-mcp`:** Confirm batch mode returns clean status objects for `openai`, `anthropic`, `stripe`, `github`, `cloudflare`, and `vercel`, and test Standby `GET /` + `POST /mcp`.

---

## 5. Weekly Maintenance Routine (Fits Your 3–7 Hrs/Week)
- **Check Apify Store "Issues" tab** twice a week—prompt replies directly boost Actor Quality Score and "Rising Star" eligibility.
- **Watch conversion funnel metrics:** If an Actor gets runs but few paid conversions, tighten the README sample JSON and lower friction on default inputs.
- **Expand the winners:** Once one Actor shows repeat B2B runs (e.g., GovCon BD teams running `usaspending-recompete-radar` weekly), build sister Actors in that winning vertical (e.g., specific state procurement portals or IDV task-order trackers).
