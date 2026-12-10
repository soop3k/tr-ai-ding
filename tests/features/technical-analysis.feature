Feature: MVP-1C manual deterministic technical analysis

  Scenario: Run technical analysis manually
    Given a registered instrument with 3 closed candles
    When I submit a manual SMA run with period 2
    Then the job completes with readable result and snapshot references
    And the result exposes the SMA value with its parameters, unit, timestamp, version and evidence

  Scenario: Changing parameters creates a new run without changing prior evidence
    Given a registered instrument with 3 closed candles
    And a completed SMA run with period 2
    When I submit a manual SMA run with period 3
    Then the second run has a different run and snapshot identity
    And the first result and snapshot payloads remain byte-for-byte unchanged

  Scenario: Insufficient input is reported without invented values
    Given a registered instrument with 2 closed candles
    And a completed SMA run with period 2
    When I submit a manual SMA run with period 3
    Then the job completes and its result is INSUFFICIENT_DATA with no invented values
    And the first result and snapshot payloads remain byte-for-byte unchanged
