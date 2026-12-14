# worker-reliability Specification

## Purpose

Enforce execution limits across independent worker services and preserve existing job behavior without duplicating effects.

## Requirements

### Requirement: Enforce independent worker limits and a shared provider limit

Market-data and analysis jobs SHALL run in separately bounded services built from the same application image. The system SHALL independently limit import, Python and LLM work and enforce each provider's configured request and concurrency limits across both services.

#### Scenario: An import and full analysis compete for provider capacity
- **WHEN** both services need the same provider while its capacity is exhausted
- **THEN** the system does not exceed the combined provider limit and defers or rejects work through the existing job policy; unrelated eligible work can proceed

### Requirement: Preserve cancellation and in-flight accounting

The system SHALL stop scheduling new work and retries after accepted cancellation and protect job state from late effects. Known and unresolved model charges SHALL remain accounted for.

#### Scenario: The operator cancels during a model call
- **WHEN** cancellation is accepted before an in-flight call finishes
- **THEN** no dependent call starts or report publishes, and any known charge or held unresolved amount remains visible
