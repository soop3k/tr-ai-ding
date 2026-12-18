## ADDED Requirements

### Requirement: Versioned machine-readable relationship catalog
The system SHALL load the approved directed conditional graph from a versioned JSON catalog, validate schema and cross-references, and generate a sparse matrix with identical rule references. Unknown, neutral, disabled and unavailable SHALL remain distinct.

#### Scenario: Catalog cannot activate invalid rules
- **WHEN** a catalog has duplicate rule IDs, unresolved nodes, unknown predicates, invalid signs or missing enabled adapters
- **THEN** it SHALL be rejected and the previously valid catalog SHALL remain active.

#### Scenario: Matrix is a deterministic projection
- **WHEN** a valid catalog is loaded
- **THEN** every rule SHALL appear once in its source-row/target-column cell with matching weight, type, timeframe and enabled status; absent cells SHALL mean unknown.

#### Scenario: Optional extension is disabled
- **WHEN** an edge uses a catalog-only detector not approved and registered
- **THEN** the edge SHALL not be evaluated or contribute to a score.

### Requirement: As-of occurrence matching across intervals
The system SHALL evaluate actual pattern occurrences against all applicable rule predicates using available closed evidence and compatible series identity, independent of input order.

#### Scenario: Lower timeframe pattern confirms higher structure
- **GIVEN** a forming H1 double bottom and a confirmed M5 Hammer near its second trough on the same compatible series
- **WHEN** both are available as of the query time and all rule predicates match
- **THEN** a directed confirmation edge SHALL link the two actual occurrences, with its weight, timestamps, anchor references and lower timeframe multiplier.

#### Scenario: Same names are insufficient
- **WHEN** occurrences have matching type names but incompatible feeds, different instruments, nonmatching price/time zones, expired status or future evidence
- **THEN** no positive edge SHALL be emitted; the reason SHALL be available to diagnostics, and unavailable evidence SHALL not be reported as a neutral signal.

#### Scenario: Local correction is not a reversal
- **WHEN** a lower timeframe descending channel is nested in an active bullish flag and the composition predicate matches
- **THEN** the directed edge SHALL be positive composition rather than a directional contradiction.

### Requirement: Deterministic scoring and lifecycle isolation
The system SHALL compute signed contributions and capped group totals, preserve the original detector quality separately and SHALL NOT use score to change detector lifecycle or claim probability.

#### Scenario: Redundant evidence
- **WHEN** two matching rules share the same decisive underlying candle or move evidence
- **THEN** only the strongest absolute contribution of each sign within the dependency cluster SHALL count, with deterministic tie breaking and a visible excluded reason.

#### Scenario: Group caps and explanation
- **WHEN** retained signals exceed a configured group cap
- **THEN** the positive and negative group sums SHALL be bounded separately, with proportional allocation and each raw/effective score recorded.

#### Scenario: Forming target has a high score
- **WHEN** additive confirmations produce a positive net score but the target's own breakout condition has not fired
- **THEN** the original state SHALL remain FORMING and display SHALL distinguish supporting evidence from confirmed lifecycle.

#### Scenario: Exact target invalidation
- **WHEN** a linked immutable detector invalidation event becomes available at a closed target bar
- **THEN** the evaluated graph SHALL report INVALIDATED and a null active index, regardless of earlier supporting signals.

#### Scenario: No usable evidence
- **WHEN** there are no additive matched signals or required inputs are unavailable
- **THEN** the index SHALL be null with explicit availability/no-relations distinction, not an arbitrary 50 or zero.

### Requirement: Versioned evidence read model
The system SHALL expose actual evaluated occurrence relationships, predicate reasons, raw and effective contributions, config versions, timestamps, freshness, group subtotals and lifecycle via authenticated versioned read contracts. Past snapshots SHALL be reproducible and immutable.

#### Scenario: Configuration or data revision
- **WHEN** a rule weight changes or a late candle correction is received
- **THEN** a new versioned evaluation SHALL be recorded while old saved as-of results remain unchanged.

