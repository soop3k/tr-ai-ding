# dashboard-read-model Specification

## Purpose

Provides a truthful operational dashboard assembled from persisted watchlist, market-data, analysis, job, and usage records without triggering external work.

## Requirements

### Requirement: Show persisted dashboard aggregates

The dashboard SHALL expose observed count, analyses today, stale-data count, known AI cost, recent analyses, active jobs, and bounded errors from durable records.

#### Scenario: Load populated dashboard
- **WHEN** a user opens or refreshes the dashboard
- **THEN** it returns real aggregates and links to the relevant instrument, terminal, snapshot, or monitoring view

#### Scenario: Empty dashboard
- **WHEN** no watchlist, analysis, job, or usage records exist
- **THEN** each section has an explicit empty state and no placeholder KPI values

### Requirement: Keep dashboard reads side-effect free

Dashboard reads and refreshes SHALL use local persisted data only and SHALL not import data, query providers, create jobs, or call an LLM.

#### Scenario: Refresh dashboard
- **WHEN** a user refreshes the dashboard
- **THEN** the latest database state is returned with loading, stale, error, and unavailable states handled without starting background work
