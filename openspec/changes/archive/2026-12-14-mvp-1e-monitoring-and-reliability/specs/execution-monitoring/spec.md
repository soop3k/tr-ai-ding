# Execution Monitoring

## Purpose

Give operators a truthful, accessible view of job progress, attempt history and model costs, with safe controls for individual runs.

## ADDED Requirements

### Requirement: Observe active work and filtered history

UI-16 SHALL present real active jobs and newest-first paginated history, with status, type, instrument and time filters and agent or model filters where applicable. Polling SHALL preserve selection and distinguish empty, stale and unavailable data.

#### Scenario: An active job advances while history is filtered
- **WHEN** a selected job progresses while the operator views filtered history
- **THEN** the detail updates without resetting selection or filters, reports actual running steps, and stops its active polling after a terminal state

### Requirement: Inspect step dependencies and attempts

The existing REST job namespace SHALL expose stable step dependencies, safe result and input references, attempt history, timing, trace references and AI usage where available. UI-16 SHALL provide an accessible graph and keyboard-usable table alternative.

#### Scenario: An operator opens a retried step
- **WHEN** a step with multiple attempts is opened
- **THEN** the view shows the real attempts, safe errors and available audit references; Python usage is not applicable and unknown AI usage is not shown as zero

### Requirement: Read bounded execution and usage statistics

UI-16 SHALL display bounded period statistics from persisted job and usage data, including status and retry counts, durations, tokens, known cost, unresolved exposure and daily/monthly budget state.

#### Scenario: Usage includes a charge with unknown outcome
- **WHEN** the requested period includes an unsettled or unknown call
- **THEN** the view distinguishes known cost and unknown or reserved exposure, and does not imply that missing information has zero cost

### Requirement: Override one analysis run safely

The operator SHALL be able to select permitted roles, model routes and bounded execution parameters for one AI or full run. The server SHALL validate allowed choices and role dependencies and freeze the effective configuration without changing global defaults.

#### Scenario: An override is outside the configured policy
- **WHEN** a request selects a forbidden model, invalid parameters, or synthesis without both upstream roles
- **THEN** the API returns Problem Details without enqueueing; no valid run or global setting is changed

#### Scenario: Model execution is unavailable
- **WHEN** AI is unconfigured or its budget blocks execution
- **THEN** UI-16 explains the limitation and leaves the standalone Python analysis controls available

### Requirement: Read a technical-analysis report from saved evidence

UI-16 SHALL display a technical run in Summary, Indicators, Source Data and Execution tabs. The summary SHALL group only configured indicators and use the final saved snapshot candle for close, volume and derived comparisons. The indicator history and snapshot review SHALL page their rows and surface missing, delayed, stale or truncated data. Execution SHALL reuse the recorded steps, timings, attempts and trace references, and identify the technical run as Python execution.

#### Scenario: An operator reopens a technical analysis
- **WHEN** an operator selects a completed analysis in the queue
- **THEN** the report shows its final snapshot close, actual indicator periods, provenance, source candle pages and execution details without reading a live quote or recalculating the saved indicators
