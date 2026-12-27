"""Apify Actor entry: XRPL AMM pool data for AI agents."""
from apify import Actor

from .xrpl_amm import DEFAULT_SERVER, PRESETS, XRP, XrplClient, analyze_pool

MAX_POOLS = 20


def parse_asset(text):
    """'XRP' or 'CURRENCY.rIssuer' (currency may be a 3-letter code or 40-char hex)."""
    text = text.strip()
    if text.upper() == "XRP":
        return XRP
    if "." not in text:
        raise ValueError(f"Use XRP or CURRENCY.rIssuer, got: {text}")
    cur, issuer = text.split(".", 1)
    if len(cur) > 3 and len(cur) != 40:
        cur = cur.encode("ascii").hex().upper().ljust(40, "0")
    return {"currency": cur, "issuer": issuer}


async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        days = max(0, min(int(inp.get("historyDays", 30)), 90))
        client = XrplClient(inp.get("serverUrl") or DEFAULT_SERVER)

        pools = [(name, XRP, PRESETS[name]) for name in inp.get("presetPools", []) if name in PRESETS]
        for p in inp.get("customPools", []):
            a, b = parse_asset(p.get("asset", "XRP")), parse_asset(p["asset2"])
            pools.append((p.get("name") or f"{p.get('asset', 'XRP')}/{p['asset2']}", a, b))
        if not pools:
            pools = [("XRP/RLUSD", XRP, PRESETS["XRP/RLUSD"])]
        if len(pools) > MAX_POOLS:
            Actor.log.warning(f"Only the first {MAX_POOLS} pools are read.")
            pools = pools[:MAX_POOLS]

        for name, a, b in pools:
            Actor.log.info(f"Reading {name} with {days} days of history")
            try:
                row = analyze_pool(client, name, a, b, history_days=days)
            except ValueError as e:  # bad asset or server error for this pool: report, do not charge
                await Actor.push_data({"pool": name, "found": False, "error": str(e)})
                continue
            if not row["found"]:
                await Actor.push_data(row)  # not found: no charge
                continue
            result = await Actor.push_data(row, charged_event_name="pool-result")
            if result.event_charge_limit_reached:
                Actor.log.info("Charge limit reached, stopping.")
                break
