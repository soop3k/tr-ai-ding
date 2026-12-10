Feature: MVP-1C manual deterministic technical analysis
  Background:
    Given UI-16 is open in an isolated application with a registered instrument and seeded closed candles

  Scenario: Run technical analysis manually
    When I select an instrument, interval, history and configured indicators and submit the technical run in UI-16
    Then the UI polls the accepted job until its actual terminal state
    And the persisted analysis run and immutable input snapshot are reachable by their API references
    And each available value includes its effective parameters, unit, timestamp, algorithm version and evidence

  Scenario: Changing parameters creates a new run without changing the prior snapshot
    Given a technical run and its snapshot have been persisted
    When I change an indicator parameter and submit another run through UI-16
    Then the second run has a different run and snapshot identity
    And the first snapshot identity and complete payload remain unchanged

  Scenario: Insufficient input is reported without invented values
    Given a registered instrument has fewer closed candles than the selected indicator requires
    When I submit that technical run through UI-16
    Then the persisted run exposes the typed INSUFFICIENT_DATA state
    And unavailable indicator values are explicitly marked insufficient_data
    And the UI displays the limitation without rendering numeric placeholder values
