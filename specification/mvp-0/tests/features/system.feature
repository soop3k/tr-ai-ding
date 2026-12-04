Feature: MVP-0 asynchronous diagnostics
  Background:
    Given the authenticated application is running in an isolated test environment

  Scenario: Successful diagnostic
    When I submit a SUCCESS diagnostic with a new idempotency key
    Then the API returns 202 and a job status URL
    And the job and command are persisted atomically
    And the worker completes the job through Kafka
    And the job result is available through REST
    And exactly one completed execution exists

  Scenario: Transaction rollback
    When the outbox insert fails while creating a diagnostic
    Then neither the job nor the command is committed

  Scenario: Broker outage
    Given Kafka is unavailable
    When I submit a SUCCESS diagnostic
    Then the job is PENDING and its command is durable
    When Kafka becomes available
    Then the job eventually completes

  Scenario: Duplicate message
    Given a diagnostic command has already completed
    When the same message is delivered again
    Then there is no additional business effect or execution

  Scenario: Automatic retry of transient failure
    When I submit a FAILURE_ONCE diagnostic
    Then the first execution fails
    And a second execution completes the same job

  Scenario: Exhausted retry and manual recovery
    When I submit a FAILURE_ALWAYS diagnostic
    Then the job becomes FAILED after three attempts
    When I manually retry the job
    Then the job ID is unchanged and generation increases
    And a new message ID is used
    And the new diagnostic generation completes
    And all earlier attempts are retained

  Scenario: Worker interrupted
    Given a worker is running a diagnostic
    When the worker dies and the lease expires
    Then the job becomes INTERRUPTED
    And redelivery does not restart the job
    When I manually retry the job
    Then a new generation runs
    And a late result of the old execution cannot overwrite it

  Scenario: Duplicate HTTP mutation
    When I submit the same diagnostic twice with the same idempotency key
    Then both responses reference the same job
    And only one initial command exists

  Scenario: Invalid retry
    Given a diagnostic job is COMPLETED
    When I request retry
    Then the API returns a 409 Problem Details response

  Scenario: Cross-site mutation denied
    When a cross-site POST is sent with proxy credentials but no valid CSRF token
    Then the mutation is rejected
    And no job is created

  Scenario: Technical retention
    Given a completed technical job is older than 30 days and has no unpublished command
    And another job is still PENDING
    When retention maintenance runs
    Then the old completed job and its executions are removed
    And the pending job remains

  Scenario: Trace correlation
    When I run a successful diagnostic
    Then the REST request, outbox publishing and consumer execution are trace-correlated
    And logs can be searched by the recorded trace identifier
