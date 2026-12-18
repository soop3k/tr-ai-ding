## 1. Preparation (after scope approval)
- [ ] 1.1 Verify MVP-3 A–D merged and accepted; reconcile real signal, data, settings, API and chart contracts; avoid parallel planning.
- [ ] 1.2 Validate proposed catalog/schema and native OpenSpec; identify optional detectors and map existing detector/event aliases, do not implement optional detectors without approval.

## 2. Catalog and core evaluator
- [ ] 2.1 Implement immutable catalog/config version loader, JSON and semantic validation, safe activation, sparse matrix generation and regeneration tests.
- [ ] 2.2 Implement runtime occurrence and evidence graph contracts, direction/state/interval matching, all enabled predicate adapters using actual geometry and linked event IDs; fail closed on missing values.
- [ ] 2.3 Implement bounded indexing and incremental nonrecursive evaluation, exact as-of/revision semantics.
- [ ] 2.4 Implement score, dedup/cluster, group caps, raw and effective breakdown, lifecycle display-only, exact target veto and null/partial states.
- [ ] 2.5 Fixture every enabled rule/predicate positive, negative, boundary plus no-lookahead prefixes, missing/revised data, TF conflicts, exact invalidation; deterministic JSON and matrix tests.

## 3. Persistence and contracts
- [ ] 3.1 Reuse existing tables/entities/snapshots and add only necessary migration; idempotency, versioning, retention and old snapshot immutability.
- [ ] 3.2 Extend existing authenticated REST/OpenAPI and profile settings; validate bounds, stale edits, bad values, pagination, unavailable/freshness; regenerate clients per existing conventions.
- [ ] 3.3 Integrate common evaluation for scanner, scheduler/terminal; no LLM, extra services or default scanner score change; integration tests and actual evidence.

## 4. Terminal and visualization
- [ ] 4.1 Main chart target geometry + state + score label; confirmation chart source geometry on actual timeframe; linked anchor highlights with timestamps, source/target distinction.
- [ ] 4.2 Directed occurrence graph with signed effective weights and relation types; selection synchronizes both charts; accessible list and filters; historical as-of, same TF, graph bounds and missing data.
- [ ] 4.3 Score explanation panel with independent detector quality, raw/effective components, exclusions, cap allocation, positive/negative subtotals, index/null and veto.
- [ ] 4.4 Scanner confluence column/deep link; no implicit changes to existing rank.
- [ ] 4.5 Frontend unit and actual REST-backed Playwright for graph -> chart selection, scoring, missing/unavailable, conflicts, historical and invalidation; screenshot desktop/mobile, inspect rendering.

## 5. Acceptance
- [ ] 5.1 Run affected and required integration/regression using existing guarded tasks, strict OpenSpec check and proportional independent review; reuse valid evidence.
- [ ] 5.2 Measure actual VPS load, latency, memory, bounded graph/queries; retain evidence, report limitations without inventing results.
- [ ] 5.3 Present working increment for explicit final acceptance. After accepted, native sync/archive, commit, push same branch, create/reuse one non-draft PR to main; no merge.
