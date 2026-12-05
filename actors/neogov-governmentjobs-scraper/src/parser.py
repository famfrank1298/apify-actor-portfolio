"""Pure-Python URL builders and HTML/JSON-LD parsers for NEOGOV / GovernmentJobs.com."""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode, urljoin, urlparse

BASE_ORIGIN = "https://www.governmentjobs.com"
_JOB_PATH_RE = re.compile(r"^/careers/([^/]+)/jobs/([a-zA-Z0-9_-]+)(?:/([^/?#]+))?", re.IGNORECASE)
_RAW_JOB_PATH_RE = re.compile(
    r'(?:https?://(?:www\.)?governmentjobs\.com)?(/careers/([^/\'"?#\s]+)/jobs/([a-zA-Z0-9_-]+)(?:/[^\'"?#\s<>]*)?)',
    re.IGNORECASE,
)
_JSONLD_SCRIPT_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")


class _LinkAndTitleParser(HTMLParser):
    """Collect anchor hrefs, texts, and page h1/title safely without third-party libs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.h1_texts: list[str] = []
        self._current_href: str | None = None
        self._anchor_buf: list[str] = []
        self._in_h1 = False
        self._h1_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        tag_l = tag.lower()
        if tag_l == "a" and "href" in attr_map and attr_map["href"]:
            self._current_href = attr_map["href"]
            self._anchor_buf = []
        elif tag_l == "h1":
            self._in_h1 = True
            self._h1_buf = []

    def handle_data(self, data: str) -> None:
        if self._current_href is not None:
            self._anchor_buf.append(data)
        if self._in_h1:
            self._h1_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "a" and self._current_href is not None:
            text = " ".join("".join(self._anchor_buf).split())
            self.links.append((self._current_href, text))
            self._current_href = None
            self._anchor_buf = []
        elif tag_l == "h1" and self._in_h1:
            text = " ".join("".join(self._h1_buf).split())
            if text:
                self.h1_texts.append(text)
            self._in_h1 = False
            self._h1_buf = []


def normalize_agency_slug(raw_agency: str) -> str:
    """Normalize an agency slug or full GovernmentJobs career URL into its slug."""
    cleaned = raw_agency.strip()
    if not cleaned:
        raise ValueError("Agency slug or URL cannot be empty.")

    if "://" in cleaned:
        parsed = urlparse(cleaned)
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0].lower() == "careers":
            return parts[1]
        raise ValueError(f"Could not extract '/careers/<agency>' slug from URL: {raw_agency}")

    cleaned = cleaned.strip("/")
    if cleaned.lower().startswith("careers/"):
        cleaned = cleaned.split("/", 1)[1]
    slug = cleaned.split("/")[0].strip()
    if not slug or not re.match(r"^[a-zA-Z0-9._-]+$", slug):
        raise ValueError(f"Invalid NEOGOV agency slug: {raw_agency}")
    return slug


def build_search_url(
    agency_slug: str,
    *,
    keyword: str = "",
    job_type: str = "",
    sort: str = "postingDate",
    page: int = 1,
) -> str:
    """Build a GovernmentJobs agency search URL with clean query parameters."""
    params: dict[str, str] = {}
    if keyword.strip():
        params["keyword"] = keyword.strip()
    if job_type.strip():
        params["jobType"] = job_type.strip()
    if sort.strip():
        params["sort"] = sort.strip()
    if page > 1:
        params["page"] = str(page)

    base = f"{BASE_ORIGIN}/careers/{agency_slug}"
    return f"{base}?{urlencode(params)}" if params else base


def extract_job_links_and_next_page(
    listing_html: str,
    agency_slug: str,
    current_page: int = 1,
) -> tuple[list[dict[str, str]], bool]:
    """Extract deduplicated job detail URLs and whether a next page exists."""
    parser = _LinkAndTitleParser()
    parser.feed(listing_html)

    seen_ids: set[str] = set()
    jobs: list[dict[str, str]] = []
    has_next_page = False
    target_next = f"page={current_page + 1}"

    for href, link_text in parser.links:
        full_url = urljoin(BASE_ORIGIN, href)
        parsed = urlparse(full_url)
        if parsed.netloc and "governmentjobs.com" not in parsed.netloc.lower():
            continue

        match = _JOB_PATH_RE.match(parsed.path)
        if match:
            matched_agency, job_id, _ = match.groups()
            if matched_agency.lower() == agency_slug.lower() and job_id not in seen_ids:
                seen_ids.add(job_id)
                canonical_url = f"{BASE_ORIGIN}{parsed.path}"
                jobs.append(
                    {
                        "jobId": job_id,
                        "url": canonical_url,
                        "previewTitle": link_text,
                    }
                )

        if target_next in parsed.query or link_text.lower() in {"next", "next >", "›", "»"}:
            if target_next in href or f"page={current_page + 1}" in parsed.query:
                has_next_page = True

    # Fallback 1: scan raw HTML/JSON/data-attributes for /careers/<agency>/jobs/<id> paths
    for full_path, matched_agency, job_id in _RAW_JOB_PATH_RE.findall(listing_html):
        if matched_agency.lower() == agency_slug.lower() and job_id not in seen_ids:
            seen_ids.add(job_id)
            jobs.append(
                {
                    "jobId": job_id,
                    "url": f"{BASE_ORIGIN}{full_path}",
                    "previewTitle": "",
                }
            )

    # Fallback 2: extract data-job-id attributes if links use JS handlers instead of direct hrefs
    for job_id in re.findall(r'data-job-id=["\'](\d+)["\']', listing_html, re.IGNORECASE):
        if job_id not in seen_ids:
            seen_ids.add(job_id)
            jobs.append(
                {
                    "jobId": job_id,
                    "url": f"{BASE_ORIGIN}/careers/{agency_slug}/jobs/{job_id}",
                    "previewTitle": "",
                }
            )

    return jobs, has_next_page


def html_to_plain_text(raw_html: str) -> str:
    """Convert HTML snippet to clean, readable plain text."""
    if not raw_html:
        return ""
    text = re.sub(r"</?(?:p|div|li|br|h[1-6]|tr)[^>]*>", "\n", raw_html, flags=re.IGNORECASE)
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    lines = [_WS_RE.sub(" ", line).strip() for line in text.splitlines()]
    joined = "\n".join(line for line in lines if line)
    return _MULTI_NL_RE.sub("\n\n", joined).strip()


def _find_job_posting_jsonld(detail_html: str) -> dict[str, Any] | None:
    """Locate the schema.org/JobPosting block in JSON-LD script tags."""
    for match in _JSONLD_SCRIPT_RE.finditer(detail_html):
        raw_json = html.unescape(match.group(1)).strip()
        if not raw_json:
            continue
        try:
            payload = json.loads(raw_json)
        except json.JSONDecodeError:
            continue

        candidates: list[Any]
        if isinstance(payload, list):
            candidates = payload
        elif isinstance(payload, dict) and isinstance(payload.get("@graph"), list):
            candidates = payload["@graph"]
        else:
            candidates = [payload]

        for node in candidates:
            if not isinstance(node, dict):
                continue
            node_type = node.get("@type")
            if node_type == "JobPosting" or (
                isinstance(node_type, list) and "JobPosting" in node_type
            ):
                return node
    return None


def _format_location(job_location: Any) -> dict[str, str]:
    """Normalize schema.org JobPosting jobLocation into flat address fields."""
    if isinstance(job_location, list) and job_location:
        job_location = job_location[0]
    if not isinstance(job_location, dict):
        return {"location": "", "city": "", "state": "", "postalCode": "", "country": ""}

    address = job_location.get("address")
    if isinstance(address, dict):
        city = str(address.get("addressLocality") or "").strip()
        state = str(address.get("addressRegion") or "").strip()
        postal = str(address.get("postalCode") or "").strip()
        country = str(address.get("addressCountry") or "").strip()
        parts = [p for p in (city, state, postal) if p]
        return {
            "location": ", ".join(parts),
            "city": city,
            "state": state,
            "postalCode": postal,
            "country": country,
        }
    if isinstance(address, str):
        return {"location": address.strip(), "city": "", "state": "", "postalCode": "", "country": ""}
    return {"location": "", "city": "", "state": "", "postalCode": "", "country": ""}


def _format_salary(base_salary: Any) -> dict[str, Any]:
    """Extract numeric min/max salary, unit, and human-readable display string."""
    empty = {
        "minSalary": None,
        "maxSalary": None,
        "salaryCurrency": "",
        "salaryUnit": "",
        "salaryDisplay": "",
    }
    if not isinstance(base_salary, dict):
        return empty

    currency = str(base_salary.get("currency") or "USD").strip()
    val = base_salary.get("value")
    if isinstance(val, dict):
        min_val = val.get("minValue", val.get("value"))
        max_val = val.get("maxValue", val.get("value"))
        unit = str(val.get("unitText") or "").strip()
    else:
        min_val = val
        max_val = val
        unit = ""

    def _to_float(raw: Any) -> float | None:
        if raw is None or raw == "":
            return None
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    min_f = _to_float(min_val)
    max_f = _to_float(max_val)

    def _fmt_num(num: float) -> str:
        return f"${num:,.0f}" if num.is_integer() else f"${num:,.2f}"

    display = ""
    if min_f is not None and max_f is not None:
        if min_f == max_f:
            display = _fmt_num(min_f)
        else:
            display = f"{_fmt_num(min_f)} - {_fmt_num(max_f)}"
        if unit:
            display = f"{display} / {unit.lower()}"
    elif min_f is not None:
        display = f"{_fmt_num(min_f)}" + (f" / {unit.lower()}" if unit else "")

    return {
        "minSalary": min_f,
        "maxSalary": max_f,
        "salaryCurrency": currency if (min_f is not None or max_f is not None) else "",
        "salaryUnit": unit,
        "salaryDisplay": display,
    }


_GENERIC_HEADINGS = {"job opportunities", "careers", "career opportunities", "home", "search jobs"}


def _title_from_url_slug(url: str) -> str:
    """Derive a clean readable title from a GovernmentJobs URL slug as a last resort."""
    path_parts = [p for p in urlparse(url).path.split("/") if p]
    if len(path_parts) >= 5 and path_parts[2].lower() == "jobs":
        slug = path_parts[4]
        return " ".join(word.capitalize() for word in slug.split("-") if word)
    return ""


def parse_job_detail(
    detail_html: str,
    *,
    agency_slug: str,
    job_id: str,
    url: str,
    fallback_title: str = "",
    include_full_description: bool = True,
) -> dict[str, Any]:
    """Parse a GovernmentJobs detail page into a normalized JSON record."""
    jsonld = _find_job_posting_jsonld(detail_html) or {}
    parser = _LinkAndTitleParser()
    parser.feed(detail_html)

    title = str(jsonld.get("title") or "").strip()
    if not title:
        specific_h1 = next(
            (h for h in parser.h1_texts if h.strip().lower() not in _GENERIC_HEADINGS),
            "",
        )
        title = specific_h1 or fallback_title.strip() or _title_from_url_slug(url)

    org = jsonld.get("hiringOrganization")
    agency_name = ""
    if isinstance(org, dict):
        agency_name = str(org.get("name") or "").strip()
    if not agency_name:
        agency_name = agency_slug

    emp_type = jsonld.get("employmentType")
    if isinstance(emp_type, list):
        emp_type_str = ", ".join(str(x).strip() for x in emp_type if x)
    else:
        emp_type_str = str(emp_type or "").strip()

    description_text = html_to_plain_text(str(jsonld.get("description") or ""))
    summary = description_text[:400].rstrip() + ("..." if len(description_text) > 400 else "")

    loc_info = _format_location(jsonld.get("jobLocation"))
    sal_info = _format_salary(jsonld.get("baseSalary"))

    record: dict[str, Any] = {
        "jobId": job_id,
        "agencySlug": agency_slug,
        "agencyName": agency_name,
        "title": title,
        "employmentType": emp_type_str,
        "datePosted": str(jsonld.get("datePosted") or "").strip(),
        "validThrough": str(jsonld.get("validThrough") or "").strip(),
        "url": url,
        **loc_info,
        **sal_info,
        "summary": summary,
    }
    if include_full_description:
        record["description"] = description_text
    return record
