"""Apify Actor entry: XRPL AMM pool data for AI agents."""
import asyncio
import os

from apify import Actor

from .xrpl_amm import PRESETS, XRP, ServerRefused, XrplClient, analyze_pool

MAX_POOLS = 20
# The built-in server has a monthly quota shared by all users, so runs on it are smaller.
BUILTIN_MAX_POOLS = 5
BUILTIN_MAX_DAYS = 30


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
        # XRPL_RPC_URL is a secret set on the Actor. The free public servers are for non-commercial use only,
        # so there is no built-in fallback to one of them.
        server = inp.get("serverUrl") or os.environ.get("XRPL_RPC_URL")
        if not server:
            await Actor.fail(status_message="No XRPL server configured. Set serverUrl.")
            return
        max_pools = MAX_POOLS
        if not inp.get("serverUrl"):
            max_pools = BUILTIN_MAX_POOLS
            if days > BUILTIN_MAX_DAYS:
                Actor.log.warning(f"Built-in server: history is limited to {BUILTIN_MAX_DAYS} days. Set serverUrl for more.")
                days = BUILTIN_MAX_DAYS
        client = XrplClient(server)

        pools = [(name, XRP, PRESETS[name]) for name in inp.get("presetPools", []) if name in PRESETS]
        for p in inp.get("customPools", []):
            a, b = parse_asset(p.get("asset", "XRP")), parse_asset(p["asset2"])
            pools.append((p.get("name") or f"{p.get('asset', 'XRP')}/{p['asset2']}", a, b))
        if not pools:
            pools = [("XRP/RLUSD", XRP, PRESETS["XRP/RLUSD"])]
        if len(pools) > max_pools:
            Actor.log.warning(f"Only the first {max_pools} pools are read. Set serverUrl to read up to {MAX_POOLS}.")
            pools = pools[:max_pools]

        for name, a, b in pools:
            Actor.log.info(f"Reading {name} with {days} days of history")
            try:
                row = await asyncio.to_thread(analyze_pool, client, name, a, b, days)
            except ServerRefused as e:  # wrong address or key: every other pool would fail the same way
                await Actor.fail(status_message=str(e))
                return
            except (ValueError, RuntimeError) as e:  # bad asset or server error: report, no pool-result charge
                await Actor.push_data({"pool": name, "found": False, "error": str(e)})
                continue
            if not row["found"]:
                await Actor.push_data(row)  # not found: no pool-result charge
                continue
            result = await Actor.push_data(row, charged_event_name="pool-result")
            if result.event_charge_limit_reached:
                Actor.log.info("Charge limit reached, stopping.")
                break
