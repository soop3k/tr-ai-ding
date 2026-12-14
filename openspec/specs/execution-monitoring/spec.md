# execution-monitoring Specification

## Purpose

Provides a single execution view for Python-only market-import work that exposes durable progress, step history, traces, retries, and honest unavailable or failed states across the existing job API and UI modules.

## Requirements

### Requirement: Record the import flow graph

The system SHALL record each market-import Flow step as a durable Python execution step with status, attempt, timestamps, result reference, and trace correlation.

#### Scenario: Step completes

- **WHEN** a market-import worker completes a Python step
- **THEN** the job detail reports the step as completed with duration, result reference, and trace correlation without AI cost fields

#### Scenario: Step fails

- **WHEN** a Python step fails
- **THEN** the step reports a safe error and the job remains visibly failed, retrying, or recoverable according to its durable state

### Requirement: Observe and retry imports from the UI

The system SHALL provide real REST-backed UI views for source status, import submission, job progress, step details, history, and retry with loading, stale, empty, unavailable, and error states.

#### Scenario: Observe a running import

- **WHEN** a user submits an import from the source-data view
- **THEN** the UI displays the accepted job, polls its status, shows the Python step graph, and renders actual coverage when terminal

#### Scenario: Retry a failed import

- **WHEN** a user retries a failed import
- **THEN** the UI submits an idempotent retry, preserves the prior attempt history, and shows the new generation rather than fabricating completion

### Requirement: Keep execution telemetry safe

The system SHALL expose trace and error references without returning provider credentials, raw authorization values, or unbounded provider payloads.

#### Scenario: Safe execution detail

- **WHEN** a client reads an import job or step
- **THEN** sensitive configuration is absent and errors are bounded, typed, and actionable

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
