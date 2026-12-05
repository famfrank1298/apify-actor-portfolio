"""Apify Actor entrypoint for NEOGOV / GovernmentJobs Public Agency Jobs Scraper."""

from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import urlparse

import httpx
from apify import Actor

from src.billing import charge_event
from src.parser import (
    build_search_url,
    extract_job_links_and_next_page,
    normalize_agency_slug,
    parse_job_detail,
)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


async def _fetch_text(client: httpx.AsyncClient, url: str, retries: int = 3) -> str:
    """Fetch a public HTML page with polite retries and exponential backoff."""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = await client.get(url, follow_redirects=True, timeout=30.0)
            resp.raise_for_status()
            return resp.text
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_exc}")


def _playwright_launch_kwargs(proxy_url: str | None) -> dict[str, Any]:
    """Build Chromium launch options with optional Apify Proxy credentials."""
    launch_kwargs: dict[str, Any] = {"headless": True}
    if proxy_url:
        parsed = urlparse(proxy_url)
        server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
        proxy_cfg: dict[str, str] = {"server": server}
        if parsed.username:
            proxy_cfg["username"] = parsed.username
        if parsed.password:
            proxy_cfg["password"] = parsed.password
        launch_kwargs["proxy"] = proxy_cfg
    return launch_kwargs


async def _render_page_playwright(
    context: Any,
    url: str,
    *,
    wait_selector: str | None = None,
) -> str:
    """Render a page using an existing Playwright browser context."""
    page = await context.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if wait_selector:
            try:
                await page.wait_for_selector(wait_selector, timeout=8000, state="attached")
            except Exception:
                await page.wait_for_timeout(1500)
        else:
            await page.wait_for_timeout(1500)
        return await page.content()
    finally:
        await page.close()


async def _scrape_agency(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    agency_raw: str,
    *,
    proxy_url: str | None,
    keyword: str,
    job_type: str,
    sort: str,
    max_jobs: int,
    include_full_description: bool,
) -> bool:
    """Scrape job listings and details for a single agency. Returns False if charge limit hit."""
    agency_slug = normalize_agency_slug(agency_raw)
    collected_links: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    page_num = 1

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(**_playwright_launch_kwargs(proxy_url))
        context = await browser.new_context(user_agent=DEFAULT_HEADERS["User-Agent"])
        try:
            while len(collected_links) < max_jobs:
                search_url = build_search_url(
                    agency_slug,
                    keyword=keyword,
                    job_type=job_type,
                    sort=sort,
                    page=page_num,
                )
                Actor.log.info(f"[{agency_slug}] Fetching search page {page_num}: {search_url}")
                listing_html = await _render_page_playwright(
                    context,
                    search_url,
                    wait_selector="a[href*='/jobs/']",
                )
                page_jobs, has_next = extract_job_links_and_next_page(
                    listing_html,
                    agency_slug,
                    current_page=page_num,
                )
                if not page_jobs:
                    sample_job_refs = re.findall(
                        r'[^"\'\s<>]*jobs/[^"\'\s<>]{1,60}',
                        listing_html,
                        re.IGNORECASE,
                    )[:8]
                    Actor.log.info(
                        f"[{agency_slug}] 0 jobs matched on page {page_num} "
                        f"(html_len={len(listing_html)}, job_refs={sample_job_refs!r})"
                    )
                    break

                for job in page_jobs:
                    if job["jobId"] not in seen_ids:
                        seen_ids.add(job["jobId"])
                        collected_links.append(job)
                        if len(collected_links) >= max_jobs:
                            break

                if not has_next or len(collected_links) >= max_jobs:
                    break
                page_num += 1
                await asyncio.sleep(0.5)

            Actor.log.info(
                f"[{agency_slug}] Found {len(collected_links)} job URLs. Fetching details..."
            )

            async def _fetch_and_parse(item: dict[str, str]) -> dict[str, Any] | None:
                async with semaphore:
                    try:
                        detail_html = await _render_page_playwright(
                            context,
                            item["url"],
                            wait_selector="script[type='application/ld+json']",
                        )
                        return parse_job_detail(
                            detail_html,
                            agency_slug=agency_slug,
                            job_id=item["jobId"],
                            url=item["url"],
                            fallback_title=item.get("previewTitle", ""),
                            include_full_description=include_full_description,
                        )
                    except Exception as exc:
                        Actor.log.warning(f"[{agency_slug}] Skipping job {item['jobId']}: {exc}")
                        return None

            parsed_records = await asyncio.gather(
                *[_fetch_and_parse(item) for item in collected_links]
            )
        finally:
            await context.close()
            await browser.close()

    for record in parsed_records:
        if record is None:
            continue
        await Actor.push_data(record)
        can_continue = await charge_event(Actor, "job-extracted", count=1)
        if not can_continue:
            Actor.log.info("Pay-per-event charge limit reached; stopping cleanly.")
            return False

    return True


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        agencies = actor_input.get("agencies") or ["kingcounty"]
        if isinstance(agencies, str):
            agencies = [agencies]

        keyword = str(actor_input.get("keyword") or "")
        job_type = str(actor_input.get("jobType") or "")
        sort = str(actor_input.get("sort") or "postingDate")
        max_jobs = int(actor_input.get("maxJobsPerAgency") or 25)
        include_full_description = bool(actor_input.get("includeFullDescription", True))

        proxy_url: str | None = None
        proxy_input = actor_input.get("proxyConfiguration")
        if proxy_input is None:
            proxy_input = {"useApifyProxy": True}
        try:
            proxy_config = await Actor.create_proxy_configuration(actor_proxy_input=proxy_input)
            if proxy_config:
                proxy_url = await proxy_config.new_url()
                Actor.log.info("Using Apify Proxy for GovernmentJobs requests.")
        except Exception as exc:
            Actor.log.warning(f"Proxy setup skipped; continuing direct: {exc}")

        semaphore = asyncio.Semaphore(4)
        async with httpx.AsyncClient(headers=DEFAULT_HEADERS, proxy=proxy_url) as client:
            for agency_raw in agencies:
                try:
                    should_continue = await _scrape_agency(
                        client,
                        semaphore,
                        str(agency_raw),
                        proxy_url=proxy_url,
                        keyword=keyword,
                        job_type=job_type,
                        sort=sort,
                        max_jobs=max_jobs,
                        include_full_description=include_full_description,
                    )
                    if not should_continue:
                        break
                except Exception as exc:
                    Actor.log.error(f"Error scraping agency '{agency_raw}': {exc}")


if __name__ == "__main__":
    asyncio.run(main())
