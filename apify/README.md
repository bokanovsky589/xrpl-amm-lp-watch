# Apify Actors (Project M-1)

Paid data tools for AI agents, published on the Apify Store with pay-per-event pricing.

| Actor | Folder | Status |
| --- | --- | --- |
| XRPL AMM Pool Data & LP Fee APR | `xrpl-amm-pool-data/` | Tested locally against the live ledger |
| Korea Company Filings & Financials in English | `korea-dart-filings/` | Built; live test needs an OpenDART key |

Run locally: `pip install apify`, put input in `storage/key_value_stores/default/INPUT.json`, then `ACTOR_TEST_PAY_PER_EVENT=true python -m src` inside the actor folder.
Deploy: `apify login` then `apify push` inside the actor folder (owner approval needed before publishing to the Store).
