"""Read XRP Ledger AMM pools and compute liquidity-provider numbers.

No Apify dependency, so it can be tested on its own:
    XRPL_RPC_URL=https://... python3 -m src.xrpl_amm
"""
import json
import math
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

SEC_PER_LEDGER = 3.9  # average close time, used to step back one day at a time
XRP = {"currency": "XRP"}

# Pools whose token issuer was identified on XRPScan (name and domain), checked 2026-11-12.
PRESETS = {
    "XRP/RLUSD": {"currency": "524C555344000000000000000000000000000000", "issuer": "rMxCKbEDwqr76QuheSUMdEGf4B9xJ8m5De"},
    "XRP/USDC": {"currency": "5553444300000000000000000000000000000000", "issuer": "rGm7WCVp9gb4jZHWTEtGUr4dd74z2XuWhE"},
    "XRP/BTC (Bitstamp)": {"currency": "BTC", "issuer": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B"},
    "XRP/WETH (Axelar)": {"currency": "5745544800000000000000000000000000000000", "issuer": "rfmS3zqrQrka8wVyhXifEeyTwe8AMz2Yhw"},
    "XRP/EVR": {"currency": "EVR", "issuer": "ra9g3LAJm9xJu8Awe7oWzR6VXFB1mpFtSe"},
    "XRP/SOLO": {"currency": "534F4C4F00000000000000000000000000000000", "issuer": "rsoLo2S1kiGeCcn6hCUXVrCpGMWLrRrLZz"},
}


class ServerRefused(RuntimeError):
    """The server rejected the request; asking again will not help."""


class XrplClient:
    def __init__(self, url):
        self.url = url

    def call(self, method, params):
        """Returns the result, or None when the object does not exist at that ledger."""
        last = ""
        for attempt in range(6):
            req = urllib.request.Request(self.url, json.dumps({"method": method, "params": [params]}).encode(),
                                         {"Content-Type": "application/json", "User-Agent": "xrpl-amm-pool-data/0.1"})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=30))["result"]
            except urllib.error.HTTPError as e:
                body = " ".join(e.read(300).decode("utf-8", "replace").split())[:150]
                last = f"HTTP {e.code} {body}".strip()
                if 400 <= e.code < 500 and e.code not in (408, 429):
                    raise ServerRefused(f"XRPL server refused {method}: {last}") from None
                time.sleep(2 + 3 * attempt)
                continue
            except Exception as e:  # network hiccup
                last = type(e).__name__  # the URL can hold an API key, so never echo the full error
                time.sleep(2 + 3 * attempt)
                continue
            err = r.get("error")
            if err in ("actNotFound", "entryNotFound", "lgrNotFound"):
                return None
            if err in ("tooBusy", "slowDown"):
                time.sleep(5 + 5 * attempt)
                continue
            if err:
                raise ValueError(f"{method}: {err} {r.get('error_message', '')}".strip())
            return r
        raise RuntimeError(f"XRPL server did not answer: {last}")


def currency_label(asset):
    """Human-readable currency code (hex codes like RLUSD are decoded)."""
    c = asset["currency"]
    if len(c) == 40:
        try:
            return bytes.fromhex(c).rstrip(b"\x00").decode("ascii")
        except (ValueError, UnicodeDecodeError):
            return c
    return c


def amount_value(a):
    return int(a) / 1e6 if isinstance(a, str) else float(a["value"])


def snapshot(client, asset, asset2, ledger_index="validated"):
    r = client.call("amm_info", {"asset": asset, "asset2": asset2, "ledger_index": ledger_index})
    if r is None:
        return None
    a = r["amm"]
    x, y, lp = amount_value(a["amount"]), amount_value(a["amount2"]), float(a["lp_token"]["value"])
    if x <= 0 or y <= 0 or lp <= 0:
        return None
    return {"ledger_index": r.get("ledger_index"), "amount1": x, "amount2": y, "lp_tokens": lp,
            "price": y / x, "k_per_lp": math.sqrt(x * y) / lp, "trading_fee_pct": a["trading_fee"] / 1000,
            "amm_account": a["account"], "vote_slots": len(a.get("vote_slots", []))}


def ann_vol(prices):
    lr = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]
    if len(lr) < 2:
        return None
    m = sum(lr) / len(lr)
    return math.sqrt(sum((v - m) ** 2 for v in lr) / (len(lr) - 1)) * math.sqrt(365)


def fee_apr(hist, days):
    """Fee growth of sqrt(x*y) per LP token over `days`, annualized. hist is oldest first."""
    if len(hist) <= days:
        return None
    k0, k1 = hist[-1 - days]["k_per_lp"], hist[-1]["k_per_lp"]
    return (k1 / k0) ** (365 / days) - 1


def analyze_pool(client, name, asset, asset2, history_days=30, on_day=None):
    """Current snapshot plus daily history and LP metrics. on_day(row) is called for each history row."""
    now = snapshot(client, asset, asset2)
    if now is None:
        return {"pool": name, "found": False}
    head = now["ledger_index"]
    step = round(86400 / SEC_PER_LEDGER)
    today = datetime.now(timezone.utc).date()
    hist = []
    for d in range(history_days, 0, -1):
        try:
            s = snapshot(client, asset, asset2, head - d * step)
        except (ValueError, ServerRefused):  # ledger older than this server keeps
            s = None
        if s is None:
            continue
        s["approx_date_utc"] = (today - timedelta(days=d)).isoformat()
        hist.append(s)
        if on_day:
            on_day(name, s)
    now["approx_date_utc"] = today.isoformat()
    hist.append(now)
    vol = ann_vol([h["price"] for h in hist]) if len(hist) >= 8 else None
    apr7, apr30 = fee_apr(hist, 7), fee_apr(hist, 30)
    il = vol ** 2 / 8 if vol is not None else None
    return {
        "pool": name, "found": True,
        "asset1": currency_label(asset), "asset1_issuer": asset.get("issuer"),
        "asset2": currency_label(asset2), "asset2_issuer": asset2.get("issuer"),
        "amm_account": now["amm_account"], "ledger_index": head,
        "reserve1": now["amount1"], "reserve2": now["amount2"], "price_asset2_per_asset1": now["price"],
        "lp_tokens": now["lp_tokens"], "trading_fee_pct": now["trading_fee_pct"],
        "history_days_found": len(hist) - 1,
        "fee_apr_7d": apr7, "fee_apr_30d": apr30,
        "price_volatility_annual": vol,
        "expected_impermanent_loss_annual": il,
        "fees_minus_expected_il_30d": (apr30 - il) if (apr30 is not None and il is not None) else None,
        "method": "fee APR = growth of sqrt(reserve1*reserve2) per LP token; expected IL = volatility^2/8 "
                  "(continuous-rebalancing approximation). Educational data, not investment advice.",
        "read_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    c = XrplClient(os.environ["XRPL_RPC_URL"])
    out = analyze_pool(c, "XRP/RLUSD", XRP, PRESETS["XRP/RLUSD"], history_days=8)
    print(json.dumps(out, indent=2))