#### Scenario: Retry
- **WHEN** identical data revisions and configuration are evaluated twice
- **THEN** identical graph IDs and scores SHALL be generated without duplicate persisted evidence.

### Requirement: Synchronized two-chart relationship visualization
The existing terminal SHALL extend its existing main and confirming chart instances with actual target and source occurrence overlays and SHALL show the directed graph and score breakdown inline inside the existing Signals (Sygnały) section, using the selected signal's expanded details as specified in TERMINAL_UI.md. The system SHALL NOT add charts, routes, tabs, sidebars, sections, separate graph/score panels or duplicate signal lists.

#### Scenario: Preserve current terminal layout
- **GIVEN** the existing two-chart terminal and Signals section
- **WHEN** a signal with evaluated relationships is selected and its details expanded
- **THEN** the existing signal SHALL show its score summary, directed links and contribution breakdown inline; precisely the existing two chart instances SHALL be reused, and no new section, chart, tab, sidebar, route or standalone panel SHALL appear.

#### Scenario: Select a cross-timeframe edge
- **WHEN** the user selects an H1 target and clicks an M5 source link in the inline graph inside the selected signal
- **THEN** the main chart SHALL highlight target geometry, the confirming chart SHALL show actual M5 source geometry/anchors, both SHALL identify the same relation and data availability, and the expanded existing signal details SHALL display signed base, multiplier, quality, raw and effective contribution.

#### Scenario: Same timeframe and missing chart data
- **WHEN** source and target share one interval or source candles are unavailable
- **THEN** the terminal SHALL correctly show distinct source/target overlays or a missing-data message without fabricated anchors.

#### Scenario: Filter and inspect
- **WHEN** the user toggles relationship types, intervals or excluded evidence
- **THEN** displayed links SHALL update; persisted contribution totals SHALL remain unchanged; every contributing edge SHALL be inspectable via graph or accessible list.

#### Scenario: Invalidation and historical view
- **WHEN** a target is invalidated or a historical as-of is selected
- **THEN** the terminal SHALL show the correct state, exact relevant event and score validity without using later evidence.

### Requirement: Visualize the versioned catalog within Signals
The existing Signals section SHALL provide inline view modes for evaluated occurrences, the full directed catalog graph and the source-row/target-column matrix heatmap. Catalog visualization SHALL be available independently of actual detections. No new charts, tabs, pages, sections, routes or standalone panels SHALL be introduced.

#### Scenario: Inspect catalog independently
- **GIVEN** no actual signal is detected and an approved rule catalog is available
- **WHEN** the user switches the existing Signals section to rule graph or matrix
- **THEN** all catalog nodes and rules SHALL be inspectable with filter/search, signed base weight, status, interval and predicates, source references and version, without plotting invented chart anchors.

#### Scenario: Multiple matching catalog rules
- **WHEN** a matrix cell contains multiple alternative conditional rules
- **THEN** the cell SHALL show multiplicity and allow inspecting all individual rules rather than collapsing them to a misleading summed or maximum weight; unknown, explicit zero and disabled SHALL be distinct.

#### Scenario: Graph and matrix share selection
- **WHEN** a user selects a rule in a matrix cell or graph edge
- **THEN** the matching rule SHALL be highlighted on switching between modes, and filters SHALL NOT modify stored evaluation scores.

### Requirement: Explicit technical direction and agreement
Every analyzed pattern occurrence SHALL have an explicit technical direction UP, DOWN, NEUTRAL or UNRESOLVED. Every evaluated link SHALL report sourceDirection, targetDirection and directionAgreement independently of relationship type and scoring. Catalog nodes SHALL expose expected direction UP, DOWN, NEUTRAL or DYNAMIC.

#### Scenario: Direction agreement
- **WHEN** both evaluated occurrences are directional
- **THEN** the link SHALL be labelled ALIGNED if directions agree, otherwise OPPOSED, and each occurrence SHALL visibly show its direction.

