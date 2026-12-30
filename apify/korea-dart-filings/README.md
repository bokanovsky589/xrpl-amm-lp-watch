# Korea Company Filings & Financials in English (OpenDART)

Korean company data from the Financial Supervisory Service's official OpenDART API, returned as English JSON. Built for AI agents and analysts who cannot read Korean filings.

## What you get (one row per company)

- **Profile**: Korean and English names, stock code, market (KOSPI / KOSDAQ / KONEX), CEO, industry code, founding date, website.
- **Recent filings**: date, Korean title, English title for common filing types (annual / quarterly reports, insider ownership, 5% shareholding, dividends, buybacks, supply contracts, preliminary earnings...), and a link to the filing on DART.
- **Key financials**: revenue, operating income, profit before tax, net income, assets, liabilities, equity for the current and previous period, consolidated when available.

## Input

- **OpenDART API key** (required): free at https://opendart.fss.or.kr. The OpenDART terms do not allow sharing a key with third parties, so each user brings their own.
- **Companies**: 6-digit stock code (`005930`), 8-digit DART corp code, or a Korean or English name (`Samsung Electronics`, `현대자동차`).
- **Filings lookback**, **financial year**, **report** (annual, half-year, Q1, Q3).

## Pricing

Pay per event: charged once per company that returns data. Companies not found or failed calls are free.

## Notes

- Source: Financial Supervisory Service OpenDART. Filings are written by the filing companies; accuracy is not guaranteed by the FSS or by this tool.
- Filing titles without a known English translation keep `title_en: null` and their Korean title.
- Not investment advice.
