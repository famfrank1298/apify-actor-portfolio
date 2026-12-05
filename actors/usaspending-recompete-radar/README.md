# USASpending Federal Contract Recompete & Expiring Awards Radar

Spot upcoming U.S. federal contract recompetes **before** the new RFP drops. Queries the official, unauthenticated **USAspending.gov v2 API** and isolates active contracts whose period of performance (`End Date`) expires within your chosen window—complete with incumbent vendor, dollar value, agency, NAICS/PSC codes, and urgency buckets (`0-90d`, `91-180d`, `181-365d`).

## Sample Output

```json
{
  "awardId": "47QTCA21D004X",
  "incumbentVendor": "ACME FEDERAL SYSTEMS LLC",
  "awardAmount": 4250000.0,
  "awardingAgency": "Department of Veterans Affairs",
  "awardingSubAgency": "Technology Acquisition Center",
  "naicsCode": "541512",
  "pscCode": "D307",
  "startDate": "2022-05-01",
  "endDate": "2027-04-30",
  "daysUntilExpiration": 146,
  "recompeteWindow": "91-180d",
  "description": "ENTERPRISE CLOUD MODERNIZATION SUPPORT",
  "awardUrl": "https://www.usaspending.gov/award/CONT_AWD_47QTCA21D004X"
}
```

## Pay-Per-Event Pricing
You pay per matching expiring contract record (`recompete-record`) returned, with compute bundled in—no USAspending API key required.
