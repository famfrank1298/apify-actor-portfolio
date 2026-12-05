# NEOGOV / GovernmentJobs Public Agency Jobs Scraper

Extract open municipal, county, state, and public-agency jobs—including verified salary ranges, locations, employment types, posting/closing dates, and clean descriptions—from any **NEOGOV / GovernmentJobs.com** career portal without proxies or login credentials.

## Why Use This Actor?
- **No Proxies or Headless Browser Overhead:** Parses public agency search pages and embedded `schema.org/JobPosting` JSON-LD directly via lightweight HTTP requests.
- **Clean Structured Output:** Automatically normalizes `minSalary`, `maxSalary`, `salaryUnit`, `city`, `state`, `postalCode`, `datePosted`, `validThrough`, and plain-text job descriptions.
- **Zero-Config Defaults:** Click **Start** out of the box to pull live postings from `kingcounty`, or pass any list of agency slugs or URLs.

## Sample Output

```json
{
  "jobId": "4781234",
  "agencySlug": "kingcounty",
  "agencyName": "King County",
  "title": "Senior Data Engineer",
  "employmentType": "FULL_TIME",
  "datePosted": "2026-11-18",
  "validThrough": "2026-12-18",
  "url": "https://www.governmentjobs.com/careers/kingcounty/jobs/4781234/senior-data-engineer",
  "location": "Seattle, WA, 98104",
  "city": "Seattle",
  "state": "WA",
  "postalCode": "98104",
  "country": "US",
  "minSalary": 115000.0,
  "maxSalary": 145000.0,
  "salaryCurrency": "USD",
  "salaryUnit": "YEAR",
  "salaryDisplay": "$115,000 - $145,000 / year",
  "summary": "Lead civic data pipelines across county departments..."
}
```

## Input Parameters
- **`agencies`** *(required)*: Array of agency slugs (e.g. `["kingcounty", "austintexas"]`) or full career portal URLs.
- **`keyword`**: Optional keyword filter (e.g., `"engineer"`, `"finance"`).
- **`jobType`**: Optional filter such as `"Full-Time"` or `"Part-Time"`.
- **`sort`**: `"postingDate"` or `"jobTitle"`.
- **`maxJobsPerAgency`**: Limit jobs extracted per agency (`1`–`1000`, default `25`).
- **`includeFullDescription`**: Include full plain-text description alongside `summary`.

## Pay-Per-Event Pricing
You are charged per successfully extracted job record (`job-extracted`), with platform compute bundled in—making costs predictable for both batch runs and AI agent workflows.
