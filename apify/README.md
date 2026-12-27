# Apify Actors (Project M-1)

Paid data tools for AI agents, published on the Apify Store with pay-per-event pricing.

| Actor | Folder | Status |
| --- | --- | --- |
| XRPL AMM Pool Data & LP Fee APR | `xrpl-amm-pool-data/` | Tested locally against the live ledger; first to be published |
| Korea Company Filings & Financials in English | `korea-dart-filings/` | On hold (owner, 2026-12-27): 13 similar Actors already exist with 1-6 users each. Tested live with a real key; company-name matching was changed afterwards and only checked offline |

The XRPL Actor needs `XRPL_RPC_URL`, a secret environment variable on the Actor, pointing to a server that allows commercial use (xrplcluster.com and Ripple's public servers do not).

In Apify Console, remove the default `apify-default-dataset-item` event: otherwise rows for failed or missing pools are charged too. Define the custom event `pool-result`.

Run locally: `pip install apify`, put input in `storage/key_value_stores/default/INPUT.json`, then `ACTOR_TEST_PAY_PER_EVENT=true python -m src` inside the actor folder.
Deploy: `apify login` then `apify push` inside the actor folder (owner approval needed before publishing to the Store).
