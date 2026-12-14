# job-history Specification

## Purpose

Make active and completed jobs discoverable from the monitoring screen and expose bounded, durable job history with links to saved outcomes.

## Requirements

### Requirement: make the active queue the application entry point
The application MUST open on active jobs across all supported types. The queue MUST show the persisted status, current step and canonical instrument where available, use bounded server-side filtering and preserve its last successful read during transient errors. Manual launch forms MUST be reachable from a separate action.

#### Scenario: inspect multiple active workflows
- **WHEN** an import and a technical analysis are active
- **THEN** the operator sees both in the default queue and can open each job's details without opening a manual form

### Requirement: retain bounded import/job history
Submitted imports and other listed jobs MUST remain durably discoverable through the existing job registry after the user leaves the source/import view, subject to existing retention policy. The job-list contract MUST be bounded and MUST NOT expose secrets or unsanitized provider errors.

#### Scenario: reopen a previously submitted job
- **WHEN** a user returns to UI-16 after submitting an import
- **THEN** the job remains discoverable while retained and its detail link opens the existing live or terminal job status/result

### Requirement: list submitted jobs
The API MUST provide a bounded, read-only job list sorted by newest creation time, with filters for status, job type, instrument and time range, and pagination.

#### Scenario: list recent imports
- **WHEN** a client requests the job list with valid bounded filters
- **THEN** it receives sanitized job summaries, status/progress/timestamps, instrument identity where available, result/detail links, and a pagination cursor or equivalent bounded page metadata

#### Scenario: invalid or excessive query
- **WHEN** a filter or page exceeds the contract bounds
- **THEN** the API returns Problem Details validation without an unbounded query

### Requirement: reopen an import from UI-16
The UI MUST show loading, empty, error and paginated job-history states and MUST link every listed job to its existing detail monitor.

#### Scenario: leave and return
- **WHEN** a user leaves the source/import page and opens Monitoring importu
- **THEN** previously submitted jobs remain discoverable and selecting one reopens its live or terminal status/result
