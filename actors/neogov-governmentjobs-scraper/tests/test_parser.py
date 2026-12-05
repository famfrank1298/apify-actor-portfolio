"""Unit tests for NEOGOV / GovernmentJobs parser and URL builders."""

from __future__ import annotations

import unittest

from src.parser import (
    build_search_url,
    extract_job_links_and_next_page,
    normalize_agency_slug,
    parse_job_detail,
)

SAMPLE_LISTING_HTML = """
<html>
  <body>
    <div class="job-list">
      <div class="item-details">
        <h3><a href="/careers/kingcounty/jobs/4781234/senior-data-engineer?pagetype=jobOpportunitiesJobs">Senior Data Engineer</a></h3>
      </div>
      <div class="item-details">
        <h3><a href="https://www.governmentjobs.com/careers/kingcounty/jobs/4789999/budget-analyst">Budget Analyst</a></h3>
      </div>
      <div class="item-details">
        <h3><a href="/careers/othercity/jobs/1111111/ignore-me">Ignore Other Agency</a></h3>
      </div>
    </div>
    <ul class="pagination">
      <li><a href="/careers/kingcounty?page=2">2</a></li>
    </ul>
  </body>
</html>
"""

SAMPLE_DETAIL_HTML = """
<html>
  <head>
    <script type="application/ld+json">
    {
      "@context": "http://schema.org/",
      "@type": "JobPosting",
      "title": "Senior Data Engineer",
      "description": "<p>Build civic data pipelines.</p><ul><li>Python &amp; SQL</li><li>Cloud ETL</li></ul>",
      "datePosted": "2026-11-18",
      "validThrough": "2026-12-18",
      "employmentType": "FULL_TIME",
      "hiringOrganization": {
        "@type": "Organization",
        "name": "King County"
      },
      "jobLocation": {
        "@type": "Place",
        "address": {
          "@type": "PostalAddress",
          "addressLocality": "Seattle",
          "addressRegion": "WA",
          "postalCode": "98104",
          "addressCountry": "US"
        }
      },
      "baseSalary": {
        "@type": "MonetaryAmount",
        "currency": "USD",
        "value": {
          "@type": "QuantitativeValue",
          "minValue": 115000,
          "maxValue": 145000,
          "unitText": "YEAR"
        }
      }
    }
    </script>
  </head>
  <body><h1>Senior Data Engineer</h1></body>
</html>
"""


class TestNeogovParser(unittest.TestCase):
    def test_normalize_agency_slug(self) -> None:
        self.assertEqual(normalize_agency_slug("kingcounty"), "kingcounty")
        self.assertEqual(
            normalize_agency_slug("https://www.governmentjobs.com/careers/kingcounty?keyword=data"),
            "kingcounty",
        )
        self.assertEqual(normalize_agency_slug("/careers/austintexas/"), "austintexas")
        with self.assertRaises(ValueError):
            normalize_agency_slug("")

    def test_build_search_url(self) -> None:
        url = build_search_url("kingcounty", keyword="engineer", sort="postingDate", page=2)
        self.assertIn("https://www.governmentjobs.com/careers/kingcounty?", url)
        self.assertIn("keyword=engineer", url)
        self.assertIn("page=2", url)

    def test_extract_job_links_and_next_page(self) -> None:
        jobs, has_next = extract_job_links_and_next_page(SAMPLE_LISTING_HTML, "kingcounty", current_page=1)
        self.assertTrue(has_next)
        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0]["jobId"], "4781234")
        self.assertEqual(
            jobs[0]["url"],
            "https://www.governmentjobs.com/careers/kingcounty/jobs/4781234/senior-data-engineer",
        )
        self.assertEqual(jobs[1]["jobId"], "4789999")

    def test_parse_job_detail_jsonld(self) -> None:
        record = parse_job_detail(
            SAMPLE_DETAIL_HTML,
            agency_slug="kingcounty",
            job_id="4781234",
            url="https://www.governmentjobs.com/careers/kingcounty/jobs/4781234/senior-data-engineer",
            include_full_description=True,
        )
        self.assertEqual(record["title"], "Senior Data Engineer")
        self.assertEqual(record["agencyName"], "King County")
        self.assertEqual(record["location"], "Seattle, WA, 98104")
        self.assertEqual(record["minSalary"], 115000.0)
        self.assertEqual(record["maxSalary"], 145000.0)
        self.assertEqual(record["salaryDisplay"], "$115,000 - $145,000 / year")
        self.assertIn("Python & SQL", record["description"])

    def test_generic_h1_uses_fallback_or_slug(self) -> None:
        generic_html = "<html><body><h1>Job Opportunities</h1></body></html>"
        record = parse_job_detail(
            generic_html,
            agency_slug="kingcounty",
            job_id="4855260",
            url="https://www.governmentjobs.com/careers/kingcounty/jobs/4855260/entry-level-deputy-sheriff",
            fallback_title="",
        )
        self.assertEqual(record["title"], "Entry Level Deputy Sheriff")


if __name__ == "__main__":
    unittest.main()
