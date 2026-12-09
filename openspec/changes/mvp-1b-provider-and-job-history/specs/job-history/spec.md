# Import job history

## ADDED Requirements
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
