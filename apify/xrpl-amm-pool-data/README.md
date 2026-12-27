# XRPL AMM Pool Data & LP Fee APR

Live numbers for XRP Ledger AMM pools, read straight from the ledger with `amm_info`. Built for AI agents and dashboards that need clean, explained JSON.

## What you get (one row per pool)

| Field | Meaning |
| --- | --- |
| `reserve1`, `reserve2`, `price_asset2_per_asset1` | Current pool reserves and price |
| `trading_fee_pct` | Fee the pool charges on each trade |
| `fee_apr_7d`, `fee_apr_30d` | Fees earned by liquidity providers, annualized, from the growth of sqrt(reserve1 x reserve2) per LP token |
| `price_volatility_annual` | Annualized volatility of the pool's own daily price |
| `expected_impermanent_loss_annual` | volatility^2 / 8, a standard approximation |
| `fees_minus_expected_il_30d` | 30-day fee APR minus expected impermanent loss |
| `ledger_index`, `amm_account` | So anyone can verify the numbers on the ledger |

## Input

- **Preset pools**: XRP/RLUSD, XRP/USDC, XRP/BTC (Bitstamp), XRP/WETH (Axelar), XRP/EVR, XRP/SOLO (issuers identified on XRPScan).
- **Custom pools**: any pair, written as `XRP` or `CURRENCY.rIssuer`.
- **History days**: 0 to 90 daily snapshots (30+ gives the 30-day APR). Days the server no longer keeps are skipped; `history_days_found` says how many were read.

## Pricing

Pay per event: you are charged once per pool that returns data. Pools that are not found or fail are free.

## Notes

- History dates are approximate (one day is stepped back as about 22,154 ledgers).
- Data is educational, not investment advice. Past fees do not predict future fees.
