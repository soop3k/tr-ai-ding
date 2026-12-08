# Spec Delta

## MODIFIED Requirements

### Requirement: Provide a minimal diagnostic UI

The system SHALL provide a dark, compact React diagnostic screen that invokes the REST API, shows loading/stale/error states, polls accepted jobs, renders the final result, exposes durable step and attempt history, and offers manual retry without mock data.

#### Scenario: Create and observe from the browser

- **WHEN** a user submits the diagnostic action in the browser
- **THEN** the UI creates a real job through the proxied REST API and updates to the returned terminal result by polling

#### Scenario: Backend unavailable

- **WHEN** the API request or a polling request fails
- **THEN** the UI shows an actionable error or stale state and does not display fabricated success data

#### Scenario: Retry a recoverable job

- **WHEN** a user invokes retry for a retryable failed or interrupted job
- **THEN** the UI calls the REST retry action, shows the new accepted generation, and resumes bounded polling with prior history preserved
