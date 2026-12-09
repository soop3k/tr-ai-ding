# MVP-1 provider capability matrix

Status: design evidence for `mvp-1-provider-architecture`; capabilities must be verified per instrument, feed and account before a route is marked usable. A provider API being documented does not imply entitlement for every symbol or plan.

| Capability | Alpaca Basic / IEX | Alpaca SIP entitlement | Twelve Data | Twelve Data Basic/optional |
|---|---|---|---|---|
| US stock/ETF historical bars | Primary candidate; documented stock bars, historical coverage from 2016, IEX-labelled | Same API with consolidated-feed entitlement where permitted | Complementary only; availability and terms vary | Optional; symbol/exchange/plan verification required |
| 5m / 15m / 1h / 1D bars | Supported request intervals; feed and recent-data restrictions must be checked | Supported subject to entitlement and limits | Best-effort only; no stable public API guarantee | Supported intervals vary by symbol/plan; verify coverage |
| Latest quotes/snapshots | Quotes and stock snapshots; IEX is not NBBO/consolidated | Consolidated coverage when entitled | Delayed/real-time behavior varies by exchange | Quote capability and weight are plan-dependent |
| Multi-symbol REST | Supported through symbol lists and SDK requests; response limits still apply | Same | No guaranteed batch contract for automated use | Batch and multi-symbol support documented; endpoint weight scales |
| Pagination | `next_page_token` / `page_token` | Same | Adapter-specific/unreliable | Endpoint pagination/limits must be verified |
| Market calendar | Trading calendar endpoint with sessions/early closes | Same | Not a canonical application calendar | Calendar capability must be verified |
| Fundamentals | Not the MVP-1 primary path; evaluate separately | Same | Complementary/reference only | Optional complementary path |
| News | Evaluate Alpaca News API in a future scoped change | Same, plan/entitlement check | Not a guaranteed API | Optional complementary path |
| WebSocket | Future optional optimization; not MVP-1 dependency | Future optional optimization | Out of scope | Basic is not the streaming baseline |
| Cost/limit posture | Free Basic; historical API rate reported as 200 requests/min; IEX stock feed | Paid entitlement may be required for current consolidated data | No application-paid subscription assumed; automation/redistribution restrictions | Basic: 8 API credits/min and 800/day; paid plan not required for optional use |

## Routing consequences

- The default zero-cost US development route is Alpaca Basic/IEX, with `feed=iex` persisted and displayed. It must not be labelled SIP, consolidated, or real-time NBBO.
- SIP is not selected unless credentials and entitlement are explicitly configured and the capability test succeeds.
- Twelve Data is disabled unless configured and is never required to start the application.
- A route is usable only after the provider symbol, exchange/MIC, currency, timezone, interval, adjustment policy and freshness policy have been verified together.

## Capacity and cost planning

- Alpaca Basic's request limit is request-based; multi-symbol calls and snapshots should be preferred for monitoring. Pagination consumes requests and must be budgeted.
- Twelve Data Basic's daily and per-minute credit limits make it suitable for bounded/manual or low-frequency optional acquisition, not an unbounded market-wide cycle. A `time_series` request may cost by symbol/endpoint weight; inspect response usage headers and do not call usage endpoints on every cycle.
- Twelve Data quota and endpoint weights are not treated as unlimited capacity.
- For 100 and the approved MVP-1 target of 1,000 instruments, use grouped REST requests, coverage-first incremental windows, shared request deduplication and durable checkpoints. Do not promise completion within one provider quota window without measurement. 5,000 and 10,000 instruments remain future capacity studies.

## Official evidence

- [Alpaca Market Data API and plans](https://docs.alpaca.markets/us/docs/about-market-data-api)
- [Alpaca historical stock data](https://docs.alpaca.markets/us/docs/historical-stock-data-1)
- [alpaca-py market-data clients](https://alpaca.markets/sdks/python/market_data.html)
- [Twelve Data API documentation](https://twelvedata.com/docs/)
- [Twelve Data credits](https://support.twelvedata.com/en/articles/5615854-credits)
- [Twelve Data historical limits](https://support.twelvedata.com/en/articles/5656039-getting-historical-prices)
