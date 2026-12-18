## 1. Preparation (after scope approval)
- [ ] 1.1 Verify MVP-3 A–D merged and accepted; reconcile real signal, data, settings, API and chart contracts; avoid parallel planning.
- [ ] 1.2 Validate proposed catalog/schema and native OpenSpec; identify optional detectors and map existing detector/event aliases, do not implement optional detectors without approval.

## 2. Catalog and core evaluator
- [ ] 2.1 Implement immutable catalog/config version loader, JSON and semantic validation, safe activation, sparse matrix generation and regeneration tests.
- [ ] 2.2 Implement runtime occurrence and evidence graph contracts, explicit occurrence direction, per-edge direction agreement independently of sign, direction/state/interval matching, all enabled predicate adapters using actual geometry and linked event IDs; fail closed on missing values.
- [ ] 2.3 Implement bounded indexing and incremental nonrecursive evaluation, exact as-of/revision semantics.
- [ ] 2.4 Implement score, dedup/cluster, group caps, raw and effective breakdown, lifecycle display-only, exact target veto and null/partial states.
- [ ] 2.5 Fixture every enabled rule/predicate positive, negative, boundary plus no-lookahead prefixes, missing/revised data, TF conflicts, exact invalidation; deterministic JSON and matrix tests.

- [ ] 2.6 Implement per-timeframe current freshness and activity from expected closed bars, calendar/provider grace, actual watermark, existing detector expiry; stale source excluded, inactive target null score and no ranking/promotion; historical snapshots isolated. Test cached stale transition, closed market/DST/holiday, missing input, expiry on fresh data, stale source/target, fresh recovery without resurrection.

## 3. Persistence and contracts
- [ ] 3.1 Reuse existing tables/entities/snapshots and add only necessary migration; idempotency, versioning, retention and old snapshot immutability.
- [ ] 3.2 Extend existing authenticated REST/OpenAPI and profile settings; validate bounds, stale edits, bad values, pagination, unavailable/freshness; regenerate clients per existing conventions.
- [ ] 3.3 Integrate common evaluation for scanner, scheduler/terminal; no LLM, extra services or default scanner score change; integration tests and actual evidence.

## 4. Terminal and visualization
- [ ] 4.1 Extend exactly the existing main/confirming chart instances and overlays: target/source geometry on actual timeframes, linked anchors and score labels; preserve existing chart controls and layout.
- [ ] 4.2 Inline directed occurrence graph inside the existing Signals section / selected signal expansion, signed effective weights and relation types; selection synchronizes existing charts; accessible list/filters, historical as-of, same TF, bounds and missing data. No separate graph panel, section, tab, route, sidebar, duplicate list or chart.
- [ ] 4.2a Implement inline rule graph and virtualized matrix heatmap modes in existing Signals; versioned catalog, all nodes/rules, multi-rule cell details, filters, disabled/unknown/zero semantics, shared selection and accessible list; no new sections or fictitious chart anchors.
- [ ] 4.2b Show technical direction on every analyzed signal and actual source/target direction agreement on every edge; positive opposite-direction composition distinct from conflict; neutral/unresolved displayed explicitly.
- [ ] 4.3 Inline score summary and explanation inside the same existing signal details with independent detector quality, raw/effective components, exclusions, cap allocation, positive/negative subtotals, index/null and veto.
- [ ] 4.4 Reuse existing scanner signal details and terminal link if applicable; no new column/section without approval, no implicit rank changes.
- [ ] 4.5 Frontend unit and actual REST-backed Playwright for inline Signals graph -> existing chart selection, scoring, missing/unavailable, stale/expired inactive labels, activity reasons, conflicts, historical and invalidation; test rule graph/matrix full coverage, multi-rule cells, no detections, direction agreement and opposite positive composition; assert two existing charts, no added sections/panels/routes; screenshot desktop/mobile, inspect rendering.

## 5. Acceptance
- [ ] 5.1 Run affected and required integration/regression using existing guarded tasks, strict OpenSpec check and proportional independent review; reuse valid evidence.
- [ ] 5.2 Measure actual VPS load, latency, memory, bounded graph/queries; retain evidence, report limitations without inventing results.
- [ ] 5.3 Present working increment for explicit final acceptance. After accepted, native sync/archive, commit, push same branch, create/reuse one non-draft PR to main; no merge.
