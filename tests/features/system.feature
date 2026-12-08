Feature: System diagnostic jobs
  The diagnostic job crosses the REST, persistence, and worker boundaries
  without executing application behavior in the BDD test suite.

  Scenario: Accepted diagnostic jobs are durably queued
    Given the diagnostic API is available
    When a client submits a "SUCCESS" diagnostic request
    Then the API responds with 202 Accepted
    And the accepted job is pending with one command in the outbox

  Scenario: Duplicate delivery has one business effect
    Given an accepted "SUCCESS" diagnostic job
    When the worker completes the command
    And the same command is delivered again
    Then the duplicate delivery is ignored
    And the job has exactly one execution attempt

  Scenario: Recoverable failure retries and completes
    Given an accepted "FAILURE_ONCE" diagnostic job
    When the worker processes the command until no command remains
    Then the job is completed after two execution attempts
    And the first attempt is failed and the second attempt is completed

  Scenario: A stale worker cannot write after fencing
    Given an accepted "SUCCESS" diagnostic job claimed by a worker
    When a newer generation becomes active before the worker finalizes
    Then the stale worker result is rejected
    And the job has no result

  Scenario: Permanent failure reaches the terminal state
    Given an accepted "FAILURE_ALWAYS" diagnostic job
    When the worker processes the command until no command remains
    Then the job is failed after three execution attempts
    And every execution attempt is failed

  Scenario: Completed jobs expose the deterministic result by polling
    Given an accepted "SUCCESS" diagnostic job
    When the worker completes the command
    And the client polls the accepted job
    Then the polling response is completed
    And the polling response contains the deterministic SHA-256 result
