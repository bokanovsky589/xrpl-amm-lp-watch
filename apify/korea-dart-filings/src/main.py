"""Apify Actor entry: Korean company filings and financials in English (bring your own OpenDART key)."""
from datetime import date

from apify import Actor

from .dart import DartError, company_profile, find_company, key_financials, load_corp_codes, recent_filings

MAX_COMPANIES = 50


async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        key = (inp.get("openDartApiKey") or "").strip()
        if not key:
            await Actor.fail(status_message="openDartApiKey is required (free at opendart.fss.or.kr).")
            return
        queries = [q for q in inp.get("companies", []) if q.strip()][:MAX_COMPANIES]
        days = max(1, min(int(inp.get("filingsDays", 30)), 365))
        year = int(inp.get("financialYear") or date.today().year - 1)
        report = inp.get("financialReport", "annual")
        want_fin = inp.get("includeFinancials", True)

        try:
            corps = load_corp_codes(key)
        except DartError as e:
            await Actor.fail(status_message=f"OpenDART key check failed: {e}")
            return
        Actor.log.info(f"Loaded {len(corps)} company codes")

        for q in queries:
            c = find_company(corps, q)
            if c is None:
                await Actor.push_data({"query": q, "found": False})
                continue
            row = {"query": q, "found": True, "corp_code": c["corp_code"]}
            try:
                row["profile"] = company_profile(key, c["corp_code"])
                row["recent_filings"] = recent_filings(key, c["corp_code"], days)
                if want_fin:
                    row["financials"] = key_financials(key, c["corp_code"], year, report)
            except DartError as e:
                row["error"] = str(e)
                await Actor.push_data(row)  # failed: no charge
                if e.args[0].startswith("020"):
                    break
                continue
            row["source"] = "Financial Supervisory Service OpenDART (opendart.fss.or.kr). Not investment advice."
            result = await Actor.push_data(row, charged_event_name="company-result")
            if result.event_charge_limit_reached:
                break