#### Scenario: Opposite positive composition
- **WHEN** an actual bearish channel forms the correction inside a bullish flag and the rule matches
- **THEN** the recorded directionAgreement SHALL be OPPOSED, relationship type COMPOSITION and score positive per the catalog, without incorrectly marking a conflict.

#### Scenario: Neutral or unresolved formation
- **WHEN** a symmetric triangle has no confirmed direction or a Doji is neutral
- **THEN** the occurrence SHALL display UNRESOLVED or NEUTRAL as appropriate; directionAgreement SHALL be UNRESOLVED if either direction is unresolved, otherwise NEUTRAL when at least one is neutral, and ALIGNED/OPPOSED predicates SHALL NOT pass. A score SHALL NOT invent the missing direction.

### Requirement: Fresh closed data and explicit signal inactivity
The system SHALL evaluate current signals on the latest committed closed compatible data, assess freshness independently per timeframe/series against expected closed bars and versioned provider grace/session policy, and distinguish signal lifecycle from live activity and historical view. Stale, unavailable, expired and invalidated target signals SHALL be inactive, have null current net/index, and be ineligible for live ranking and automatic watchlist selection; stale/expired/unavailable source signals SHALL be excluded from additive scoring with visible reasons. Historical evidence SHALL be retained and explicitly marked, never treated as live.

#### Scenario: Cached confirmed signal becomes stale
- **GIVEN** a previously confirmed signal on supported data and a new closed bar is expected and due after provider grace
- **WHEN** current read/scan detects the latest available bar is older than expected
- **THEN** the signal SHALL display "Nieaktywny — stare dane" with timestamps/reason and null current net/index; no ranking/promotion; previously confirmed lifecycle and historic evidence SHALL remain intact.

#### Scenario: Stale source on another timeframe
- **WHEN** a fresh target has a formerly matching confirmation whose independent timeframe data is stale
- **THEN** the source SHALL be visibly excluded with stale reason and SHALL NOT contribute raw/effective active points or a negative contradiction; fresh eligible evidence MAY remain visible as partial, subject to MVP-3 ranking freshness requirements.

#### Scenario: Expired despite fresh market data
- **WHEN** a previously detected signal reaches its detector-specific expiry on current closed data
- **THEN** it SHALL be EXPIRED and inactive, with null current score and preserved history, and rerunning the detector SHALL NOT extend or resurrect that occurrence.

#### Scenario: Exchange is closed
- **WHEN** weekend, holiday, early close or normal market closure means no further closed candle is expected
- **THEN** current data SHALL NOT be classified stale solely due to elapsed wall time if the last expected bar is present and all required inputs are available.

#### Scenario: Historical snapshot and recovery
- **WHEN** the user inspects an old as-of snapshot or fresh candles arrive after stale data
- **THEN** the historical view SHALL be labelled and excluded from live decisions; a stale occurrence MAY become active only after reevaluation on fresh data and only if its original lifecycle/expiry permits; expired/invalidated occurrences SHALL not resurrect.

#### Scenario: Unknown freshness policy or required input
- **WHEN** an input's freshness cannot be established or required history is missing
- **THEN** status SHALL be unavailable/inactive with reason rather than falsely active, and no fabricated freshness or active score SHALL appear.

### Requirement: Bounded integration
The system SHALL reuse existing analysis and scanner services, persistence and job contracts. It SHALL not use automatic LLM calls, new services/workers/topics, trading execution or predictive claims.

#### Scenario: Existing scanner score
- **WHEN** the feature is first enabled
- **THEN** the scanner MAY show confluence in existing signal details and reuse the existing terminal link, but SHALL NOT add a new scanner column/section without separate approval or silently change Technical Score; any optional factor SHALL default off.

#### Scenario: Incremental evaluation
- **WHEN** an existing closed candle or signal revision arrives
- **THEN** the system SHALL evaluate only affected bounded candidates, cache rule lookup, persist results idempotently and report measured resource cost using approved conventions.
