# MVP-3.5 — Pattern Confluence Engine (proposal)

Status: proposed for review, not accepted implementation scope. Depends on accepted, merged MVP-3 A–D and their actual signal contracts. This is a separate stage; do not alter MVP-3 delivery or close its outstanding decisions. No auto-trading, recommendations, backtesting, LLM or probability claims. Existing Python/CrewAI application runtime, PostgreSQL and React terminal; no extra worker, service, topic or graph database. UI strictly extends the existing Signals section and main/confirming charts; no new chart, tab, section, route or standalone graph/score panel. Within Signals, three inline view modes expose evaluated occurrences, catalog graph and interactive matrix heatmap. Every actual occurrence has an explicit direction, and every evaluated link reports source/target direction agreement independently of relation type and signed contribution. Every signal also reports independently evaluated current-data freshness, activity and lifecycle; stale/expired/unavailable targets are inactive and have no current score/rank, stale source links are excluded. Historical evidence remains available but never presented as live.

## Files
- [Graph](graph.v1.json): canonical rule catalog, directed source evidence -> target occurrence, 43 node types / 210 conditional edges (145 default candidates, 65 disabled extensions).
- [Schema](graph.schema.json): JSON Schema 2020-12; implementation MUST also perform graph semantic validation.
- [Runtime evaluation schema](evaluation.schema.json): API occurrence graph, actual links and scores (logical contract, adapt naming to existing MVP-3 REST conventions).
- [Matrix](matrix.v1.json): GENERATED sparse adjacency matrix; each cell is an array of rule references, not an unconditional number. Unknown is not neutral. Regenerate deterministically from the graph with `python specification/mvp-3.5/generate_matrix.py`; verify with `--check`; never edit both.
- [Design and algorithm](../../openspec/changes/mvp-3-5-pattern-confluence/design.md).
- [Terminal UX](TERMINAL_UI.md).
- [Codex prompt](CODEX_PROMPT.md).

All weights, thresholds and compositions are expert hypotheses based on the linked educational sources; empirical articles in graph.sources describe mixed findings, not validation of individual edges. No predictive performance established. Default activation requires actual implemented adapter mappings, available evidence and approval. Optional extensions (wedges, Cup & Handle, Morning/Evening Star, Spinning Top, low-volume pullback) remain catalogued but disabled; do not implement new detectors without separate explicit approval. If any detector is already supported by accepted MVP-3, reconcile mapping before enabling the relevant edges. Signal lifecycle remains owned by MVP-3 detectors.

Sources are in graph.sources with stable IDs, including StockCharts, FTMO and peer-reviewed studies Lo et al., Marshall et al., Park & Irwin, Lu et al. Every edge refers to relevant teaching sources but is explicitly marked EXPERT_HYPOTHESIS. Catalog is not exhaustive for all technical analysis. Default configured intervals remain 5m and 1h; other supported intervals may be enabled in existing settings; no forced data acquisition.

## Matrix semantics
Rows = confirming source pattern/event; columns = target pattern. Each cell has one or more directed rule IDs, base weights, timeframe relation, type, default enabled flag. The runtime evaluated graph is a different object composed of actual occurrences, evaluated rule and evidence revisions at a specified asOf. Identical names are not evidence of a match. Missing data -> unavailable, unknown rule -> no relation, explicit zero -> neutral. Never take max of competing cell weights without evaluating predicates.
