# Why
MVP-3 detects individual technical occurrences but needs explicit, explainable cross-timeframe evidence relationships. Introduce MVP-3.5 as a separate proposed change after MVP-3 acceptance/merge.

## What Changes
- Versioned directed conditional graph and generated sparse matrix of pattern rules, documented source provenance.
- Deterministic occurrence matching, support/conflict/composition/context, evidence scoring, invalidation and historical snapshots.
- Show actual links on the existing main and confirming terminal chart instances; render the directed graph and contribution breakdown inline inside the existing Signals section / selected signal details. No new chart, section, tab, route, sidebar or standalone graph/score panel. Inline Signals view switch exposes all catalog rules as graph/matrix independently of detected signals, plus explicit occurrence direction and per-link direction agreement distinct from relationship sign.
- Explicit current-data freshness and lifecycle activity: stale/expired/unavailable/invalidated signals inactive, excluded from current scoring/ranking, historical evidence clearly labelled.
- Optional catalog nodes remain disabled; no new detectors or indicators without separate approval.

## Capabilities
### New Capabilities
- `pattern-confluence`: rule catalog, matching, scoring, API/read evidence, integrated terminal UX.

### Modified Capabilities
- None until existing merged MVP-3 capabilities are checked; reconcile integration and modify applicable capability deltas if needed without expanding unrelated scope.

## Impact
Existing analysis/technical signals, terminal, scanner/settings, PostgreSQL, OpenAPI; no mandatory new infrastructure. See specification/mvp-3.5/ and design.md. Proposed, not implementation approval.
