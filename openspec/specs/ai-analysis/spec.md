# ai-analysis Specification

## Purpose

Run reproducible AI-only or full analysis for a single instrument and present validated findings with the underlying evidence.

## Requirements

### Requirement: Accept manual analysis runs asynchronously

The system SHALL accept bounded AI-only and full analysis requests as jobs using the existing request idempotency and active-job deduplication semantics. The API SHALL reject invalid instrument, evidence, and run configuration without enqueueing.

#### Scenario: Start AI-only analysis

- **WHEN** a user selects a completed technical run for the same instrument and submits valid allowed settings
- **THEN** the API returns HTTP 202 and the job status reference, and execution reuses that run's frozen technical evidence instead of recomputing it

#### Scenario: Start a new full analysis

- **WHEN** a user submits a full analysis for a registered instrument with a supported interval, bounded range and valid settings
- **THEN** the API returns HTTP 202 and execution acquires missing compatible data, freezes the inputs and computes technical indicators deterministically

#### Scenario: Repeated or invalid requests

- **WHEN** a client repeats an accepted request or submits different input with its already-bound idempotency key
- **THEN** an equivalent replay returns the original job, while a conflicting reuse returns Problem Details and no new job

### Requirement: Preserve exact evidence and validated output

The system SHALL store immutable evidence, source and quality limitations, effective configuration and versions, and schema-validated findings linked to the inputs. Outputs SHALL contain no trading recommendations or order instructions.

#### Scenario: Missing fundamentals

- **WHEN** a source does not provide an applicable or supported field
- **THEN** persisted evidence and the report identify it as missing or not applicable rather than fabricating a value

#### Scenario: Invalid model response

- **WHEN** the response is malformed, refers to unavailable evidence, or contains a disallowed recommendation
- **THEN** it is not published as a result, and the step records a sanitized validation outcome subject to bounded retry

### Requirement: Respect required steps and durable execution state

The system SHALL run independent selected analyses concurrently where both are required and allow synthesis only after all selected dependencies succeed. Retry SHALL preserve successful checkpoints, frozen input, and prior accounting; cancellation SHALL stop new work without deleting incurred costs.

#### Scenario: Retry after a required branch fails

- **WHEN** one branch succeeds and the other fails
- **THEN** no full or partial synthesis is published, and an eligible retry reruns only failed and dependent work

#### Scenario: Intentional subset

- **WHEN** a user explicitly starts a permitted subset of agents whose configured dependencies are satisfied
- **THEN** the report labels its scope as limited rather than claiming a full report

#### Scenario: Late completion after cancellation

- **WHEN** an in-flight call finishes after cancellation has fenced an attempt
- **THEN** usage can settle but the late result cannot complete the job or trigger dependent work

### Requirement: Present runs and outcomes in UI-16

UI-16 SHALL offer both run types, follow accepted jobs via REST polling, and reopen their persisted results and evidence. It SHALL make unavailable configuration, exhausted or unknown budget, insufficient evidence, and failed or cancelled runs explicit without presenting a successful result.

#### Scenario: Reopen a completed run

- **WHEN** a user opens a completed analysis from history
- **THEN** UI-16 shows validated findings, available evidence and provenance, and actual or explicitly unknown model usage and cost
