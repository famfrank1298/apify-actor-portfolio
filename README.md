# Apify Actor Starter Portfolio (Pay-Per-Event + MCP-Ready)

A 3-Actor, 100% white-hat starter portfolio targeting verified low-competition niches on the Apify Store using public APIs, structured JSON-LD, and official open-data endpoints.

## Portfolio Overview

1. **`actors/neogov-governmentjobs-scraper`** — **NEOGOV / GovernmentJobs.com Public Agency Jobs Scraper**
   - **Why it wins:** Zero dedicated NEOGOV/GovernmentJobs actors in the Apify Store index. Extracts open roles, salary ranges, departments, locations, and closing dates from public municipal/county/state career portals (`governmentjobs.com/careers/<agency>`) using public HTML + `schema.org/JobPosting` JSON-LD.
   - **Pricing (PPE):** `job-extracted` (suggested \$0.004 / job, i.e., \$4 per 1,000 jobs).

2. **`actors/usaspending-recompete-radar`** — **USASpending Federal Contract Recompete & Expiring Awards Radar**
   - **Why it wins:** Built specifically around **contract expiration / recompete windows** (`End Date` within the next N days/months) using the official, unauthenticated `api.usaspending.gov` v2 API—surfacing incumbent vendors, obligated amounts, awarding agencies, NAICS/PSC codes, and days-until-expiration for GovCon BD teams.
   - **Pricing (PPE):** `contract-record` (suggested \$0.005 / record, i.e., \$5 per 1,000 expiring contracts).

3. **`actors/vendor-statuspage-mcp`** — **SaaS & AI Vendor Statuspage Monitor (Batch + Standby MCP Server)**
   - **Why it wins:** Zero dedicated Atlassian Statuspage / Instatus / BetterStack status aggregator actors in the Apify Store index. Queries live vendor status JSON endpoints (OpenAI, Anthropic, Stripe, GitHub, Cloudflare, Vercel, Apify, etc. or custom URLs) in both **scheduled batch mode** and **Standby HTTP / MCP JSON-RPC mode** (`POST /mcp`, `GET /status`).
   - **Pricing (PPE):** `vendor-status-checked` (suggested \$0.003 / vendor check in batch or per MCP tool call).

## Local Testing

Run all unit tests across all three Actors using Python 3.9+ (zero third-party dependencies needed for the core test suite):

```bash
python3 run_all_tests.py
```

## Deploying to Apify Cloud

Each Actor directory under `actors/` is **100% self-contained** so you can deploy either:
- **Via GitHub Monorepo (No CLI needed):** Push this repository to GitHub, create an Actor in Apify Console → *Source* → *Git repository*, and set the **Repository directory** to e.g. `actors/neogov-governmentjobs-scraper`.
- **Via Apify CLI:** `cd actors/<actor-name> && apify push`

See [LAUNCH_PLAYBOOK.md](LAUNCH_PLAYBOOK.md) for Pay-Per-Event console configuration, pricing tiers, Actor Quality Score checklist, and MCP Standby setup.
